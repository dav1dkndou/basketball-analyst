import cv2
import numpy as np
import os
import shutil
import tempfile
import threading
import uuid
from flask import jsonify, request, send_from_directory

from config import PROCESSED_FOLDER
from services.model_service import get_available_models, get_model
from services.progress_service import read_progress, safe_request_id, update_progress
from services.research_scope_service import research_scope_payload
from services.upload_history_service import cleanup_expired_upload_history, list_upload_history
from services.video_analysis_service import analyze_video_upload


class _StagedUpload:
    def __init__(self, source_path: str, filename: str, mimetype: str = 'video/mp4'):
        self.source_path = source_path
        self.filename = filename
        self.mimetype = mimetype

    def save(self, destination_path: str):
        shutil.copy2(self.source_path, destination_path)


def register_routes(app):
    @app.route('/api/models', methods=['GET'])
    def list_models():
        return jsonify(get_available_models())

    @app.route('/')
    def index():
        return jsonify(
            {
                'message': 'Basketball Analyst API is running!',
                'status': 'ok',
            }
        )

    @app.route('/api/health')
    def health():
        return jsonify({'status': 'healthy'})

    @app.route('/api/opencv-info')
    def opencv_info():
        return jsonify(
            {
                'opencv_version': getattr(cv2, '__version__', None),
                'numpy_version': getattr(np, '__version__', None),
            }
        )

    @app.route('/api/research-scope')
    def research_scope():
        return jsonify(research_scope_payload())

    @app.route('/api/analyze-progress/<request_id>', methods=['GET'])
    def analyze_progress(request_id):
        safe_id = safe_request_id(request_id)
        payload = read_progress(safe_id)
        if payload is None:
            return (
                jsonify(
                    {
                        'error': 'Progress not found',
                        'analysis_request_id': safe_id,
                    }
                ),
                404,
            )
        return jsonify(payload)

    @app.route('/api/analyze-video', methods=['POST'])
    def analyze_video():
        upload = request.files.get('video')
        if upload is None:
            return jsonify({'error': 'No video file provided'}), 400

        analysis_request_id = safe_request_id(request.form.get('analysis_request_id')) or str(uuid.uuid4())
        original_filename = upload.filename or ''
        if not original_filename:
            return jsonify({'error': 'No selected file', 'analysis_request_id': analysis_request_id}), 400

        upload_mimetype = str(getattr(upload, 'mimetype', '') or 'video/mp4')

        suffix = os.path.splitext(original_filename)[1].lower() or '.mp4'
        temp_path = os.path.join(tempfile.gettempdir(), f'{analysis_request_id}_{uuid.uuid4().hex}{suffix}')
        try:
            upload.save(temp_path)
        except Exception as save_err:
            return jsonify({'error': str(save_err), 'analysis_request_id': analysis_request_id}), 500

        form_data = request.form.to_dict(flat=True)
        form_data['analysis_request_id'] = analysis_request_id

        update_progress(
            analysis_request_id,
            stage='queued',
            detail='Video diterima, analisis dijalankan di background.',
            progress=8,
            status='processing',
            extra={'analysis_mode': 'background'},
        )

        def _background_job():
            staged_upload = _StagedUpload(temp_path, original_filename, upload_mimetype)
            try:
                analyze_video_upload(
                    file=staged_upload,
                    form_data=form_data,
                )
            finally:
                try:
                    if os.path.exists(temp_path):
                        os.remove(temp_path)
                except Exception:
                    pass

        try:
            worker = threading.Thread(target=_background_job, name=f'analysis-{analysis_request_id}', daemon=True)
            worker.start()
        except Exception as thread_err:
            try:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
            except Exception:
                pass
            update_progress(
                analysis_request_id,
                stage='failed',
                detail=f'Gagal memulai background job: {thread_err}',
                progress=100,
                status='failed',
            )
            return jsonify({'error': str(thread_err), 'analysis_request_id': analysis_request_id}), 500

        return (
            jsonify(
                {
                    'status': 'processing',
                    'analysis_request_id': analysis_request_id,
                    'message': 'Analisis dimulai di background.',
                }
            ),
            202,
        )

    @app.route('/api/upload-history', methods=['GET'])
    def upload_history():
        cleanup_expired_upload_history()
        raw_limit = request.args.get('limit', '200')
        try:
            limit = int(raw_limit)
        except (TypeError, ValueError):
            limit = 200
        return jsonify({'items': list_upload_history(limit=limit)})

    @app.route('/api/video/<filename>')
    def serve_video(filename):
        cleanup_expired_upload_history()
        response = send_from_directory(
            PROCESSED_FOLDER,
            filename,
            mimetype='video/mp4',
            conditional=True,
        )
        response.headers['Accept-Ranges'] = 'bytes'
        response.headers['Cache-Control'] = 'no-store'
        return response

    @app.route('/api/model-info')
    def model_info():
        available_models = get_available_models()
        if not available_models:
            return jsonify({'error': 'No local model files found in backend/models'}), 404

        requested_model_id = (request.args.get('model_id', '') or '').strip()
        available_model_ids = {str(item.get('id', '')) for item in available_models}
        model_id = requested_model_id if requested_model_id in available_model_ids else str(available_models[0]['id'])
        active_model = get_model(model_id)
        return jsonify(
            {
                'model': model_id,
                'task': 'detection',
                'classes': active_model.names,
                'total_classes': len(active_model.names),
            }
        )
