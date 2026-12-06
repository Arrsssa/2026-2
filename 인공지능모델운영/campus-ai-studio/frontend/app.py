from datetime import datetime
from os import getenv
from urllib.parse import quote
from uuid import uuid4

import requests
import streamlit as st

from frontend.analytics import show_analytics
from frontend.i18n import LANGUAGES, TEXT
from frontend.rag import show_rag
from frontend.vision import show_vision


API = getenv('COMMENT_API_URL', 'http://127.0.0.1:8000').rstrip('/')
API_ERRORS = (requests.RequestException, ValueError)


def call_api(method: str, path: str, *, timeout=5, **kwargs):
    response = requests.request(method, f'{API}{path}', timeout=timeout, **kwargs)
    response.raise_for_status()
    return response.json()


def received_time(comment: dict) -> str:
    received = datetime.fromisoformat(comment['received_at']).astimezone()
    return received.isoformat(sep=' ', timespec='seconds')


def save_language():
    if st.session_state.lang == 'ko':
        st.query_params.pop('lang', None)
    else:
        st.query_params['lang'] = st.session_state.lang


def navigate(module):
    if module == 'home':
        st.query_params.pop('module', None)
    else:
        st.query_params['module'] = module


def request_retry(detail, path, text):
    if not st.button(text['retry'], key=f'retry-{detail["comment_id"]}-{detail["attempt"]}'):
        return
    try:
        call_api('POST', f'{path}/retry', json={'failed_attempt': detail['attempt']})
    except requests.HTTPError as exc:
        if exc.response.status_code == 409:
            st.warning(text['retry_conflict'])
        else:
            st.error(text['retry_error'])
    except API_ERRORS:
        st.error(text['retry_error'])
    else:
        st.session_state.retry_watch = path
        st.rerun()


@st.fragment(run_every=0.75)
def watch_retry(path, text):
    try:
        detail = call_api('GET', path)
    except API_ERRORS:
        st.error(text['detail_error'])
        return
    if detail['status'] in ('pending', 'processing'):
        st.caption(text['retry_waiting'])
    else:
        st.session_state.pop('retry_watch', None)
        st.rerun()


def show_history(comments, text, language):
    statuses = text['statuses']
    total, pending, completed, failed = st.columns(4)
    total.metric(text['total'], len(comments))
    for column, status in zip((pending, completed, failed), ('pending', 'completed', 'failed')):
        column.metric(statuses[status], sum(comment['status'] == status for comment in comments))

    if not comments:
        st.info(text['empty'])
        return

    st.table([
        {
            text['author']: comment['author'],
            text['content']: comment['content'],
            text['received']: received_time(comment),
            text['status']: statuses[comment['status']],
            text['draft']: comment['draft'] or '',
        }
        for comment in comments
    ])

    comment_id = st.selectbox(
        text['pick'], [comment['comment_id'] for comment in comments], key='selected_comment',
        placeholder=text['pick'],
    )
    path = f'/api/comments/{quote(comment_id, safe="")}'
    try:
        detail = call_api('GET', path)
    except API_ERRORS:
        st.error(text['detail_error'])
        return

    st.subheader(text['details'])
    st.text(f'{text["author"]}: {detail["author"]} · {text["post"]}: {detail["post_id"]} · '
            f'{text["received"]}: {received_time(detail)}')
    st.text(detail['content'])
    st.text(f'{text["status"]}: {statuses[detail["status"]]}')
    if detail['status'] == 'failed':
        errors = text['errors']
        message = detail['error'] if language == 'ko' else errors.get(detail['error_code'])
        st.error(message or errors['unknown'])
        if 'attempt' in detail:
            request_retry(detail, path, text)
    if detail['draft']:
        st.subheader(text['draft'])
        st.text(detail['draft'])
    if detail['tool_calls']:
        with st.expander(text['tool_calls']):
            st.caption(detail['model'])
            for call in detail['tool_calls']:
                st.text(f'{call["name"]}({call["query"]}) · {call["id"]}')
                st.text(call['result'])


def show_settings(settings, text):
    tones = text['tones']
    with st.form('reply_settings'):
        auto_reply = st.toggle(text['auto_reply'], value=settings['auto_reply'], key='auto_reply')
        tone = st.radio(
            text['tone'], list(tones), index=list(tones).index(settings['tone']),
            format_func=tones.__getitem__, horizontal=True, key='reply_tone',
        )
        save = st.form_submit_button(text['save'])
    st.caption(text['off_hint'])
    if save:
        try:
            call_api('PATCH', '/api/settings', json={'auto_reply': auto_reply, 'tone': tone})
        except API_ERRORS:
            st.error(text['save_error'])
        else:
            st.success(text['saved'])


def fill_demo_example():
    if selected := st.session_state.get('demo_example'):
        st.session_state.demo_content = selected


@st.fragment(run_every=0.75)
def show_demo_result(comment_id, text, language):
    try:
        detail = call_api('GET', f'/api/comments/{quote(comment_id, safe="")}')
    except API_ERRORS:
        st.error(text['detail_error'])
        return
    st.caption(f'{comment_id} · {text["statuses"][detail["status"]]}')
    if detail['status'] == 'failed':
        st.error(detail['error'] if language == 'ko' else text['errors'].get(detail['error_code'], text['errors']['unknown']))
        request_retry(detail, f'/api/comments/{quote(comment_id, safe="")}', text)
    if detail['tool_calls']:
        st.subheader(text['demo_facts'])
        for call in detail['tool_calls']:
            st.text(call['result'])
    if detail['draft']:
        st.subheader(text['draft'])
        st.text(detail['draft'])


def show_demo(case, text, language):
    question, card = st.columns([3, 2])
    with question:
        st.selectbox(text['demo_examples'], text['demo_examples_list'], index=None,
                     key='demo_example', on_change=fill_demo_example)
        content = st.text_area(text['demo_comment'], key='demo_content', height=130, max_chars=4000)
    with card.container(border=True):
        st.subheader(text['demo_product'])
        for fact in text['demo_product_facts']:
            st.write(fact)
        st.caption(text['demo_disclaimer'])
    if st.button(text['demo_send'], key='send_demo'):
        if not content.strip():
            st.warning(text['demo_empty'])
            return
        event = {name: case[name] for name in ('post_id', 'author')}
        event['content'] = content.strip()
        event.update(comment_id=f'demo-{uuid4().hex[:10]}', platform='demo')
        try:
            receipt = call_api('POST', '/webhook/comment', json=event)
        except API_ERRORS:
            st.error(text['demo_error'])
        else:
            st.session_state.demo_result_id = receipt['comment_id']
            st.success(text['demo_sent'].format(comment_id=receipt['comment_id']))
    if comment_id := st.session_state.get('demo_result_id'):
        show_demo_result(comment_id, text, language)


def show_comments(text, language):
    st.button(text['refresh'], key='refresh')
    history_tab, settings_tab, demo_tab = st.tabs([text['history'], text['settings'], text['demo']])
    try:
        comments = call_api('GET', '/api/comments')
        settings = call_api('GET', '/api/settings')
        case = call_api('GET', '/api/demo', params={'lang': language})
    except API_ERRORS:
        st.error(text['api_error'])
        return

    with history_tab:
        show_history(comments, text, language)
        if retry_path := st.session_state.get('retry_watch'):
            watch_retry(retry_path, text)
    with settings_tab:
        show_settings(settings, text)
    with demo_tab:
        show_demo(case, text, language)


st.set_page_config(page_title='Campus AI Studio', layout='wide')
if 'lang' not in st.session_state:
    saved_language = st.query_params.get('lang', 'ko')
    st.session_state.lang = saved_language if saved_language in LANGUAGES else 'ko'
language = st.segmented_control(
    '언어 / Язык', list(LANGUAGES), required=True, key='lang',
    format_func=LANGUAGES.__getitem__, label_visibility='collapsed', on_change=save_language,
)
text = TEXT[language]
st.title('Campus AI Studio')

modules = {
    'comments': (text['title'], text['comments_description']),
    'rag': (text['rag'], text['rag_description']),
    'analytics': (text['analytics'], text['analytics_description']),
    'classify': (text['classify'], text['classify_description']),
    'detect': (text['detect'], text['detect_description']),
}
module = st.query_params.get('module', 'home')
if module not in modules:
    st.subheader(text['subtitle'])
    cards = list(modules.items())
    for start in range(0, len(cards), 3):
        row = cards[start:start + 3]
        for column, (module_id, (title, description)) in zip(st.columns(len(row)), row):
            with column.container(border=True):
                st.button(title, key=f'open_{module_id}', width='stretch', on_click=navigate, args=(module_id,))
                st.write(description)
else:
    st.button(text['home'], key='go_home', icon=':material/arrow_back:', on_click=navigate, args=('home',))
    st.header(modules[module][0])
    if module == 'comments':
        show_comments(text, language)
    elif module == 'rag':
        show_rag(language, call_api)
    elif module == 'analytics':
        show_analytics(language, call_api)
    else:
        show_vision(module, language, call_api)
