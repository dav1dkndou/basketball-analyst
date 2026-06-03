import json
import os
import time

from config import PROCESSED_FOLDER, PROGRESS_FOLDER, UPLOAD_FOLDER, VIDEO_RETENTION_SECONDS


def safe_request_id(request_id: str):
    if not request_id:
        return None
    cleaned = ''.join(ch for ch in str(request_id) if ch.isalnum() or ch in ('-', '_'))
    cleaned = cleaned[:96]
    return cleaned or None


def progress_file_path(request_id: str):
    safe_id = safe_request_id(request_id)
    if not safe_id:
        return None
    return os.path.join(PROGRESS_FOLDER, f'{safe_id}.json')


def read_progress(request_id: str):
    path = progress_file_path(request_id)
    if not path or not os.path.exists(path):
        return None
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            return json.load(handle)
    except Exception:
        return None


def write_progress(payload: dict):
    request_id = safe_request_id(payload.get('analysis_request_id'))
    path = progress_file_path(request_id)
    if not path:
        return

    temp_path = f'{path}.tmp'
    with open(temp_path, 'w', encoding='utf-8') as handle:
        json.dump(payload, handle, ensure_ascii=True)
    os.replace(temp_path, path)


def update_progress(
    request_id: str,
    stage: str,
    detail: str,
    progress: int,
    status: str = 'processing',
    extra: dict | None = None,
):
    """Upsert processing state so progress endpoint works across gunicorn workers."""
    safe_id = safe_request_id(request_id)
    if not safe_id:
        return

    now_ms = int(time.time() * 1000)
    payload = read_progress(safe_id) or {
        'analysis_request_id': safe_id,
        'status': 'pending',
        'progress': 0,
        'current_stage': 'pending',
        'started_at': now_ms,
        'updated_at': now_ms,
        'steps': [],
    }

    payload['analysis_request_id'] = safe_id
    payload['status'] = status
    payload['progress'] = max(0, min(100, int(progress)))
    payload['current_stage'] = stage
    payload['updated_at'] = now_ms

    if extra:
        payload.update(extra)

    steps = payload.get('steps') or []
    previous_step = steps[-1] if steps else None
    if (
        previous_step is None
        or previous_step.get('stage') != stage
        or previous_step.get('detail') != detail
        or previous_step.get('progress') != payload['progress']
    ):
        steps.append({
            'id': len(steps) + 1,
            'ts': now_ms,
            'stage': stage,
            'detail': detail,
            'progress': payload['progress'],
            'status': status,
        })
        if len(steps) > 150:
            steps = steps[-150:]
        payload['steps'] = steps

    write_progress(payload)


def cleanup_old_videos(max_age_seconds=VIDEO_RETENTION_SECONDS):
    """Delete files in uploads/processed/progress older than max_age_seconds."""
    now = time.time()
    for folder in (UPLOAD_FOLDER, PROCESSED_FOLDER, PROGRESS_FOLDER):
        if os.path.exists(folder):
            for filename in os.listdir(folder):
                filepath = os.path.join(folder, filename)
                if not os.path.isfile(filepath):
                    continue
                try:
                    if now - os.path.getmtime(filepath) > max_age_seconds:
                        os.remove(filepath)
                        print(f'Auto-deleted old file: {filepath}')
                except Exception as err:
                    print(f'Error deleting file {filepath}: {err}')
