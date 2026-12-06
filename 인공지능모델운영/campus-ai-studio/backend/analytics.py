from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse


router = APIRouter(prefix='/api/analytics', tags=['데이터 분석 · 타이타닉'])
RESULTS = Path(__file__).resolve().parents[1] / 'data' / 'analytics' / 'results.json'


@router.get('/results', response_class=FileResponse, summary='미리 계산한 데이터 분석 결과')
def analytics_results() -> FileResponse:
    if not RESULTS.is_file():
        raise HTTPException(503, detail='analytics_results_unavailable')
    return FileResponse(RESULTS, media_type='application/json')
