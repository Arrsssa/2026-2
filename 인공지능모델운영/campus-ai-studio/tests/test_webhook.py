from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest import TestCase
from unittest.mock import Mock

from fastapi.testclient import TestClient

from backend.agent import GeneratedReply, GenerationError, ReplyAgent
from backend.main import create_app
from backend.storage import CommentStore


COMMENT = {'comment_id': 'test-1', 'post_id': 'post-demo', 'author': 'demo', 'content': 'Где студия?'}


class WebhookTests(TestCase):
    def setUp(self):
        self.agent = Mock(spec=ReplyAgent)
        self.agent.generate.return_value = GeneratedReply('Проверочный черновик', 'fake-model', [])
        self.store = CommentStore()
        self.client = TestClient(create_app(agent=self.agent, store=self.store))

    def test_concurrent_and_later_duplicates_do_not_start_generation_twice(self):
        started, release = Event(), Event()

        def slow_generate(*args):
            started.set()
            if not release.wait(5):
                raise TimeoutError('test did not release generator')
            return self.agent.generate.return_value

        self.agent.generate.side_effect = slow_generate
        with ThreadPoolExecutor(max_workers=1) as executor:
            first = executor.submit(self.client.post, '/webhook/comment', json=COMMENT)
            try:
                self.assertTrue(started.wait(5))
                self.assertEqual(self.client.get('/api/comments/test-1').json()['status'], 'processing')
                duplicate = self.client.post('/webhook/comment', json={**COMMENT, 'content': 'Подмена текста'})
                self.assertEqual(duplicate.status_code, 200)
                self.assertTrue(duplicate.json()['duplicate'])
            finally:
                release.set()

        self.assertEqual(first.result().status_code, 202)
        self.assertEqual(first.result().json()['status'], 'pending')
        self.assertTrue(self.client.post('/webhook/comment', json=COMMENT).json()['duplicate'])
        records = self.client.get('/api/comments').json()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]['content'], COMMENT['content'])
        self.assertEqual(records[0]['status'], 'completed')
        self.assertIsNotNone(records[0]['processed_at'])
        self.agent.generate.assert_called_once()

    def test_invalid_fields_do_not_create_records(self):
        for name in COMMENT:
            with self.subTest(field=name):
                missing = {key: value for key, value in COMMENT.items() if key != name}
                for payload in (missing, {**COMMENT, name: 123}, {**COMMENT, name: '   '}):
                    self.assertEqual(self.client.post('/webhook/comment', json=payload).status_code, 422)
        self.assertEqual(self.client.get('/api/comments').json(), [])
        self.assertEqual(self.client.get('/api/comments/unknown').status_code, 404)
        self.agent.generate.assert_not_called()

    def test_demo_defaults_to_korean_and_can_be_requested_in_russian(self):
        korean = self.client.get('/api/demo').json()
        russian = self.client.get('/api/demo?lang=ru').json()
        self.assertIn('가격', korean['content'])
        self.assertIn('29 000', korean['faq'])
        self.assertIn('лампа', russian['content'])
        self.assertIn('29 000', russian['faq'])
        invalid = self.client.get('/api/demo?lang=en')
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(invalid.json()['detail'][0]['msg'], '지원하는 값 중 하나를 선택해 주세요.')
        self.agent.generate.assert_not_called()

    def test_settings_apply_and_disabled_mode_skips_generation(self):
        self.assertEqual(self.client.patch('/api/settings', json={'tone': 'краткий'}).status_code, 200)
        self.client.post('/webhook/comment', json=COMMENT)
        self.agent.generate.assert_called_once_with(COMMENT['content'], 'concise')
        self.assertEqual(self.client.patch('/api/settings', json={'auto_reply': False}).json(), {
            'auto_reply': False, 'tone': 'concise',
        })
        self.assertFalse(self.client.get('/api/settings').json()['auto_reply'])
        self.assertEqual(self.client.patch('/api/settings', json={'auto_reply': None}).status_code, 422)
        second = {**COMMENT, 'comment_id': 'disabled'}
        self.assertEqual(self.client.post('/webhook/comment', json=second).json()['status'], 'skipped')
        record = self.client.get('/api/comments/disabled').json()
        self.assertEqual(record['status'], 'skipped')
        self.assertIsNone(record['draft'])
        self.assertEqual(self.agent.generate.call_count, 1)

    def test_generation_failure_is_recorded_and_service_continues(self):
        self.agent.generate.side_effect = GenerationError('llm_api', 'Gemini 요청이 실패했습니다 (HTTP 403).')
        self.client.post('/webhook/comment', json=COMMENT)
        failed = self.client.get('/api/comments/test-1').json()
        self.assertEqual(failed['status'], 'failed')
        self.assertEqual(failed['error_code'], 'llm_api')
        self.assertEqual(failed['error'], 'Gemini 요청이 실패했습니다 (HTTP 403).')
        self.agent.generate.side_effect = None
        self.client.post('/webhook/comment', json={**COMMENT, 'comment_id': 'after-error'})
        self.assertEqual(self.client.get('/api/comments/after-error').json()['status'], 'completed')

    def test_retry_reuses_record_and_rejects_concurrent_duplicate(self):
        self.agent.generate.side_effect = GenerationError('llm_timeout', 'Gemini 응답 시간이 초과되었습니다.')
        self.client.post('/webhook/comment', json=COMMENT)
        path = '/api/comments/test-1'
        failed = self.client.get(path).json()
        self.assertEqual(failed['status'], 'failed')
        self.assertEqual(failed['attempt'], 1)
        payload = {'failed_attempt': failed['attempt']}
        started, release = Event(), Event()

        def slow_retry(*args):
            started.set()
            if not release.wait(5):
                raise TimeoutError('test did not release retry')
            return self.agent.generate.return_value

        self.agent.generate.side_effect = slow_retry
        with ThreadPoolExecutor(max_workers=1) as executor:
            accepted = executor.submit(self.client.post, f'{path}/retry', json=payload)
            try:
                self.assertTrue(started.wait(5))
                current = self.client.get(path).json()
                self.assertEqual((current['status'], current['attempt']), ('processing', 2))
                self.assertIsNone(current['processed_at'])
                self.assertIsNone(current['error_code'])
                self.assertEqual(self.client.post(f'{path}/retry', json=payload).status_code, 409)
            finally:
                release.set()

        receipt = accepted.result()
        self.assertEqual(receipt.status_code, 202)
        self.assertEqual((receipt.json()['status'], receipt.json()['attempt']), ('pending', 2))
        self.assertEqual(self.client.post(f'{path}/retry', json=payload).status_code, 409)
        records = self.client.get('/api/comments').json()
        self.assertEqual(len(records), 1)
        completed = records[0]
        self.assertEqual(completed['comment_id'], failed['comment_id'])
        self.assertEqual(completed['received_at'], failed['received_at'])
        self.assertEqual(completed['content'], failed['content'])
        self.assertEqual(completed['status'], 'completed')
        self.assertEqual(completed['draft'], self.agent.generate.return_value.draft)
        self.assertIsNone(completed['error'])
        self.assertEqual(self.agent.generate.call_count, 2)

    def test_failed_retry_replaces_error_and_rejects_stale_attempt(self):
        self.agent.generate.side_effect = [
            GenerationError('llm_timeout', 'Gemini 응답 시간이 초과되었습니다.'),
            GenerationError('tool_error', 'FAQ를 검색하지 못했습니다.'),
            self.agent.generate.return_value,
        ]
        self.client.post('/webhook/comment', json=COMMENT)
        path = '/api/comments/test-1'
        payload = {'failed_attempt': 1}
        self.assertEqual(self.client.post(f'{path}/retry', json=payload).status_code, 202)
        failed = self.client.get(path).json()
        self.assertEqual((failed['status'], failed['attempt']), ('failed', 2))
        self.assertEqual((failed['error_code'], failed['error']), ('tool_error', 'FAQ를 검색하지 못했습니다.'))
        self.assertEqual(self.client.post(f'{path}/retry', json=payload).status_code, 409)
        self.assertEqual(self.agent.generate.call_count, 2)
        self.assertEqual(self.client.post(f'{path}/retry', json={'failed_attempt': 2}).status_code, 202)
        self.assertEqual(self.client.get(path).json()['status'], 'completed')
        self.assertEqual(len(self.client.get('/api/comments').json()), 1)

    def test_retry_requires_an_existing_failed_record_and_valid_attempt(self):
        self.client.post('/webhook/comment', json=COMMENT)
        path = '/api/comments/test-1/retry'
        self.assertEqual(self.client.post(path, json={'failed_attempt': 1}).status_code, 409)
        self.assertEqual(self.client.post('/api/comments/unknown/retry', json={'failed_attempt': 1}).status_code, 404)
        for payload in ({}, {'failed_attempt': 0}, {'failed_attempt': '1'}):
            self.assertEqual(self.client.post(path, json=payload).status_code, 422)
        self.agent.generate.assert_called_once()
