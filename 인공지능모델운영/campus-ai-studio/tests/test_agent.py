import json
from unittest import TestCase

import httpx

from backend.agent import GEMINI_URL, GeminiChatOpenAI, GenerationError, ReplyAgent
from backend.settings import GeminiConfig


class AgentTests(TestCase):
    def setUp(self):
        self.config = GeminiConfig(api_key='test-only-key')

    def run_with_transport(self, handler, content='시제품 시연용 토큰은 어디에서 받을 수 있나요?'):
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            model = GeminiChatOpenAI(
                model=self.config.model, api_key=self.config.api_key, base_url=GEMINI_URL,
                http_client=client, use_responses_api=False, max_retries=0,
            )
            return ReplyAgent(self.config, model).generate(content, 'concise')

    def test_product_double_question_sends_both_facts_to_model(self):
        question = '가격이 얼마고, 구성품은 뭐가 들어 있나요?'
        seen = []

        def fake_provider(request):
            payload = json.loads(request.content)
            if not seen:
                seen.append('called')
                return self.completion({'content': None, 'tool_calls': [{
                    'id': 'product-faq-call', 'type': 'function',
                    'function': {'name': 'lookup_faq', 'arguments': json.dumps({'query': question}, ensure_ascii=False)},
                }]}, 'tool_calls')
            evidence = payload['messages'][-1]['content']
            seen.append(evidence)
            return self.completion({'content': f'가격 ₩29 000, USB-C 케이블 포함. {evidence}'})

        result = self.run_with_transport(fake_provider, question)
        self.assertEqual(len(result.tool_calls), 1)
        self.assertIn('29 000', result.tool_calls[0].result)
        self.assertIn('USB-C 케이블', result.tool_calls[0].result)
        self.assertEqual(result.tool_calls[0].result, seen[1])
        self.assertIn('29 000', result.draft)
        self.assertIn('USB-C 케이블', result.draft)

    def completion(self, message, finish_reason='stop'):
        return httpx.Response(200, json={
            'id': 'test-completion', 'object': 'chat.completion', 'created': 1, 'model': self.config.model,
            'choices': [{'index': 0, 'finish_reason': finish_reason, 'message': {'role': 'assistant', **message}}],
        })

    def test_real_faq_runs_and_chat_openai_sends_result_and_gemini_signature(self):
        requests = []
        result_seen_by_model = []

        def fake_provider(request):
            payload = json.loads(request.content)
            requests.append(payload)
            if len(requests) == 1:
                return self.completion({'content': None, 'tool_calls': [{
                    'id': 'test-call-id',
                    'type': 'function',
                    'function': {'name': 'lookup_faq', 'arguments': '{"query":"시제품 시연용 토큰"}'},
                    'extra_content': {'google': {'thought_signature': 'test-signature'}},
                }]}, 'tool_calls')
            result_seen_by_model.append(payload['messages'][-1]['content'])
            return self.completion({'content': result_seen_by_model[-1]})

        result = self.run_with_transport(fake_provider)
        self.assertEqual(len(requests), 2)
        self.assertEqual(requests[0]['tools'][0]['function']['name'], 'lookup_faq')
        self.assertIn('간결하게', requests[0]['messages'][0]['content'])
        signature = requests[1]['messages'][-2]['tool_calls'][0]['extra_content']['google']['thought_signature']
        self.assertEqual(signature, 'test-signature')
        self.assertEqual(requests[1]['messages'][-1]['tool_call_id'], 'test-call-id')
        self.assertIn('C-17', result.draft)
        self.assertIn('수요일', result.draft)
        self.assertIn('16:40', result.draft)
        self.assertEqual(result.draft, result_seen_by_model[0])
        self.assertEqual(result.tool_calls[0].result, result_seen_by_model[0])

    def test_provider_errors_are_summarized_without_response_body(self):
        with self.assertRaises(GenerationError) as raised:
            self.run_with_transport(lambda _: httpx.Response(403, json={'error': 'sensitive-provider-body'}))
        self.assertEqual(raised.exception.code, 'llm_api')
        self.assertEqual(str(raised.exception), 'Gemini 요청이 실패했습니다 (HTTP 403).')

    def test_empty_draft_is_detected(self):
        with self.assertRaises(GenerationError) as raised:
            self.run_with_transport(lambda _: self.completion({'content': ' '}))
        self.assertEqual(raised.exception.code, 'empty_draft')
