import json
from pathlib import Path
from unittest import TestCase

from langchain_core.embeddings import Embeddings
from langchain_core.runnables import RunnableLambda

from backend.rag import ModelAnswer, ModelCitation, Question, RagError, RagService, extract_documents
from backend.settings import GeminiConfig


DEMO = Path(__file__).resolve().parents[1] / 'demo' / 'studio_rules_ko.pdf'
FACT = '제출한 실습 기록지는 B-42 보관함에 9일간 보관합니다.'


class TestEmbeddings(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0] if FACT in text else [0.0, 1.0] for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return [1.0, 0.0]


class RagTests(TestCase):
    def setUp(self):
        self.rag = RagService(GeminiConfig(api_key=''))
        self.rag.embeddings = TestEmbeddings()

    def test_pdf_retrieval_limits_context_and_preserves_page(self):
        def answer(messages):
            request = json.loads(messages[-1][1])
            self.assertEqual(len(request['passages']), 2)
            self.assertIn(FACT, request['passages'][0]['passage'])
            return ModelAnswer(answer='B-42 보관함에 9일간 보관합니다.', citations=[ModelCitation(chunk_id=1, quote=FACT)])

        self.rag.generator = RunnableLambda(answer)
        info = self.rag.index(DEMO.name, DEMO.read_bytes())
        self.assertEqual(info.page_count, 2)
        self.assertGreater(info.chunk_count, 2)
        result = self.rag.ask(info.document_id, Question(question='실습 기록지는 어디에 며칠 동안 보관하나요?'))
        self.assertTrue(result.found)
        self.assertEqual(result.citations[0].page, 2)
        self.assertEqual(result.citations[0].quote, FACT)
        self.assertEqual(result.citations[0].filename, DEMO.name)

    def test_txt_citations_have_no_page_and_cannot_use_a_different_document(self):
        self.rag.index('other.pdf', DEMO.read_bytes())
        info = self.rag.index('hours.txt', '창작 실습실은 평일 오전에만 문을 엽니다.'.encode())

        def answer(messages):
            request = json.loads(messages[-1][1])
            self.assertEqual(request['passages'], [{'id': 1, 'passage': '창작 실습실은 평일 오전에만 문을 엽니다.'}])
            return ModelAnswer(answer='평일 오전입니다.', citations=[
                ModelCitation(chunk_id=1, quote='평일 오전'),
            ])

        self.rag.generator = RunnableLambda(answer)
        result = self.rag.ask(info.document_id, Question(question='언제 문을 여나요?'))
        self.assertIsNone(info.page_count)
        self.assertTrue(result.found)
        self.assertIsNone(result.citations[0].page)
        self.assertEqual(result.citations[0].quote, '평일 오전')
        self.assertEqual(result.citations[0].filename, 'hours.txt')

    def test_abstains_for_missing_evidence_and_invented_quote(self):
        info = self.rag.index(DEMO.name, DEMO.read_bytes())
        for draft in (
            ModelAnswer(answer='', citations=[]),
            ModelAnswer(answer='100원', citations=[ModelCitation(chunk_id=1, quote='야간 주차권 요금은 100원입니다.')]),
        ):
            self.rag.generator = RunnableLambda(lambda _: draft)
            result = self.rag.ask(info.document_id, Question(question='야간 주차권 가격은 얼마인가요?', language='ru'))
            self.assertFalse(result.found)
            self.assertEqual(result.citations, [])
            self.assertEqual(result.answer, 'В документе нет ответа на этот вопрос.')

    def test_rejects_invalid_or_empty_document(self):
        for filename, data, code in (
            ('binary.txt', b'\x00a', 'invalid_txt'),
            ('bad.pdf', b'garbage', 'invalid_pdf'),
            ('empty.txt', b' \n', 'no_text'),
            ('file.csv', b'a,b,c', 'file_type'),
        ):
            with self.subTest(filename=filename), self.assertRaises(RagError) as raised:
                extract_documents(filename, data)
            self.assertEqual(raised.exception.code, code)
