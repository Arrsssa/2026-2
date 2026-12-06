import argparse
import json
import re
from time import monotonic, sleep
from uuid import uuid4

import requests


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def main() -> None:
    parser = argparse.ArgumentParser(description='로컬 API에서 시연용 댓글, FAQ 호출과 중복 방지를 확인합니다.')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--comment-id', default=f'demo-{uuid4().hex[:10]}')
    parser.add_argument('--lang', choices=('ko', 'ru'), default='ko')
    args = parser.parse_args()
    url = f'http://127.0.0.1:{args.port}'
    demo = requests.get(f'{url}/api/demo', params={'lang': args.lang}, timeout=5)
    demo.raise_for_status()
    case = demo.json()
    event = {name: case[name] for name in ('post_id', 'author', 'content')}
    event.update(comment_id=args.comment_id, platform='demo')
    detail_url = f'{url}/api/comments/{requests.utils.quote(args.comment_id, safe="")}'

    sent_at = monotonic()
    response = requests.post(f'{url}/webhook/comment', json=event, timeout=8)
    webhook_seconds = round(monotonic() - sent_at, 3)
    response.raise_for_status()
    receipt = response.json()
    print(f'POST {response.status_code} ({webhook_seconds}s): {receipt}', flush=True)
    require(response.status_code == 202 and receipt['status'] == 'pending' and not receipt['duplicate'],
            '새 댓글이 처리 대기 상태로 접수되어야 합니다.')

    deadline = monotonic() + 70
    statuses = [receipt['status']]
    while True:
        response = requests.get(detail_url, timeout=5)
        response.raise_for_status()
        record = response.json()
        if record['status'] != statuses[-1]:
            statuses.append(record['status'])
        if record['status'] in {'completed', 'failed', 'skipped'}:
            break
        require(monotonic() < deadline, f'답변 초안이 생성되지 않았습니다. 처리 상태: {statuses}.')
        sleep(0.2)

    response = requests.post(f'{url}/webhook/comment', json=event, timeout=5)
    response.raise_for_status()
    duplicate = response.json()
    history = requests.get(f'{url}/api/comments', timeout=5)
    history.raise_for_status()
    matches = [item for item in history.json() if item['comment_id'] == args.comment_id]
    print(json.dumps({
        'comment': event['content'],
        'statuses': statuses,
        'model': record['model'],
        'tool_calls': record['tool_calls'],
        'draft': record['draft'],
        'error_code': record['error_code'],
        'error': record['error'],
        'duplicate_status': response.status_code,
        'duplicate': duplicate,
        'records_with_id': len(matches),
    }, ensure_ascii=False, indent=2))

    require(response.status_code == 200 and duplicate['duplicate'] and matches == [record],
            '중복 요청이 내역을 변경했거나 중복으로 인식되지 않았습니다.')
    require(record['status'] == 'completed', '댓글 처리 상태가 완료가 아닙니다.')
    require(len(record['tool_calls']) == 1 and record['tool_calls'][0]['name'] == 'lookup_faq',
            'lookup_faq 호출 내역이 한 건이어야 합니다.')
    require(record['tool_calls'][0]['result'] == case['faq'], '도구의 응답이 시연용 FAQ와 일치해야 합니다.')
    for text in (record['tool_calls'][0]['result'], record['draft']):
        require('29000' in re.sub(r'\D', '', text), 'FAQ와 답변 초안에 Study Light 가격이 포함되어야 합니다.')


if __name__ == '__main__':
    main()
