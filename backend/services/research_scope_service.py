import os

from utils.parsing import safe_float, safe_int, str_to_bool


def read_model_map_metric():
    for env_key in ('MODEL_MAP', 'MODEL_MAP50_95', 'MODEL_MAP50'):
        value = safe_float(os.getenv(env_key))
        if value is not None:
            return value
    return None


def research_scope_payload():
    default_not_supported = [
        'multi-player-analysis',
        'dribbling-analysis',
        'passing-analysis',
        'other-non-shooting-techniques',
    ]
    not_supported_raw = (os.getenv('RESEARCH_NOT_SUPPORTED', '') or '').strip()
    if not_supported_raw:
        not_supported = [item.strip() for item in not_supported_raw.split(',') if item.strip()]
    else:
        not_supported = default_not_supported

    sample_every_n_frames = safe_int(os.getenv('RESEARCH_SAMPLE_EVERY_N_FRAMES'), 5)
    if not sample_every_n_frames or sample_every_n_frames < 1:
        sample_every_n_frames = 5

    min_attempts = safe_int(os.getenv('RESEARCH_MIN_SHOOTING_ATTEMPTS'), 10)
    if not min_attempts or min_attempts < 1:
        min_attempts = 10

    duration_seconds = safe_int(os.getenv('RESEARCH_VIDEO_DURATION_SECONDS'), 120)
    if not duration_seconds or duration_seconds < 1:
        duration_seconds = 120

    return {
        'scope': {
            'single_player_only': str_to_bool(os.getenv('RESEARCH_SINGLE_PLAYER_ONLY', 'true'), default=True),
            'shooting_only': str_to_bool(os.getenv('RESEARCH_SHOOTING_ONLY', 'true'), default=True),
            'video_environment': (os.getenv('RESEARCH_VIDEO_ENVIRONMENT', 'outdoor') or 'outdoor').strip(),
            'recommended_video_duration_seconds': duration_seconds,
            'sample_every_n_frames': sample_every_n_frames,
            'minimum_recommended_shooting_attempts': min_attempts,
        },
        'limitations': {
            'not_supported': not_supported,
        },
        'evaluation_metrics': {
            'precision': safe_float(os.getenv('MODEL_PRECISION')),
            'recall': safe_float(os.getenv('MODEL_RECALL')),
            'f1_score': safe_float(os.getenv('MODEL_F1_SCORE')),
            'map': read_model_map_metric(),
            'note': (os.getenv('MODEL_METRICS_NOTE', '') or '').strip(),
        },
    }
