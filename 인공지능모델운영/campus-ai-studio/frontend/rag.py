from hashlib import sha256

import requests
import streamlit as st

from frontend.rag_batch import show_batch


LABELS = {
    'ko': {
        'file': '텍스트 PDF 또는 TXT 파일',
        'choose': '파일 선택',
        'file_help': '최대 4MB · PDF 최대 30쪽 · TXT는 UTF-8 또는 BOM이 있는 UTF-16',
        'index': '문서 검색 준비',
        'indexing': '문서를 읽고 검색용으로 준비하고 있습니다.',
        'ready': '{filename} · 검색용 구절 {count}개',
        'question': '문서에 대해 질문하세요',
        'ask': '질문하기',
        'waiting': '문서에서 근거를 찾고 있습니다.',
        'answer': '답변',
        'sources': '출처 및 인용문',
        'page': '{page}쪽',
        'errors': {
            'file_size': '파일이 너무 큽니다. 4MB, 30쪽 또는 텍스트 24,000자 이내로 줄여 주세요.',
            'file_type': '텍스트 PDF 또는 TXT 파일을 올려 주세요.',
            'no_text': '파일에서 읽을 수 있는 텍스트를 찾지 못했습니다.',
            'encrypted_pdf': '암호로 보호되지 않은 PDF를 올려 주세요.',
            'invalid_pdf': 'PDF를 읽을 수 없습니다. 텍스트가 포함된 PDF를 확인해 주세요.',
            'invalid_txt': 'TXT를 UTF-8 또는 BOM이 있는 UTF-16으로 저장해 주세요.',
            'missing_key': '서버에 Gemini API 키가 설정되지 않았습니다.',
            'missing_document': '문서 검색 정보가 만료되었습니다. 문서를 다시 준비해 주세요.',
            'empty_question': '질문을 입력해 주세요.',
            'quota': 'Gemini 요청 한도에 도달했습니다. 잠시 뒤 다시 시도해 주세요.',
            'provider': 'Gemini에서 응답을 받지 못했습니다. 잠시 뒤 다시 시도해 주세요.',
            'connection': '문서 질의응답 서버에 연결할 수 없습니다. 다시 시도해 주세요.',
        },
    },
    'ru': {
        'file': 'Текстовый PDF или TXT',
        'choose': 'Выбрать файл',
        'file_help': 'До 4 МБ и 30 страниц PDF. Для TXT используйте UTF-8 или UTF-16 с BOM.',
        'index': 'Подготовить документ к поиску',
        'indexing': 'Читаем и индексируем документ.',
        'ready': '{filename} · фрагментов в индексе: {count}',
        'question': 'Вопрос по документу',
        'ask': 'Задать вопрос',
        'waiting': 'Ищем ответ в документе.',
        'answer': 'Ответ',
        'sources': 'Источники и цитаты',
        'page': 'стр. {page}',
        'errors': {
            'file_size': 'Сократите документ до 4 МБ, 30 страниц PDF или 24 000 символов текста.',
            'file_type': 'Загрузите текстовый PDF или TXT.',
            'no_text': 'В файле не удалось найти извлекаемый текст.',
            'encrypted_pdf': 'Загрузите PDF без защиты паролем.',
            'invalid_pdf': 'Не удалось прочитать PDF. Проверьте, что в файле есть текст.',
            'invalid_txt': 'Сохраните TXT в UTF-8 или UTF-16 с BOM.',
            'missing_key': 'Ключ Gemini API на сервере не настроен.',
            'missing_document': 'Индекс документа больше недоступен. Подготовьте документ снова.',
            'empty_question': 'Введите вопрос.',
            'quota': 'Достигнут лимит запросов Gemini. Попробуйте чуть позже.',
            'provider': 'Не удалось получить ответ от Gemini. Попробуйте чуть позже.',
            'connection': 'Не удалось подключиться к серверу вопросов по документам.',
        },
    },
}


def show_error(exc, labels):
    errors = labels['errors']
    code = 'connection'
    if isinstance(exc, requests.HTTPError):
        try:
            detail = exc.response.json().get('detail')
            if isinstance(detail, str) and detail in errors:
                code = detail
        except (AttributeError, ValueError):
            pass
    st.error(errors[code])


def show_rag(language, call_api):
    text = LABELS[language]
    st.html(f'''<style>
        .st-key-rag_upload [data-testid="stFileUploaderDropzoneInstructions"] {{ display: none; }}
        .st-key-rag_upload [data-testid="stFileUploaderDropzone"] button [data-testid="stMarkdownContainer"] p {{ font-size: 0; }}
        .st-key-rag_upload [data-testid="stFileUploaderDropzone"] button [data-testid="stMarkdownContainer"] p::after {{
            content: "{text['choose']}";
            font-size: 1rem;
        }}
    </style>''')
    file = st.file_uploader(text['file'], type=['pdf', 'txt'], max_upload_size=4, key='rag_upload')
    st.caption(text['file_help'])
    if file is None:
        return

    signature = (file.name, sha256(file.getbuffer()).hexdigest())
    if st.button(text['index'], key='rag_index'):
        with st.spinner(text['indexing']):
            try:
                indexed = call_api(
                    'POST', '/api/rag/documents', timeout=65,
                    files={'file': (file.name, file.getvalue())},
                )
            except (requests.RequestException, ValueError) as exc:
                show_error(exc, text)
                return
        st.session_state.rag_document = (signature, indexed)
        st.session_state.pop('rag_answer', None)

    indexed_signature, indexed = st.session_state.get('rag_document', (None, None))
    if indexed_signature != signature:
        return
    st.success(text['ready'].format(filename=indexed['filename'], count=indexed['chunk_count']))

    show_batch(language, call_api, indexed, text, show_error)

    with st.form('rag_question_form'):
        question = st.text_input(text['question'], max_chars=600, key='rag_question')
        submitted = st.form_submit_button(text['ask'])
    if submitted:
        st.session_state.pop('rag_answer', None)
        if not question.strip():
            st.error(text['errors']['empty_question'])
            return
        with st.spinner(text['waiting']):
            try:
                result = call_api(
                    'POST', f'/api/rag/documents/{indexed["document_id"]}/questions', timeout=65,
                    json={'question': question.strip(), 'language': language},
                )
            except (requests.RequestException, ValueError) as exc:
                show_error(exc, text)
                return
        st.session_state.rag_answer = (indexed['document_id'], language, result)

    document_id, answer_language, result = st.session_state.get('rag_answer', (None, None, None))
    if document_id != indexed['document_id'] or answer_language != language:
        return
    st.subheader(text['answer'])
    if not result['found']:
        st.info(result['answer'])
        return
    st.text(result['answer'])
    st.subheader(text['sources'])
    for source in result['citations']:
        label = source['filename']
        if source['page'] is not None:
            label += ' · ' + text['page'].format(page=source['page'])
        st.text(label)
        st.text(source['quote'])
