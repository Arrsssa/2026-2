from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from fastapi.testclient import TestClient

from backend.agent import GeneratedReply, GenerationError, ReplyAgent
from backend.main import create_app
from backend.schemas import IncomingComment
from backend.storage import CommentStore


EVENT = {'comment_id': 'persist-1', 'post_id': 'demo', 'author': 'student', 'content': 'Where is the studio?'}


class SqliteStorageTests(TestCase):
    def test_restart_duplicate_settings_and_manual_retry(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'comments.sqlite3'
            first_agent = Mock(spec=ReplyAgent)
            first_agent.generate.return_value = GeneratedReply('Saved draft', 'fake-model', [])
            first_store = CommentStore(path)
            first = TestClient(create_app(agent=first_agent, store=first_store))
            self.assertEqual(first.patch('/api/settings', json={'tone': 'concise'}).status_code, 200)
            self.assertEqual(first.post('/webhook/comment', json=EVENT).status_code, 202)
            original = first.get('/api/comments/persist-1').json()
            self.assertEqual(original['status'], 'completed')
            first_store.close()

            second_agent = Mock(spec=ReplyAgent)
            second_agent.generate.return_value = GeneratedReply('Retried draft', 'fake-model', [])
            second_store = CommentStore(path)
            second = TestClient(create_app(agent=second_agent, store=second_store))
            self.assertEqual(second.get('/api/settings').json()['tone'], 'concise')
            self.assertEqual(second.get('/api/comments/persist-1').json(), original)
            duplicate = second.post('/webhook/comment', json={**EVENT, 'content': 'Changed'})
            self.assertEqual((duplicate.status_code, duplicate.json()['duplicate']), (200, True))
            self.assertEqual(len(second.get('/api/comments').json()), 1)
            second_agent.generate.assert_not_called()

            failed_event = {**EVENT, 'comment_id': 'failed-1'}
            second_agent.generate.side_effect = GenerationError('llm_timeout', 'Test timeout')
            second.post('/webhook/comment', json=failed_event)
            self.assertEqual(second.get('/api/comments/failed-1').json()['status'], 'failed')
            second_store.close()
            third_agent = Mock(spec=ReplyAgent)
            third_agent.generate.return_value = GeneratedReply('Recovered draft', 'fake-model', [])
            third_store = CommentStore(path)
            third = TestClient(create_app(agent=third_agent, store=third_store))
            retry = third.post('/api/comments/failed-1/retry', json={'failed_attempt': 1})
            self.assertEqual(retry.status_code, 202)
            self.assertEqual(third.get('/api/comments/failed-1').json()['status'], 'completed')
            self.assertEqual(third.get('/api/comments/failed-1').json()['attempt'], 2)
            self.assertEqual(third.post('/api/comments/failed-1/retry', json={'failed_attempt': 1}).status_code, 409)
            third_agent.generate.assert_called_once()
            self.assertEqual(len(third.get('/api/comments').json()), 2)
            third_store.close()

    def test_pending_and_processing_become_manual_failures_on_restart(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'comments.sqlite3'
            store = CommentStore(path)
            pending, _, _ = store.accept(IncomingComment(**EVENT))
            other = IncomingComment(**{**EVENT, 'comment_id': 'processing-1'})
            processing, _, _ = store.accept(other)
            store.save(processing.model_copy(update={'status': 'processing'}))
            store.close()
            recovered = CommentStore(path)
            for comment_id in (pending.comment_id, other.comment_id):
                comment = recovered.get(comment_id)
                self.assertEqual((comment.status, comment.error_code, comment.attempt), ('failed', 'interrupted', 1))
                self.assertIsNotNone(comment.processed_at)
                _, _, duplicate = recovered.accept(IncomingComment(**{**EVENT, 'comment_id': comment_id}))
                self.assertTrue(duplicate)
            recovered.close()
