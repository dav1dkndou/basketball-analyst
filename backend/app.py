import threading
import time

from flask import Flask
from flask_cors import CORS

from config import (
    CORS_ORIGINS,
    MAX_CONTENT_LENGTH,
    PROCESSED_FOLDER,
    PROGRESS_FOLDER,
    SECRET_KEY,
    UPLOAD_FOLDER,
)
from routes import register_routes
from services.progress_service import cleanup_old_videos
from services.upload_history_service import cleanup_expired_upload_history

app = Flask(__name__)
app.config['SECRET_KEY'] = SECRET_KEY
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['PROCESSED_FOLDER'] = PROCESSED_FOLDER
app.config['PROGRESS_FOLDER'] = PROGRESS_FOLDER

CORS(app, origins=CORS_ORIGINS)
register_routes(app)


def _background_cleanup_worker() -> None:
    while True:
        try:
            cleanup_old_videos()
            cleanup_expired_upload_history()
        except Exception as cleanup_err:
            print(f'[WARN] background cleanup error: {cleanup_err}')
        time.sleep(60)


def _start_background_cleanup() -> None:
    thread = threading.Thread(
        target=_background_cleanup_worker,
        name='video-retention-cleanup',
        daemon=True,
    )
    thread.start()


_start_background_cleanup()


if __name__ == '__main__':
    app.run(debug=True, port=5000)
