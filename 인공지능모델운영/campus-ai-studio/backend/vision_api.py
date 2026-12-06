import logging

from fastapi import APIRouter, HTTPException, UploadFile

from .vision import MAX_BYTES, Classification, Detections, VisionError, VisionModels, decode_photo


logger = logging.getLogger(__name__)


def vision_router() -> APIRouter:
    router = APIRouter(prefix='/api/vision', tags=['컴퓨터 비전'])
    models = VisionModels()

    def run(file: UploadFile, inference):
        try:
            photo = decode_photo(file.file.read(MAX_BYTES + 1))
            return inference(photo)
        except VisionError as exc:
            raise HTTPException(exc.status, detail=exc.code) from exc
        except Exception as exc:
            logger.error('Vision inference failed (%s)', type(exc).__name__)
            raise HTTPException(500, detail='inference_failed') from exc
        finally:
            file.file.close()

    @router.post('/classify', summary='고양이·강아지 분류')
    def classify(file: UploadFile) -> Classification:
        return run(file, models.classify)

    @router.post('/detect', summary='객체 탐지')
    def detect(file: UploadFile) -> Detections:
        return run(file, models.detect)

    return router
