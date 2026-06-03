import os

import cv2
from ultralytics import YOLO

from config import BASE_DIR, MODEL_EXTENSIONS, MODELS_DIR

loaded_models = {}
AUTO_BEST_MODEL_ID = 'best-available'


def _is_model_file(path):
    return bool(path) and os.path.isfile(path) and path.lower().endswith(MODEL_EXTENSIONS)


def _scan_best_weights(search_root):
    if not search_root or not os.path.isdir(search_root):
        return []

    candidates = []
    for root, _, files in os.walk(search_root):
        if 'best.pt' in files and os.path.basename(root).lower() == 'weights':
            candidate_path = os.path.abspath(os.path.join(root, 'best.pt'))
            if _is_model_file(candidate_path):
                candidates.append(candidate_path)
    return candidates


def _discover_auto_best_model_path():
    env_direct_path_keys = ('YOLO_MODEL_PATH', 'BEST_MODEL_PATH')
    for key in env_direct_path_keys:
        value = (os.getenv(key, '') or '').strip()
        if _is_model_file(value):
            return os.path.abspath(value)

    direct_best = os.path.join(MODELS_DIR, 'best.pt')
    if _is_model_file(direct_best):
        return os.path.abspath(direct_best)

    roots = [
        os.path.join(BASE_DIR, 'runs'),
        '/kaggle/working/runs',
    ]
    extra_roots = (os.getenv('YOLO_SEARCH_ROOTS', '') or '').strip()
    if extra_roots:
        roots.extend([item for item in extra_roots.split(os.pathsep) if item])

    discovered = []
    for root in roots:
        discovered.extend(_scan_best_weights(root))

    if discovered:
        discovered = sorted(set(discovered), key=lambda path: os.path.getmtime(path), reverse=True)
        return discovered[0]

    local_models = []
    if os.path.exists(MODELS_DIR):
        for file_name in os.listdir(MODELS_DIR):
            candidate_path = os.path.join(MODELS_DIR, file_name)
            if _is_model_file(candidate_path):
                local_models.append(os.path.abspath(candidate_path))
    if local_models:
        local_models.sort(key=lambda path: os.path.getmtime(path), reverse=True)
        return local_models[0]

    return None


def _collect_model_entries():
    entries = []
    auto_best_path = _discover_auto_best_model_path()

    if auto_best_path:
        auto_name = os.path.basename(auto_best_path)
        entries.append(
            {
                'id': AUTO_BEST_MODEL_ID,
                'name': f'Best model otomatis ({auto_name})',
                'path': auto_best_path,
                'source': 'auto-best',
            }
        )

    if os.path.exists(MODELS_DIR):
        for file_name in sorted(os.listdir(MODELS_DIR), key=str.lower):
            candidate_path = os.path.join(MODELS_DIR, file_name)
            if not _is_model_file(candidate_path):
                continue
            entries.append(
                {
                    'id': file_name,
                    'name': file_name,
                    'path': os.path.abspath(candidate_path),
                    'source': 'models-dir',
                }
            )

    return entries


def create_video_writer(output_path, fps, width, height):
    """Create a browser-friendly VideoWriter with codec fallback."""
    for codec in ('avc1', 'mp4v'):
        writer = cv2.VideoWriter(
            output_path,
            cv2.VideoWriter_fourcc(*codec),
            fps,
            (width, height),
        )
        if writer.isOpened():
            print(f'Using output codec: {codec}')
            return writer
    raise RuntimeError('Failed to initialize video writer with avc1/mp4v codecs')


def get_available_models():
    """Return available model options, including latest auto-discovered best model."""
    return [
        {
            'id': item['id'],
            'name': item['name'],
            'source': item.get('source', 'unknown'),
        }
        for item in _collect_model_entries()
    ]


def get_model(model_id):
    entries = _collect_model_entries()
    if not entries:
        raise Exception(
            (
                f"No model files ({', '.join(MODEL_EXTENSIONS)}) found. "
                "Set YOLO_MODEL_PATH/BEST_MODEL_PATH or place a .pt file in backend/models."
            )
        )

    by_id = {entry['id']: entry for entry in entries}
    selected_entry = by_id.get(model_id) if model_id else None
    if selected_entry is None:
        selected_entry = entries[0]

    selected_model = selected_entry['id']
    selected_path = selected_entry['path']
    cache_key = f"{selected_model}::{selected_path}"

    if cache_key not in loaded_models:
        print(f'Lazy loading YOLO model {selected_model} from {selected_path}...')
        loaded_models[cache_key] = YOLO(selected_path)

    return loaded_models[cache_key]
