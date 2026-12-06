import logging
import os
from datetime import datetime, timezone

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .agent import GenerationError, ReplyAgent
from .analytics import router as analytics_router
from .rag_api import rag_router
from .schemas import Comment, DemoCase, IncomingComment, Locale, ReplySettings, RetryRequest, WebhookReceipt
from .settings import GeminiConfig
from .storage import CommentStore, RetryConflict
from .tools import faq_answer
from .vision_api import vision_router


logger = logging.getLogger(__name__)
DEMO = {
    'ko': ('데모 사용자', '가격이 얼마예요?'),
    'ru': ('Демо-пользователь', 'Сколько стоит лампа?'),
}
VALIDATION_MESSAGES = {
    'missing': '필수 항목입니다.',
    'string_type': '문자열을 입력해 주세요.',
    'string_too_short': '내용을 입력해 주세요.',
    'string_too_long': '입력값이 너무 깁니다.',
    'literal_error': '지원하는 값 중 하나를 선택해 주세요.',
    'bool_type': '참 또는 거짓 값을 입력해 주세요.',
    'extra_forbidden': '지원하지 않는 항목입니다.',
    'json_invalid': '올바른 JSON 형식으로 입력해 주세요.',
    'int_type': '정수를 입력해 주세요.',
    'greater_than_equal': '1 이상의 숫자를 입력해 주세요.',
}


def generate_draft(
    store: CommentStore, agent: ReplyAgent, comment: Comment, settings: ReplySettings,
) -> None:
    started = comment.model_copy(update={'status': 'processing', 'started_at': datetime.now(timezone.utc)})
    try:
        store.save(started)
    except Exception:
        logger.error('Could not save the processing state')
        outcome = {'status': 'failed', 'error_code': 'storage_error', 'error': '처리 상태를 저장하지 못했습니다.'}
    else:
        try:
            reply = agent.generate(started.content, settings.tone)
            outcome = {'status': 'completed', 'draft': reply.draft, 'model': reply.model, 'tool_calls': reply.tool_calls}
        except GenerationError as exc:
            logger.warning('Generation failed (%s)', exc.code)
            outcome = {'status': 'failed', 'error_code': exc.code, 'error': str(exc)}
        except Exception:
            logger.error('Unexpected agent processing failure')
            outcome = {'status': 'failed', 'error_code': 'agent_error', 'error': '댓글을 처리하지 못했습니다.'}

    try:
        store.save(started.model_copy(update={**outcome, 'processed_at': datetime.now(timezone.utc)}))
    except Exception:
        logger.error('Could not save the final processing state')
        try:
            store.save(started.model_copy(update={
                'status': 'failed',
                'processed_at': datetime.now(timezone.utc),
                'error_code': 'storage_error',
                'error': '처리 결과를 저장하지 못했습니다.',
            }))
        except Exception:
            logger.error('Could not persist the storage failure')


def create_app(agent: ReplyAgent | None = None, store: CommentStore | None = None) -> FastAPI:
    config = GeminiConfig.from_environment()
    store = store if store is not None else CommentStore(os.getenv('COMMENT_DB_PATH', 'data/local/comments.sqlite3'))
    agent = agent if agent is not None else ReplyAgent(config)
    app = FastAPI(title='Campus AI Studio · 댓글 자동 답변', version='0.2.0')
    app.include_router(rag_router(config))
    app.include_router(analytics_router)
    app.include_router(vision_router())

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, exc: RequestValidationError) -> JSONResponse:
        detail = [
            {'loc': error['loc'], 'type': error['type'],
             'msg': VALIDATION_MESSAGES.get(error['type'], '입력 형식을 확인해 주세요.')}
            for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={'detail': detail})

    @app.post('/webhook/comment', status_code=202, response_model=WebhookReceipt, responses={200: {'model': WebhookReceipt}})
    def receive(event: IncomingComment, background: BackgroundTasks, response: Response) -> WebhookReceipt:
        try:
            comment, settings, duplicate = store.accept(event)
        except Exception as exc:
            logger.error('Could not store a new comment')
            raise HTTPException(503, '저장소를 일시적으로 사용할 수 없습니다.') from exc
        if duplicate:
            response.status_code = 200
        elif comment.status == 'pending':
            background.add_task(generate_draft, store, agent, comment, settings)
        return WebhookReceipt(comment_id=comment.comment_id, status=comment.status, duplicate=duplicate)

    @app.get('/api/comments')
    def comments() -> list[Comment]:
        return store.list()

    @app.get('/api/comments/{comment_id:path}')
    def comment_details(comment_id: str) -> Comment:
        comment = store.get(comment_id)
        if comment is None:
            raise HTTPException(404, '댓글을 찾을 수 없습니다.')
        return comment

    @app.post('/api/comments/{comment_id:path}/retry', status_code=202, summary='실패한 댓글 재시도')
    def retry_comment(comment_id: str, request: RetryRequest, background: BackgroundTasks) -> Comment:
        try:
            retry = store.retry_failed(comment_id, request.failed_attempt)
        except RetryConflict as exc:
            raise HTTPException(409, '이미 재시도했거나 현재 재시도할 수 없는 상태입니다.') from exc
        except Exception as exc:
            logger.error('Could not queue the retry')
            raise HTTPException(503, '저장소를 일시적으로 사용할 수 없습니다.') from exc
        if retry is None:
            raise HTTPException(404, '댓글을 찾을 수 없습니다.')
        comment, settings = retry
        background.add_task(generate_draft, store, agent, comment, settings)
        return comment

    @app.get('/api/settings')
    def settings() -> ReplySettings:
        return store.read_settings()

    @app.patch('/api/settings')
    def update_settings(changes: ReplySettings) -> ReplySettings:
        return store.update_settings(changes.model_dump(exclude_unset=True))

    @app.get('/api/demo', summary='시연용 댓글과 FAQ 예시')
    def demo(lang: Locale = 'ko') -> DemoCase:
        author, content = DEMO[lang]
        return DemoCase(post_id='post-demo', author=author, content=content, faq=faq_answer(content, lang))

    return app
