from hashlib import sha256
import re

import requests
import streamlit as st


LABELS = {
    'ko': {
        'title': 'Golden Set · 여러 질문 한 번에 실행',
        'upload': '질문 파일 선택 (TXT)',
        'language': '질문 언어',
        'help': '문서는 위에서 준비하고, 질문 파일은 여기에 올리세요. 정답은 모델에 보내지 않습니다.',
        'invalid': 'Golden Set TXT 형식을 확인해 주세요. 최대 10개의 KO/RU 질문을 읽을 수 있습니다.',
        'preview': '질문 미리보기',
        'run': '질문 {count}개 실행',
        'resume': '남은 질문 {count}개 실행',
        'again': '처음부터 다시 실행',
        'results': '실행 결과: {done}/{total}',
        'download': '결과 TXT 다운로드',
        'not_found': '문서에서 답을 찾지 못함',
        'failed': '이 질문에서 실행이 중단되었습니다. 완료된 답변은 유지됩니다.',
    },
    'ru': {
        'title': 'Golden Set · пакет вопросов',
        'upload': 'Выбрать файл с вопросами (TXT)',
        'language': 'Язык вопросов',
        'help': 'Документ подготовь выше, а сюда загрузи TXT с вопросами. Ключ модели не передаётся.',
        'invalid': 'Проверь формат TXT: ожидается golden set с 1–10 вопросами на KO/RU.',
        'preview': 'Предпросмотр вопросов',
        'run': 'Запустить вопросы ({count})',
        'resume': 'Продолжить (осталось {count})',
        'again': 'Прогнать заново',
        'results': 'Результаты прогона: {done}/{total}',
        'download': 'Скачать результаты TXT',
        'not_found': 'Ответ в документе не найден',
        'failed': 'Прогон остановился на этом вопросе. Готовые ответы сохранены.',
    },
}
MAX_BYTES = 64 * 1024
KO_LINE = re.compile(r'([1-9][0-9]*)\.\s+KO:\s*(.+)')
RU_LINE = re.compile(r'RU:\s*(.+)')


def parse_questions(raw, language):
    """Only accept question lines before the answer key; never pass through raw text."""
    if len(raw) > MAX_BYTES or language not in ('ko', 'ru'):
        raise ValueError('invalid batch')
    lines = [line.strip() for line in raw.decode('utf-8-sig').splitlines()]
    start = lines.index('ВОПРОСЫ')
    stop = lines.index('КЛЮЧ ДЛЯ ПРОВЕРКИ', start + 1) if 'КЛЮЧ ДЛЯ ПРОВЕРКИ' in lines[start + 1:] else len(lines)
    pairs = []
    pending = None
    for line in lines[start + 1:stop]:
        if not line or set(line) == {'-'}:
            continue
        ko = KO_LINE.fullmatch(line)
        ru = RU_LINE.fullmatch(line)
        if ko and pending is None:
            pending = (int(ko[1]), ko[2].strip())
        elif ru and pending is not None:
            pairs.append((*pending, ru[1].strip()))
            pending = None
        else:
            raise ValueError('invalid question line')
    if pending is not None or not 1 <= len(pairs) <= 10:
        raise ValueError('invalid batch size')
    if [row[0] for row in pairs] != list(range(1, len(pairs) + 1)):
        raise ValueError('invalid numbering')
    if any(not 1 <= len(value) <= 600 for row in pairs for value in row[1:]):
        raise ValueError('invalid question size')
    return [(number, ko if language == 'ko' else ru) for number, ko, ru in pairs]


def citation_label(source, rag_labels):
    label = source['filename']
    if source['page'] is not None:
        label += ' · ' + rag_labels['page'].format(page=source['page'])
    return label


def report_text(results, questions, labels, rag_labels):
    lines = [labels['results'].format(done=len(results), total=len(questions)), '']
    for (number, question), result in zip(questions, results):
        lines.extend([f'{number}. {question}', result['answer']])
        for source in result['citations']:
            lines.extend([citation_label(source, rag_labels), source['quote']])
        lines.append('')
    return '\n'.join(lines)


def show_batch(language, call_api, indexed, rag_labels, show_error):
    labels = LABELS[language]
    with st.expander(labels['title']):
        st.caption(labels['help'])
        file = st.file_uploader(labels['upload'], type=['txt'], max_upload_size=1, key='rag_batch_upload')
        if file is None:
            return
        selected = st.radio(labels['language'], ['ko', 'ru'], horizontal=True,
                            format_func={'ko': '한국어', 'ru': 'Русский'}.get, key='rag_batch_language')
        raw = file.getvalue()
        try:
            questions = parse_questions(raw, selected)
        except ValueError:
            st.error(labels['invalid'])
            return
        st.caption(labels['preview'])
        st.text('\n'.join(f'{n}. {q}' for n, q in questions))
        key = (indexed['document_id'], sha256(raw).hexdigest(), selected)
        old_key, old_results = st.session_state.get('rag_batch', (None, []))
        results = list(old_results) if key == old_key else []
        remaining = len(questions) - len(results)
        button = labels['again'] if not remaining else labels['resume' if results else 'run'].format(count=remaining)
        if st.button(button, key='rag_batch_run'):
            if not remaining:
                results = []
            st.session_state.rag_batch = (key, list(results))
            progress = st.progress(len(results) / len(questions))
            for n, q in questions[len(results):]:
                try:
                    result = call_api(
                        'POST', f'/api/rag/documents/{indexed["document_id"]}/questions', timeout=65,
                        json={'question': q, 'language': selected},
                    )
                except (requests.RequestException, ValueError) as exc:
                    st.warning(f'{n}. {labels["failed"]}')
                    show_error(exc, rag_labels)
                    break
                results.append(result)
                st.session_state.rag_batch = (key, list(results))
                progress.progress(len(results) / len(questions))
        if results:
            st.subheader(labels['results'].format(done=len(results), total=len(questions)))
            for (n, q), result in zip(questions, results):
                st.text(f'{n}. {q}')
                if result['found']:
                    st.text(result['answer'])
                    for source in result['citations']:
                        st.caption(citation_label(source, rag_labels))
                        st.text(source['quote'])
                else:
                    st.info(f'{labels["not_found"]}: {result["answer"]}')
            st.download_button(labels['download'], report_text(results, questions, labels, rag_labels),
                               file_name=f'{file.name[:-4]}-{selected}-results.txt', mime='text/plain',
                               key='rag_batch_download')

