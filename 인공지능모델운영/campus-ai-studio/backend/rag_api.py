from fastapi import APIRouter, HTTPException, UploadFile

from .rag import MAX_BYTES, Answer, IndexedFile, Question, RagError, RagService
from .settings import GeminiConfig


def rag_router(config: GeminiConfig) -> APIRouter:
    router = APIRouter(prefix='/api/rag', tags=['문서 질의응답'])
    service = RagService(config)

    @router.post('/documents', status_code=201)
    def index_document(file: UploadFile) -> IndexedFile:
        try:
            return service.index(file.filename or '', file.file.read(MAX_BYTES + 1))
        except RagError as exc:
            raise HTTPException(exc.status, detail=exc.code) from exc
        finally:
            file.file.close()

    @router.post('/documents/{document_id}/questions')
    def ask_document(document_id: str, question: Question) -> Answer:
        try:
            return service.ask(document_id, question)
        except RagError as exc:
            raise HTTPException(exc.status, detail=exc.code) from exc

    return router
