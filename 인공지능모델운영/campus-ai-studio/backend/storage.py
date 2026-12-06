"""Transactional SQLite storage for comments and reply settings."""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from .schemas import Comment, IncomingComment, ReplySettings


class RetryConflict(Exception):
    """The requested failure is no longer the current attempt."""


class CommentStore:
    def __init__(self, path: str | Path = ':memory:') -> None:
        self._lock = Lock()
        if str(path) != ':memory:':
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False, timeout=30, isolation_level=None)
        self._db.execute('PRAGMA busy_timeout = 30000')
        with self._lock, self._transaction():
            self._db.execute('CREATE TABLE IF NOT EXISTS comments (seq INTEGER PRIMARY KEY AUTOINCREMENT, comment_id TEXT NOT NULL UNIQUE, payload TEXT NOT NULL)')
            self._db.execute('CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY CHECK (id = 1), payload TEXT NOT NULL)')
            self._db.execute('INSERT OR IGNORE INTO settings(id, payload) VALUES (1, ?)',
                             (ReplySettings().model_dump_json(),))
            # A lost background task requires an explicit manual retry.
            for comment_id, payload in self._db.execute('SELECT comment_id, payload FROM comments'):
                comment = Comment.model_validate_json(payload)
                if comment.status in ('pending', 'processing'):
                    failed = comment.model_copy(update={
                        'status': 'failed', 'processed_at': datetime.now(timezone.utc),
                        'error_code': 'interrupted',
                        'error': '서버가 재시작되어 처리가 중단되었습니다. 다시 시도해 주세요.',
                    })
                    self._db.execute('UPDATE comments SET payload = ? WHERE comment_id = ?',
                                     (failed.model_dump_json(), comment_id))

    def _transaction(self):
        return _Transaction(self._db)

    def _settings(self) -> ReplySettings:
        payload = self._db.execute('SELECT payload FROM settings WHERE id = 1').fetchone()[0]
        return ReplySettings.model_validate_json(payload)

    def _get(self, comment_id: str) -> Comment | None:
        row = self._db.execute('SELECT payload FROM comments WHERE comment_id = ?', (comment_id,)).fetchone()
        return Comment.model_validate_json(row[0]) if row else None

    def accept(self, event: IncomingComment) -> tuple[Comment, ReplySettings, bool]:
        with self._lock, self._transaction():
            settings = self._settings()
            existing = self._get(event.comment_id)
            if existing is not None:
                return existing, settings, True
            now = datetime.now(timezone.utc)
            comment = Comment(
                **event.model_dump(), status='pending' if settings.auto_reply else 'skipped',
                attempt=1 if settings.auto_reply else 0, received_at=now,
                processed_at=None if settings.auto_reply else now,
            )
            self._db.execute('INSERT INTO comments(comment_id, payload) VALUES (?, ?)',
                             (comment.comment_id, comment.model_dump_json()))
            return comment, settings, False

    def retry_failed(self, comment_id: str, failed_attempt: int) -> tuple[Comment, ReplySettings] | None:
        with self._lock, self._transaction():
            comment = self._get(comment_id)
            if comment is None:
                return None
            if comment.status != 'failed' or comment.attempt != failed_attempt:
                raise RetryConflict
            queued = comment.model_copy(update={
                'status': 'pending', 'attempt': comment.attempt + 1,
                'started_at': None, 'processed_at': None, 'draft': None,
                'model': None, 'error_code': None, 'error': None, 'tool_calls': [],
            })
            self._db.execute('UPDATE comments SET payload = ? WHERE comment_id = ?',
                             (queued.model_dump_json(), comment_id))
            return queued, self._settings()

    def get(self, comment_id: str) -> Comment | None:
        with self._lock:
            return self._get(comment_id)

    def list(self) -> list[Comment]:
        with self._lock:
            rows = self._db.execute('SELECT payload FROM comments ORDER BY seq DESC').fetchall()
            return [Comment.model_validate_json(row[0]) for row in rows]

    def save(self, comment: Comment) -> None:
        with self._lock, self._transaction():
            previous = self._get(comment.comment_id)
            if previous is None or previous.attempt != comment.attempt:
                raise RetryConflict
            if previous.status not in ('pending', 'processing'):
                raise RetryConflict
            if comment.status == 'processing' and previous.status != 'pending':
                raise RetryConflict
            self._db.execute('UPDATE comments SET payload = ? WHERE comment_id = ?',
                             (comment.model_dump_json(), comment.comment_id))

    def update_settings(self, changes: dict) -> ReplySettings:
        with self._lock, self._transaction():
            settings = self._settings().model_copy(update=changes)
            self._db.execute('UPDATE settings SET payload = ? WHERE id = 1',
                             (settings.model_dump_json(),))
            return settings

    def read_settings(self) -> ReplySettings:
        with self._lock:
            return self._settings()

    def close(self) -> None:
        with self._lock:
            self._db.close()


class _Transaction:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def __enter__(self):
        self.connection.execute('BEGIN IMMEDIATE')

    def __exit__(self, kind, _error, _traceback):
        self.connection.execute('ROLLBACK' if kind else 'COMMIT')
