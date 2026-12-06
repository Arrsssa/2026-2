from unittest import TestCase
from unittest.mock import Mock

from fastapi.testclient import TestClient

from backend.agent import GeneratedReply, ReplyAgent
from backend.main import create_app
from backend.storage import CommentStore
from backend.tools import faq_answer, lookup_faq
from frontend.i18n import TEXT


class ProductDemoTests(TestCase):
    def test_examples_search_distinct_facts_and_missing_discount(self):
        examples = TEXT['ko']['demo_examples_list']
        self.assertEqual(len(examples), 4)
        price = lookup_faq.invoke({'query': examples[0]})
        contents = lookup_faq.invoke({'query': examples[1]})
        combined = lookup_faq.invoke({'query': examples[2]})
        discount = lookup_faq.invoke({'query': examples[3]})
        self.assertIn('29 000', price)
        self.assertNotIn('케이블', price)
        self.assertIn('케이블', contents)
        self.assertNotIn('29 000', contents)
        self.assertIn('29 000', combined)
        self.assertIn('케이블', combined)
        self.assertIn('확인이 필요', discount)
        self.assertNotIn('할인율', discount)
        self.assertIn('кабель', faq_answer('Сколько стоит и что входит в комплект?', 'ru'))
        self.assertIn('29 000', faq_answer('Сколько стоит и что входит в комплект?', 'ru'))
        self.assertIn('2~3영업일', faq_answer('배송은 얼마나 걸리나요?', 'ko'))
        self.assertNotIn('29 000', faq_answer('배송은 얼마나 걸리나요?', 'ko'))

    def test_free_text_uses_webhook_and_sqlite_without_duplicate(self):
        agent = Mock(spec=ReplyAgent)
        agent.generate.return_value = GeneratedReply('Проверочный черновик', 'fake-model', [])
        client = TestClient(create_app(agent=agent, store=CommentStore()))
        event = {'comment_id': 'free-question', 'post_id': 'post-demo', 'author': 'demo',
                 'content': '밝기 모드는 몇 가지예요?', 'platform': 'demo'}
        self.assertEqual(client.post('/webhook/comment', json={**event, 'content': '  '}).status_code, 422)
        self.assertEqual(client.post('/webhook/comment', json=event).status_code, 202)
        self.assertEqual(client.get('/api/comments/free-question').json()['content'], event['content'])
        self.assertTrue(client.post('/webhook/comment', json=event).json()['duplicate'])
        self.assertEqual(len(client.get('/api/comments').json()), 1)
        agent.generate.assert_called_once_with(event['content'], 'friendly')
