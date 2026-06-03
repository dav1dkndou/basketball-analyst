import math
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path

import cv2
from werkzeug.utils import secure_filename

from config import PROCESSED_FOLDER, UPLOAD_FOLDER
from services.analysis.detector import extract_primary_candidates
from services.analysis.scorer import (
    ShotState,
    draw_score_overlay,
    update_near_hand_state,
    update_shot_state,
)
from services.analysis.tracker import (
    TrackingState,
    draw_ball_overlay,
    draw_ball_trace,
    draw_hoop_overlay,
    update_ball_tracking_state,
    update_hoop_state,
)
from services.model_service import create_video_writer, get_available_models, get_model
from services.progress_service import cleanup_old_videos, safe_request_id, update_progress
from services.upload_history_service import (
    cleanup_expired_upload_history,
    create_upload_history_entry,
    mark_upload_history_completed,
    mark_upload_history_failed,
)

try:
    import mediapipe as mp
except Exception:
    mp = None

try:
    from mediapipe.python import solutions as mp_solutions
except Exception:
    mp_solutions = None


SUPPORTED_VIDEO_SUFFIXES = {'.mp4', '.avi', '.mov', '.mkv', '.webm', '.m4v'}
GPU_FALLBACK_ERRORS = (
    'no kernel image is available for execution on the device',
    'cudaerrornokernelimagefordevice',
    'cuda error',
)
POSE_MIN_VISIBILITY = 0.45
FORM_SHOULDER_TILT_THRESHOLD = 0.12
FORM_HIP_TILT_THRESHOLD = 0.12
FORM_TORSO_LEAN_THRESHOLD = 0.18
FORM_KNEE_TILT_THRESHOLD = 0.16


def _parse_conf(value, default=0.25):
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        parsed = float(default)
    return max(0.01, min(0.99, parsed))


def _parse_imgsz(value, default=640):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = int(default)
    return max(160, min(1920, parsed))


def _pose_point(landmarks, mp_pose, landmark_name, min_visibility=POSE_MIN_VISIBILITY):
    landmark_index = getattr(mp_pose.PoseLandmark, landmark_name).value
    landmark = landmarks[landmark_index]
    if landmark.visibility < min_visibility:
        return None
    return float(landmark.x), float(landmark.y)


def _distance_xy(point_a, point_b):
    return math.hypot(point_a[0] - point_b[0], point_a[1] - point_b[1])


def _midpoint_xy(point_a, point_b):
    return ((point_a[0] + point_b[0]) / 2.0, (point_a[1] + point_b[1]) / 2.0)


def _classify_skeleton_form(landmarks, mp_pose):
    required_points = {
        'left_shoulder': _pose_point(landmarks, mp_pose, 'LEFT_SHOULDER'),
        'right_shoulder': _pose_point(landmarks, mp_pose, 'RIGHT_SHOULDER'),
        'left_hip': _pose_point(landmarks, mp_pose, 'LEFT_HIP'),
        'right_hip': _pose_point(landmarks, mp_pose, 'RIGHT_HIP'),
    }

    if any(point is None for point in required_points.values()):
        return {
            'available': False,
            'label': 'NO POSE',
            'score': 0,
            'summary': 'Skeleton belum lengkap untuk klasifikasi form.',
            'positives': [],
            'issues': ['landmark skeleton belum lengkap'],
            'checks_passed': 0,
            'checks_total': 0,
        }

    left_shoulder = required_points['left_shoulder']
    right_shoulder = required_points['right_shoulder']
    left_hip = required_points['left_hip']
    right_hip = required_points['right_hip']
    mid_shoulder = _midpoint_xy(left_shoulder, right_shoulder)
    mid_hip = _midpoint_xy(left_hip, right_hip)

    body_scale = max(
        _distance_xy(left_shoulder, right_shoulder),
        _distance_xy(left_hip, right_hip),
        _distance_xy(mid_shoulder, mid_hip),
        0.001,
    )

    shoulder_tilt = abs(left_shoulder[1] - right_shoulder[1]) / body_scale
    hip_tilt = abs(left_hip[1] - right_hip[1]) / body_scale
    torso_lean = abs(mid_shoulder[0] - mid_hip[0]) / body_scale

    score = 0
    checks_total = 3
    positives = []
    issues = []

    if shoulder_tilt <= FORM_SHOULDER_TILT_THRESHOLD:
        score += 1
        positives.append('bahu rata')
    else:
        issues.append('bahu miring')

    if hip_tilt <= FORM_HIP_TILT_THRESHOLD:
        score += 1
        positives.append('pinggul stabil')
    else:
        issues.append('pinggul miring')

    if torso_lean <= FORM_TORSO_LEAN_THRESHOLD:
        score += 1
        positives.append('torso tegak')
    else:
        issues.append('torso condong')

    left_knee = _pose_point(landmarks, mp_pose, 'LEFT_KNEE')
    right_knee = _pose_point(landmarks, mp_pose, 'RIGHT_KNEE')
    if left_knee is not None and right_knee is not None:
        checks_total += 1
        knee_tilt = abs(left_knee[1] - right_knee[1]) / body_scale
        if knee_tilt <= FORM_KNEE_TILT_THRESHOLD:
            score += 1
            positives.append('lutut seimbang')
        else:
            issues.append('lutut tidak seimbang')

    score_pct = int(round((score / max(1, checks_total)) * 100))
    label = 'GOOD FORM' if score >= math.ceil(checks_total * 0.67) else 'BAD FORM'
    summary = ', '.join(positives if label == 'GOOD FORM' else issues)
    if not summary:
        summary = 'postur stabil' if label == 'GOOD FORM' else 'postur tidak stabil'

    return {
        'available': True,
        'label': label,
        'score': score_pct,
        'summary': summary,
        'positives': positives,
        'issues': issues,
        'checks_passed': score,
        'checks_total': checks_total,
        'shoulder_tilt': round(shoulder_tilt, 3),
        'hip_tilt': round(hip_tilt, 3),
        'torso_lean': round(torso_lean, 3),
    }


def _should_retry_on_cpu(exc):
    text = str(exc).lower()
    return any(token in text for token in GPU_FALLBACK_ERRORS) or 'acceleratorerror' in exc.__class__.__name__.lower()


def _load_video_metadata(video_path):
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError('Failed to open uploaded video. Please upload a valid video file.')

    fps_raw = cap.get(cv2.CAP_PROP_FPS)
    fps = int(fps_raw) if fps_raw and 1 < fps_raw < 240 else 30

    total_frames_raw = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    total_frames = int(total_frames_raw) if total_frames_raw and total_frames_raw > 0 else None

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    if width <= 0 or height <= 0:
        ok, first_frame = cap.read()
        if not ok or first_frame is None:
            cap.release()
            raise RuntimeError('Video has no readable frames.')
        height, width = first_frame.shape[:2]

    cap.release()
    if width <= 0 or height <= 0:
        raise RuntimeError('Invalid frame size detected from uploaded video.')

    return fps, width, height, total_frames


def _create_pose_runtime():
    solutions_api = mp.solutions if (mp is not None and hasattr(mp, 'solutions')) else mp_solutions
    if solutions_api is None:
        raise RuntimeError('MediaPipe pose runtime tidak tersedia. Skeleton wajib aktif untuk flow ini.')

    pose_api = getattr(solutions_api, 'pose', None)
    draw_api = getattr(solutions_api, 'drawing_utils', None)
    styles_api = getattr(solutions_api, 'drawing_styles', None)
    if pose_api is None or draw_api is None or styles_api is None:
        raise RuntimeError('MediaPipe pose components tidak lengkap. Skeleton wajib aktif untuk flow ini.')

    estimator = pose_api.Pose(
        static_image_mode=False,
        model_complexity=0,
        enable_segmentation=False,
        min_detection_confidence=0.45,
        min_tracking_confidence=0.45,
    )
    return estimator, pose_api, draw_api, styles_api


def _parse_yolo_detections(result, model_names):
    detections = []
    boxes = getattr(result, 'boxes', None)
    if boxes is None:
        return detections

    for box in boxes:
        x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
        cls_id = int(box.cls[0]) if box.cls is not None else -1
        if isinstance(model_names, dict):
            class_name_raw = model_names.get(cls_id, str(cls_id))
        elif isinstance(model_names, (list, tuple)) and 0 <= cls_id < len(model_names):
            class_name_raw = model_names[cls_id]
        else:
            class_name_raw = str(cls_id)

        conf = float(box.conf[0]) if box.conf is not None else 0.0
        detections.append(
            {
                'class_name': str(class_name_raw).strip().lower(),
                'confidence': conf,
                'bbox': (x1, y1, x2, y2),
            }
        )

    return detections


def analyze_video_upload(file, form_data):
    """Run YOLO video detection flow, OpenCV-based scoring, and always-on skeleton overlay."""
    cleanup_old_videos()
    cleanup_expired_upload_history()

    analysis_request_id = safe_request_id(form_data.get('analysis_request_id')) or str(uuid.uuid4())
    update_progress(
        analysis_request_id,
        stage='request_received',
        detail='Permintaan analisis diterima oleh backend.',
        progress=5,
        status='processing',
    )

    if file is None:
        update_progress(analysis_request_id, 'failed', 'Video tidak ditemukan pada request.', 100, status='failed')
        return {'error': 'No video file provided', 'analysis_request_id': analysis_request_id}, 400

    if file.filename == '':
        update_progress(analysis_request_id, 'failed', 'Nama file video kosong.', 100, status='failed')
        return {'error': 'No selected file', 'analysis_request_id': analysis_request_id}, 400

    raw_suffix = Path(file.filename).suffix.lower()
    if raw_suffix not in SUPPORTED_VIDEO_SUFFIXES:
        update_progress(analysis_request_id, 'failed', 'Format file tidak didukung.', 100, status='failed')
        return {'error': 'Unsupported file format', 'analysis_request_id': analysis_request_id}, 400

    history_entry_id = None
    try:
        filename = secure_filename(file.filename)
        if not filename:
            update_progress(analysis_request_id, 'failed', 'Nama file tidak valid.', 100, status='failed')
            return {'error': 'Invalid filename', 'analysis_request_id': analysis_request_id}, 400

        file_id = str(uuid.uuid4())[:8]
        input_filename = f'{file_id}_{filename}'
        input_path = os.path.join(UPLOAD_FOLDER, input_filename)
        file.save(input_path)

        update_progress(
            analysis_request_id,
            stage='video_saved',
            detail=f'Video diterima: {filename}',
            progress=12,
            status='processing',
            extra={'input_filename': input_filename},
        )

        fps, width, height, total_frames = _load_video_metadata(input_path)
        update_progress(
            analysis_request_id,
            stage='video_metadata_ready',
            detail=f'Resolusi {width}x{height}, FPS {fps}, frame total {total_frames if total_frames is not None else "unknown"}.',
            progress=18,
            status='processing',
            extra={'frames_total': total_frames, 'frames_processed': 0},
        )

        requested_model_id = (form_data.get('model_id', '') or '').strip()
        available_models = get_available_models()
        if not available_models:
            raise RuntimeError('Tidak ada model YOLO yang tersedia. Simpan .pt model atau set path best model.')

        available_model_ids = {str(item.get('id', '')) for item in available_models}
        model_id = requested_model_id if requested_model_id in available_model_ids else str(available_models[0]['id'])
        active_model = get_model(model_id)
        model_names = getattr(active_model, 'names', {})

        requested_device = (form_data.get('yolo_device', '') or '').strip()
        yolo_conf = _parse_conf(form_data.get('yolo_conf'), default=0.25)
        yolo_imgsz = _parse_imgsz(form_data.get('yolo_imgsz'), default=640)
        warnings = []

        hoop_detection_mode = 'trained_model'
        ring_labels = ('basketball ring', 'basketball_ring', 'basketball-ring', 'ring')
        board_labels = ('basketball board', 'basketball_board', 'basketball-board', 'board')
        ball_labels = ('ball',)
        person_labels = ('person',)

        def _normalize_label(value: str) -> str:
            return str(value or '').strip().lower().replace('_', ' ').replace('-', ' ')

        if isinstance(model_names, dict):
            model_label_values = model_names.values()
        elif isinstance(model_names, (list, tuple)):
            model_label_values = model_names
        else:
            model_label_values = []

        model_label_set = {_normalize_label(item) for item in model_label_values}
        required_model_labels = ('person', 'basketball ring', 'basketball board', 'ball')
        missing_model_labels = [label for label in required_model_labels if label not in model_label_set]
        if missing_model_labels:
            warnings.append(
                'Sebagian class model custom tidak ditemukan: '
                + ', '.join(missing_model_labels)
                + '. Flow tetap berjalan dengan class yang tersedia.'
            )

        update_progress(
            analysis_request_id,
            stage='detector_selected',
            detail=f'Detektor aktif: kaggle_yolo_stream ({model_id}).',
            progress=26,
            status='processing',
        )

        history_entry_id = create_upload_history_entry(
            analysis_request_id=analysis_request_id,
            original_filename=filename,
            stored_input_filename=input_filename,
            input_path=input_path,
            model_id=model_id,
            detector_source='kaggle_yolo_stream',
            input_mime=str(getattr(file, 'mimetype', '') or 'video/mp4'),
        )

        raw_output_path = os.path.join(PROCESSED_FOLDER, f'raw_{file_id}.mp4')
        output_filename = f'out_{file_id}.mp4'
        output_path = os.path.join(PROCESSED_FOLDER, output_filename)

        for cleanup_path in (raw_output_path, output_path):
            if os.path.exists(cleanup_path):
                try:
                    os.remove(cleanup_path)
                except Exception:
                    pass

        def _process_stream(runtime_device):
            tracking_state = TrackingState(hoop_box_state=None)
            shot_state = ShotState()
            pose_estimator, mp_pose, mp_draw, mp_styles = _create_pose_runtime()
            out = create_video_writer(raw_output_path, fps, width, height)

            frame_diag = math.hypot(width, height)
            near_hand_threshold = max(36, int(frame_diag * 0.035))
            release_min_upward_px = max(2, int(height * 0.005))
            horizontal_hoop_margin = max(10, int(width * 0.015))
            ball_trace_max = 28
            pose_stride = 2 if (total_frames is not None and total_frames <= 300) else 3
            form_good_frames = 0
            form_bad_frames = 0
            form_valid_frames = 0
            form_last_label = 'NO POSE'
            form_last_score = 0
            form_last_summary = 'Skeleton belum cukup terlihat.'

            frames_processed_local = 0
            emit_every = max(1, int((total_frames or 240) / 24))

            predict_kwargs = {
                'source': input_path,
                'stream': True,
                'verbose': False,
                'conf': float(yolo_conf),
                'imgsz': int(yolo_imgsz),
            }
            if runtime_device:
                predict_kwargs['device'] = runtime_device

            try:
                for frame_index, result in enumerate(active_model.predict(**predict_kwargs)):
                    frame = getattr(result, 'orig_img', None)
                    if frame is None:
                        continue

                    frame = frame.copy()
                    detections = _parse_yolo_detections(result, model_names)
                    hoop_candidate, best_ball = extract_primary_candidates(
                        frame,
                        detections,
                        ring_labels,
                        board_labels,
                        ball_labels,
                        person_labels,
                    )

                    hoop_box_state = update_hoop_state(
                        frame,
                        tracking_state,
                        hoop_detection_mode,
                        None,
                        hoop_candidate,
                    )
                    draw_hoop_overlay(frame, hoop_box_state, hoop_detection_mode)

                    ball_center = draw_ball_overlay(frame, best_ball)
                    tracked_ball_center = update_ball_tracking_state(
                        tracking_state,
                        ball_center,
                        shot_state.shot_in_progress,
                        width,
                        height,
                        ball_trace_max,
                    )
                    draw_ball_trace(frame, tracking_state.ball_positions)

                    should_run_pose = (
                        frame_index % pose_stride == 0
                        or shot_state.shot_in_progress
                        or tracking_state.ball_near_hand_prev
                        or tracking_state.last_ball_center is None
                    )

                    wrist_points = list(getattr(tracking_state, 'last_pose_wrist_points', []) or [])
                    current_form = {
                        'available': False,
                        'label': form_last_label,
                        'score': form_last_score,
                        'summary': form_last_summary,
                    }

                    if should_run_pose:
                        wrist_points = []
                        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                        pose_result = pose_estimator.process(rgb)
                        if pose_result.pose_landmarks:
                            mp_draw.draw_landmarks(
                                frame,
                                pose_result.pose_landmarks,
                                mp_pose.POSE_CONNECTIONS,
                                landmark_drawing_spec=mp_styles.get_default_pose_landmarks_style(),
                            )
                            landmarks = pose_result.pose_landmarks.landmark
                            for idx in (
                                mp_pose.PoseLandmark.LEFT_WRIST.value,
                                mp_pose.PoseLandmark.RIGHT_WRIST.value,
                            ):
                                landmark = landmarks[idx]
                                if landmark.visibility > 0.4:
                                    wx = int(landmark.x * width)
                                    wy = int(landmark.y * height)
                                    wrist_points.append((wx, wy))
                                    cv2.circle(frame, (wx, wy), 4, (255, 255, 0), -1)

                            tracking_state.last_pose_wrist_points = list(wrist_points)
                            current_form = _classify_skeleton_form(landmarks, mp_pose)
                            form_last_label = current_form['label']
                            form_last_score = int(current_form['score'])
                            form_last_summary = current_form['summary']
                            if current_form['available']:
                                form_valid_frames += 1
                                if current_form['label'] == 'GOOD FORM':
                                    form_good_frames += 1
                                elif current_form['label'] == 'BAD FORM':
                                    form_bad_frames += 1
                                form_color = (0, 200, 0) if current_form['label'] == 'GOOD FORM' else (60, 60, 255)
                                cv2.putText(
                                    frame,
                                    f'Form: {current_form["label"]} ({current_form["score"]}%)',
                                    (20, 184),
                                    cv2.FONT_HERSHEY_SIMPLEX,
                                    0.65,
                                    form_color,
                                    2,
                                )
                        else:
                            tracking_state.last_pose_wrist_points = []

                    near_hand = update_near_hand_state(
                        tracking_state,
                        tracked_ball_center,
                        wrist_points,
                        near_hand_threshold,
                    )
                    update_shot_state(
                        shot_state,
                        tracking_state,
                        tracked_ball_center,
                        near_hand,
                        frame_index,
                        True,
                        height,
                        fps,
                        hoop_box_state,
                        horizontal_hoop_margin,
                        release_min_upward_px,
                    )

                    draw_score_overlay(
                        frame,
                        shot_state,
                        'kaggle_flow',
                        hoop_detection_mode,
                        'kaggle_yolo_stream',
                    )

                    out.write(frame)
                    frames_processed_local += 1

                    if frames_processed_local % emit_every == 0:
                        if total_frames:
                            ratio = min(1.0, frames_processed_local / float(max(1, total_frames)))
                            progress_now = 30 + int(ratio * 52)
                            detail = f'Frame {frames_processed_local}/{total_frames} sedang diproses.'
                        else:
                            progress_now = min(82, 30 + int(frames_processed_local / 8))
                            detail = f'Frame {frames_processed_local} sedang diproses.'
                        update_progress(
                            analysis_request_id,
                            stage='frame_processing',
                            detail=detail,
                            progress=progress_now,
                            status='processing',
                            extra={
                                'frames_processed': frames_processed_local,
                                'frames_total': total_frames,
                            },
                        )
            finally:
                out.release()
                pose_estimator.close()

            if frames_processed_local <= 0:
                raise RuntimeError('Inferensi selesai tetapi tidak ada frame yang diproses.')

            if form_valid_frames <= 0:
                form_label = 'NO POSE'
                form_score = 0
                form_summary = 'Skeleton belum cukup terlihat untuk klasifikasi form.'
            elif form_good_frames >= form_bad_frames:
                form_label = 'GOOD FORM'
                form_score = int(round((form_good_frames / float(form_valid_frames)) * 100))
                form_summary = f'Mayoritas frame menunjukkan form stabil ({form_good_frames}/{form_valid_frames} frame).'
            else:
                form_label = 'BAD FORM'
                form_score = int(round((form_bad_frames / float(form_valid_frames)) * 100))
                form_summary = f'Mayoritas frame menunjukkan form tidak stabil ({form_bad_frames}/{form_valid_frames} frame).'

            update_progress(
                analysis_request_id,
                stage='pose_form_analysis',
                detail=f'Klasifikasi skeleton: {form_label} ({form_score}%).',
                progress=84,
                status='processing',
                extra={
                    'form_label': form_label,
                    'form_score': form_score,
                    'form_summary': form_summary,
                    'form_good_frames': form_good_frames,
                    'form_bad_frames': form_bad_frames,
                    'form_evaluated_frames': form_valid_frames,
                },
            )

            return {
                'frames_processed': frames_processed_local,
                'shots_taken': int(shot_state.shots_taken),
                'shots_made': int(shot_state.shots_made),
                'form_analysis': {
                    'label': form_label,
                    'score': form_score,
                    'summary': form_summary,
                    'good_frames': form_good_frames,
                    'bad_frames': form_bad_frames,
                    'evaluated_frames': form_valid_frames,
                    'last_frame_label': form_last_label,
                    'last_frame_score': form_last_score,
                    'last_frame_summary': form_last_summary,
                },
            }

        update_progress(
            analysis_request_id,
            stage='inference_started',
            detail='Inferensi YOLO + scoring OpenCV + skeleton aktif dimulai.',
            progress=30,
            status='processing',
        )

        try:
            summary = _process_stream(requested_device)
        except Exception as infer_err:
            current_device = requested_device.lower() if requested_device else 'auto'
            if current_device != 'cpu' and _should_retry_on_cpu(infer_err):
                warnings.append('GPU tidak kompatibel untuk inferensi. Sistem mengulang dengan CPU.')
                update_progress(
                    analysis_request_id,
                    stage='gpu_fallback_cpu',
                    detail='GPU tidak kompatibel, inferensi diulang pakai CPU.',
                    progress=48,
                    status='processing',
                )
                requested_device = 'cpu'
                if os.path.exists(raw_output_path):
                    try:
                        os.remove(raw_output_path)
                    except Exception:
                        pass
                summary = _process_stream('cpu')
            else:
                raise

        frames_processed = int(summary['frames_processed'])
        shots_taken = int(summary['shots_taken'])
        shots_made = int(summary['shots_made'])

        if not os.path.exists(raw_output_path) or os.path.getsize(raw_output_path) == 0:
            raise RuntimeError('Processed video file is empty.')

        update_progress(
            analysis_request_id,
            stage='encoding_compatibility',
            detail='Menyiapkan video agar kompatibel browser.',
            progress=90,
            status='processing',
        )

        output_fixed = output_path.replace('.mp4', '_fixed.mp4')
        ffmpeg_cmd = [
            'ffmpeg',
            '-y',
            '-i',
            raw_output_path,
            '-c:v',
            'libx264',
            '-preset',
            'fast',
            '-pix_fmt',
            'yuv420p',
            '-movflags',
            '+faststart',
            output_fixed,
        ]

        try:
            subprocess.run(ffmpeg_cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if os.path.exists(output_fixed) and os.path.getsize(output_fixed) > 0:
                os.replace(output_fixed, output_path)
            else:
                raise RuntimeError('ffmpeg tidak menghasilkan output file valid.')
        except Exception as ffmpeg_err:
            shutil.copy2(raw_output_path, output_path)
            warnings.append(f'ffmpeg re-encode gagal ({ffmpeg_err}), memakai output langsung pipeline OpenCV.')
            update_progress(
                analysis_request_id,
                stage='ffmpeg_reencode_skipped',
                detail='Re-encode gagal, memakai output langsung OpenCV.',
                progress=95,
                status='processing',
            )

        if os.path.exists(raw_output_path):
            try:
                os.remove(raw_output_path)
            except Exception:
                pass

        if not os.path.exists(output_path) or os.path.getsize(output_path) == 0:
            raise RuntimeError('Output video final kosong.')

        mark_upload_history_completed(
            entry_id=history_entry_id,
            stored_output_filename=output_filename,
            output_path=output_path,
            shots_taken=shots_taken,
            shots_made=shots_made,
            frames_processed=frames_processed,
            model_id=model_id,
            detector_source='kaggle_yolo_stream',
            form_label=summary.get('form_analysis', {}).get('label', 'NO POSE'),
            form_score=summary.get('form_analysis', {}).get('score', 0),
            form_summary=summary.get('form_analysis', {}).get('summary', ''),
        )

        update_progress(
            analysis_request_id,
            stage='completed',
            detail=f'Analisis selesai. Frames {frames_processed}, shots {shots_made}/{shots_taken}.',
            progress=100,
            status='done',
            extra={
                'frames_processed': frames_processed,
                'frames_total': total_frames,
                'shots_taken': shots_taken,
                'shots_made': shots_made,
                'detector_source': 'kaggle_yolo_stream',
                'model_id': model_id,
                'form_label': summary.get('form_analysis', {}).get('label', 'NO POSE'),
                'form_score': summary.get('form_analysis', {}).get('score', 0),
                'form_summary': summary.get('form_analysis', {}).get('summary', ''),
                'form_good_frames': summary.get('form_analysis', {}).get('good_frames', 0),
                'form_bad_frames': summary.get('form_analysis', {}).get('bad_frames', 0),
                'form_evaluated_frames': summary.get('form_analysis', {}).get('evaluated_frames', 0),
                'output_video': f'/api/video/{output_filename}?t={int(time.time())}',
                'config': {
                    'model_id': model_id,
                    'enable_pose': True,
                    'hoop_detection_mode': hoop_detection_mode,
                    'analysis_priority': 'kaggle_flow',
                    'detector_source': 'kaggle_yolo_stream',
                    'scoring_method': 'opencv_tracking_rules',
                    'skeleton_mode': 'always_on',
                    'yolo_conf': yolo_conf,
                    'yolo_imgsz': yolo_imgsz,
                    'yolo_device': requested_device or 'auto',
                },
                'warnings': warnings,
                'message': 'Video processed with YOLO detection, OpenCV scoring, and always-on skeleton.',
            },
        )

        return {
            'status': 'success',
            'message': 'Video processed with YOLO detection, OpenCV scoring, and always-on skeleton.',
            'analysis_request_id': analysis_request_id,
            'shots_taken': shots_taken,
            'shots_made': shots_made,
            'frames_processed': frames_processed,
            'output_video': f'/api/video/{output_filename}?t={int(time.time())}',
            'form_analysis': summary.get('form_analysis', {}),
            'config': {
                'model_id': model_id,
                'enable_pose': True,
                'hoop_detection_mode': hoop_detection_mode,
                'analysis_priority': 'kaggle_flow',
                'detector_source': 'kaggle_yolo_stream',
                'scoring_method': 'opencv_tracking_rules',
                'skeleton_mode': 'always_on',
                'yolo_conf': yolo_conf,
                'yolo_imgsz': yolo_imgsz,
                'yolo_device': requested_device or 'auto',
            },
            'warnings': warnings,
        }, 200

    except Exception as err:
        if history_entry_id is not None:
            try:
                mark_upload_history_failed(history_entry_id, str(err))
            except Exception:
                pass
        update_progress(
            analysis_request_id,
            stage='failed',
            detail=f'Analisis gagal: {err}',
            progress=100,
            status='failed',
        )
        return {'error': str(err), 'analysis_request_id': analysis_request_id}, 500
