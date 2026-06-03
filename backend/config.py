import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(__file__)
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
PROCESSED_FOLDER = os.path.join(BASE_DIR, 'processed')
PROGRESS_FOLDER = os.path.join(BASE_DIR, 'progress')
MODELS_DIR = os.path.join(BASE_DIR, 'models')
UPLOAD_HISTORY_DB_PATH = os.path.join(BASE_DIR, 'upload_history.sqlite3')

MODEL_EXTENSIONS = ('.pt',)
MAX_CONTENT_LENGTH = 500 * 1024 * 1024
VIDEO_RETENTION_SECONDS = int(os.getenv('VIDEO_RETENTION_SECONDS', '1800'))
SECRET_KEY = os.getenv('SECRET_KEY', 'default-secret-key')
CORS_ORIGINS = ["*"]

for required_dir in (UPLOAD_FOLDER, PROCESSED_FOLDER, PROGRESS_FOLDER, MODELS_DIR):
    os.makedirs(required_dir, exist_ok=True)
