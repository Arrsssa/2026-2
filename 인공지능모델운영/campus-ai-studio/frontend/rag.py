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
        'single_help': '한 번에 질문 하나를 입력하세요. 여러 질문은 위의 Golden Set TXT로 실행하세요.',
        'prompt_title': 'Golden Set 만들기 · AI 프롬프트 복사',
        'prompt_help': '아래 프롬프트를 파일을 검색하고 읽을 수 있는 AI 채팅에 붙여 넣으세요. 받은 PDF와 질문 TXT를 각각 따로 올리세요.',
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
        'single_help': 'Здесь задавай один вопрос за раз. Для нескольких используй блок Golden Set выше.',
        'prompt_title': 'Как сделать Golden Set · промпт для LLM',
        'prompt_help': 'Скопируй промпт в чат с ИИ, который умеет находить и читать файлы. На этой странице подготовь PDF, а TXT загрузи в блок Golden Set.',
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


GOLDEN_SET_PROMPTS = {
    'ko': '''공개적으로 다운로드할 수 있는 짧은 PDF를 하나 찾아 주세요. 자료 제목과 PDF 직접 다운로드 링크를 채팅에 남겨 주세요. 직접 열어서 텍스트를 선택할 수 있는지 확인하세요. 스캔본과 암호가 걸린 파일은 피하고, 4MB, 30쪽, 추출 텍스트 24,000자 이내의 자료를 고르세요. 링크나 내용을 확인할 수 없다면 추측하지 말고 알려 주세요.

PDF를 읽고 Golden Set 질문 10개를 만드세요. 8개는 PDF 안에서 답을 찾을 수 있어야 하고, 2개는 주제와 관련 있지만 PDF에 답이 없어야 합니다. 답이 없는 질문은 중간에 섞고, 파일에는 표시하지 마세요. 모든 질문을 한국어와 러시아어로 한 줄씩 작성하세요.

golden_set.txt를 UTF-8로 만들어 첨부해 주세요. 아래 형식으로 1번부터 10번까지 작성하세요. 파일에는 질문만 넣고 정답, 페이지, 링크, 설명, 코드 블록 표시를 넣지 마세요. 파일 첨부가 안 되면 채팅의 별도 코드 블록으로 TXT 내용을 보여 주세요.

ВОПРОСЫ
1. KO: [한국어 질문]
RU: [같은 질문의 러시아어 번역]
2. KO: [한국어 질문]
RU: [같은 질문의 러시아어 번역]

답안은 TXT 밖의 채팅에만 별도로 적어 주세요. 번호별로 짧은 예상 답변과 PDF 페이지를 적고, 답이 없는 두 문항에는 «문서에 답 없음»이라고 표시하세요.''',
    'ru': '''Найди один короткий PDF в открытом доступе. В чате укажи название и прямую ссылку на PDF. Открой его и проверь, что из него можно извлечь текст. Выбери PDF без пароля, не скан: до 4 МБ, 30 страниц и 24 000 символов извлечённого текста. Если не можешь проверить ссылку или прочитать документ, скажи об этом и ничего не выдумывай.

Составь 10 вопросов по PDF: на 8 есть ответ в документе, на 2 тематически уместных вопроса ответа нет. Перемешай их, не отмечай вопросы без ответа в файле. Для каждого дай один и тот же вопрос по-корейски и по-русски.

Приложи golden_set.txt в UTF-8. Используй формат ниже и нумерацию от 1 до 10. В файле только вопросы: без ответов, страниц, ссылок, пояснений и разметки. Если не можешь приложить файл, покажи его содержимое отдельным блоком кода в чате.

ВОПРОСЫ
1. KO: [вопрос по-корейски]
RU: [тот же вопрос по-русски]
2. KO: [вопрос по-корейски]
RU: [тот же вопрос по-русски]

Ответы напиши отдельно в чате, вне TXT. Для каждого номера дай короткий ожидаемый ответ и страницу PDF, а для двух вопросов без ответа напиши «В документе нет ответа».''',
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
    with st.expander(text['prompt_title']):
        st.caption(text['prompt_help'])
        st.code(GOLDEN_SET_PROMPTS[language], language=None, wrap_lines=True)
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
        st.caption(text['single_help'])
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
