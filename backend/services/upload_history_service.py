import os
import sqlite3
import time
from typing import Any

from config import UPLOAD_HISTORY_DB_PATH, VIDEO_RETENTION_SECONDS


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(UPLOAD_HISTORY_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_upload_history_db() -> None:
    with _connect() as conn:
        conn.execute('PRAGMA journal_mode=WAL;')
        conn.execute(
            '''
            CREATE TABLE IF NOT EXISTS upload_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                analysis_request_id TEXT NOT NULL,
                original_filename TEXT NOT NULL,
                stored_input_filename TEXT NOT NULL,
                input_path TEXT NOT NULL,
                input_mime TEXT NOT NULL DEFAULT '',
                input_size INTEGER NOT NULL DEFAULT 0,
                input_blob BLOB,
                status TEXT NOT NULL DEFAULT 'processing',
                error_message TEXT NOT NULL DEFAULT '',
                shots_taken INTEGER NOT NULL DEFAULT 0,
                shots_made INTEGER NOT NULL DEFAULT 0,
                frames_processed INTEGER NOT NULL DEFAULT 0,
                model_id TEXT NOT NULL DEFAULT '',
                detector_source TEXT NOT NULL DEFAULT '',
                stored_output_filename TEXT NOT NULL DEFAULT '',
                output_path TEXT NOT NULL DEFAULT '',
                output_size INTEGER NOT NULL DEFAULT 0,
                output_blob BLOB,
                form_label TEXT NOT NULL DEFAULT '',
                form_score INTEGER NOT NULL DEFAULT 0,
                form_summary TEXT NOT NULL DEFAULT '',
                created_at_ms INTEGER NOT NULL,
                updated_at_ms INTEGER NOT NULL,
                expires_at_ms INTEGER NOT NULL
            )
            '''
        )
        conn.execute(
            '''
            CREATE INDEX IF NOT EXISTS idx_upload_history_expires
            ON upload_history(expires_at_ms)
            '''
        )
        conn.execute(
            '''
            CREATE INDEX IF NOT EXISTS idx_upload_history_created
            ON upload_history(created_at_ms DESC)
            '''
        )
        existing_columns = {
            str(row['name'])
            for row in conn.execute('PRAGMA table_info(upload_history)').fetchall()
        }
        for column_name, column_type in (
            ('form_label', "TEXT NOT NULL DEFAULT ''"),
            ('form_score', 'INTEGER NOT NULL DEFAULT 0'),
            ('form_summary', "TEXT NOT NULL DEFAULT ''"),
        ):
            if column_name not in existing_columns:
                conn.execute(f'ALTER TABLE upload_history ADD COLUMN {column_name} {column_type}')


def _read_blob(path: str) -> bytes:
    if not path or not os.path.exists(path) or not os.path.isfile(path):
        return b''
    with open(path, 'rb') as file_handle:
        return file_handle.read()


def _safe_size(path: str) -> int:
    if not path or not os.path.exists(path) or not os.path.isfile(path):
        return 0
    try:
        return int(os.path.getsize(path))
    except Exception:
        return 0


def _safe_remove(path: str) -> None:
    if not path:
        return
    try:
        if os.path.exists(path) and os.path.isfile(path):
            os.remove(path)
    except Exception:
        pass


def _retention_window_ms() -> int:
    return int(max(60, VIDEO_RETENTION_SECONDS) * 1000)


def cleanup_expired_upload_history() -> int:
    initialize_upload_history_db()
    now_ms = int(time.time() * 1000)

    with _connect() as conn:
        expired_rows = conn.execute(
            '''
            SELECT id, input_path, output_path
            FROM upload_history
            WHERE expires_at_ms <= ?
            ''',
            (now_ms,),
        ).fetchall()

        if not expired_rows:
            return 0

        expired_ids = [int(row['id']) for row in expired_rows]
        conn.executemany(
            'DELETE FROM upload_history WHERE id = ?',
            [(expired_id,) for expired_id in expired_ids],
        )

    for row in expired_rows:
        _safe_remove(str(row['input_path'] or ''))
        _safe_remove(str(row['output_path'] or ''))

    return len(expired_rows)


def create_upload_history_entry(
    analysis_request_id: str,
    original_filename: str,
    stored_input_filename: str,
    input_path: str,
    model_id: str,
    detector_source: str,
    input_mime: str = 'video/mp4',
) -> int:
    initialize_upload_history_db()

    now_ms = int(time.time() * 1000)
    expires_at_ms = now_ms + _retention_window_ms()
    input_size = _safe_size(input_path)
    input_blob = _read_blob(input_path)

    with _connect() as conn:
        cursor = conn.execute(
            '''
            INSERT INTO upload_history (
                analysis_request_id,
                original_filename,
                stored_input_filename,
                input_path,
                input_mime,
                input_size,
                input_blob,
                status,
                model_id,
                detector_source,
                created_at_ms,
                updated_at_ms,
                expires_at_ms
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'processing', ?, ?, ?, ?, ?)
            ''',
            (
                analysis_request_id,
                original_filename,
                stored_input_filename,
                input_path,
                input_mime,
                input_size,
                sqlite3.Binary(input_blob),
                model_id,
                detector_source,
                now_ms,
                now_ms,
                expires_at_ms,
            ),
        )
        return int(cursor.lastrowid)


def mark_upload_history_completed(
    entry_id: int,
    stored_output_filename: str,
    output_path: str,
    shots_taken: int,
    shots_made: int,
    frames_processed: int,
    model_id: str,
    detector_source: str,
    form_label: str = '',
    form_score: int = 0,
    form_summary: str = '',
) -> None:
    initialize_upload_history_db()

    now_ms = int(time.time() * 1000)
    expires_at_ms = now_ms + _retention_window_ms()
    output_size = _safe_size(output_path)
    output_blob = _read_blob(output_path)

    with _connect() as conn:
        conn.execute(
            '''
            UPDATE upload_history
            SET status = 'completed',
                error_message = '',
                shots_taken = ?,
                shots_made = ?,
                frames_processed = ?,
                model_id = ?,
                detector_source = ?,
                stored_output_filename = ?,
                output_path = ?,
                output_size = ?,
                output_blob = ?,
                form_label = ?,
                form_score = ?,
                form_summary = ?,
                updated_at_ms = ?,
                expires_at_ms = ?
            WHERE id = ?
            ''',
            (
                int(shots_taken),
                int(shots_made),
                int(frames_processed),
                str(model_id or ''),
                str(detector_source or ''),
                str(stored_output_filename or ''),
                str(output_path or ''),
                output_size,
                sqlite3.Binary(output_blob),
                str(form_label or ''),
                int(form_score or 0),
                str(form_summary or ''),
                now_ms,
                expires_at_ms,
                int(entry_id),
            ),
        )


def mark_upload_history_failed(entry_id: int, error_message: str) -> None:
    initialize_upload_history_db()

    now_ms = int(time.time() * 1000)
    expires_at_ms = now_ms + _retention_window_ms()
    with _connect() as conn:
        conn.execute(
            '''
            UPDATE upload_history
            SET status = 'failed',
                error_message = ?,
                updated_at_ms = ?,
                expires_at_ms = ?
            WHERE id = ?
            ''',
            (str(error_message or ''), now_ms, expires_at_ms, int(entry_id)),
        )


def list_upload_history(limit: int = 200) -> list[dict[str, Any]]:
    initialize_upload_history_db()
    cleanup_expired_upload_history()

    safe_limit = max(1, min(int(limit), 500))
    now_ms = int(time.time() * 1000)

    with _connect() as conn:
        rows = conn.execute(
            '''
            SELECT
                id,
                analysis_request_id,
                original_filename,
                stored_input_filename,
                input_mime,
                input_size,
                status,
                error_message,
                shots_taken,
                shots_made,
                frames_processed,
                model_id,
                detector_source,
                stored_output_filename,
                output_size,
                form_label,
                form_score,
                form_summary,
                created_at_ms,
                updated_at_ms,
                expires_at_ms
            FROM upload_history
            ORDER BY created_at_ms DESC
            LIMIT ?
            ''',
            (safe_limit,),
        ).fetchall()

    payload: list[dict[str, Any]] = []
    for row in rows:
        output_filename = str(row['stored_output_filename'] or '')
        updated_at_ms = int(row['updated_at_ms'] or 0)
        output_video = f'/api/video/{output_filename}?t={updated_at_ms}' if output_filename else ''

        expires_at_ms = int(row['expires_at_ms'] or 0)
        expires_in_seconds = max(0, int((expires_at_ms - now_ms) / 1000))

        payload.append(
            {
                'id': int(row['id']),
                'analysis_request_id': str(row['analysis_request_id'] or ''),
                'original_filename': str(row['original_filename'] or ''),
                'stored_input_filename': str(row['stored_input_filename'] or ''),
                'input_mime': str(row['input_mime'] or ''),
                'input_size': int(row['input_size'] or 0),
                'status': str(row['status'] or 'unknown'),
                'error_message': str(row['error_message'] or ''),
                'shots_taken': int(row['shots_taken'] or 0),
                'shots_made': int(row['shots_made'] or 0),
                'frames_processed': int(row['frames_processed'] or 0),
                'model_id': str(row['model_id'] or ''),
                'detector_source': str(row['detector_source'] or ''),
                'stored_output_filename': output_filename,
                'output_size': int(row['output_size'] or 0),
                'output_video': output_video,
                'form_label': str(row['form_label'] or ''),
                'form_score': int(row['form_score'] or 0),
                'form_summary': str(row['form_summary'] or ''),
                'form_analysis': {
                    'label': str(row['form_label'] or ''),
                    'score': int(row['form_score'] or 0),
                    'summary': str(row['form_summary'] or ''),
                },
                'created_at_ms': int(row['created_at_ms'] or 0),
                'updated_at_ms': updated_at_ms,
                'expires_at_ms': expires_at_ms,
                'expires_in_seconds': expires_in_seconds,
            }
        )

    return payload


initialize_upload_history_db()
