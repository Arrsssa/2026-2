import base64
from hashlib import sha256

import requests
import streamlit as st


# COCO class order from the official YOLOv8n detection checkpoint.
COCO_LABELS = {
    'ko': (
        '사람', '자전거', '자동차', '오토바이', '비행기', '버스', '기차', '트럭', '보트', '신호등',
        '소화전', '정지 표지판', '주차 요금기', '벤치', '새', '고양이', '강아지', '말', '양', '소',
        '코끼리', '곰', '얼룩말', '기린', '배낭', '우산', '핸드백', '넥타이', '여행 가방', '프리스비',
        '스키', '스노보드', '공', '연', '야구 방망이', '야구 글러브', '스케이트보드', '서핑보드', '테니스 라켓', '병',
        '와인잔', '컵', '포크', '칼', '숟가락', '그릇', '바나나', '사과', '샌드위치', '오렌지',
        '브로콜리', '당근', '핫도그', '피자', '도넛', '케이크', '의자', '소파', '화분', '침대',
        '식탁', '변기', 'TV', '노트북', '마우스', '리모컨', '키보드', '휴대전화', '전자레인지', '오븐',
        '토스터', '싱크대', '냉장고', '책', '시계', '꽃병', '가위', '곰 인형', '헤어드라이어', '칫솔',
    ),
    'ru': (
        'Человек', 'Велосипед', 'Автомобиль', 'Мотоцикл', 'Самолёт', 'Автобус', 'Поезд', 'Грузовик', 'Лодка', 'Светофор',
        'Гидрант', 'Знак «Стоп»', 'Паркомат', 'Скамейка', 'Птица', 'Кошка', 'Собака', 'Лошадь', 'Овца', 'Корова',
        'Слон', 'Медведь', 'Зебра', 'Жираф', 'Рюкзак', 'Зонт', 'Сумка', 'Галстук', 'Чемодан', 'Фрисби',
        'Лыжи', 'Сноуборд', 'Мяч', 'Воздушный змей', 'Бейсбольная бита', 'Бейсбольная перчатка', 'Скейтборд',
        'Доска для сёрфинга', 'Теннисная ракетка', 'Бутылка', 'Бокал', 'Чашка', 'Вилка', 'Нож', 'Ложка', 'Миска',
        'Банан', 'Яблоко', 'Сэндвич', 'Апельсин', 'Брокколи', 'Морковь', 'Хот-дог', 'Пицца', 'Пончик', 'Торт',
        'Стул', 'Диван', 'Растение в горшке', 'Кровать', 'Обеденный стол', 'Унитаз', 'Телевизор', 'Ноутбук', 'Мышь',
        'Пульт', 'Клавиатура', 'Телефон', 'Микроволновка', 'Духовка', 'Тостер', 'Раковина', 'Холодильник', 'Книга',
        'Часы', 'Ваза', 'Ножницы', 'Плюшевый мишка', 'Фен', 'Зубная щётка',
    ),
}

LABELS = {
    'ko': {
        'file': '분석할 사진 (JPG, JPEG, JFIF, PNG)', 'choose': '사진 선택', 'limits': '최대 8MB · 2,000만 픽셀',
        'classify': '분류하기', 'detect': '탐지하기', 'working': 'CPU에서 사진을 분석하는 중입니다.',
        'result': '결과: {label}', 'cat': '고양이', 'dog': '강아지', 'uncertain': '판별 어려움',
        'classification_score': '참고용 모델 점수 · {score:.1%}',
        'score_note': 'ImageNet 클래스의 합산 점수입니다. 실제 사진에서의 정답 확률을 보장하지 않습니다.',
        'uncertain_note': '사진에서 고양이 또는 강아지의 특징을 충분히 확인하지 못했습니다.',
        'boxes': '탐지된 객체 {count}개', 'object': '객체', 'score': '모델 점수',
        'no_boxes': '탐지된 객체가 없습니다.', 'photo': '입력 사진', 'annotated': '객체 탐지 결과',
        'errors': {
            'image_too_large': '사진 크기를 8MB와 2,000만 픽셀 이내로 줄여 주세요.',
            'unsupported_image': 'JPG, JPEG, JFIF 또는 PNG 사진을 선택해 주세요.',
            'invalid_image': '사진을 열 수 없습니다. 손상되지 않은 JPG, JPEG, JFIF 또는 PNG를 선택해 주세요.',
            'model_unavailable': '모델을 불러올 수 없습니다. 서버의 모델 파일과 설치 상태를 확인해 주세요.',
            'inference_failed': '사진을 분석하지 못했습니다. 다시 시도해 주세요.',
            'connection': '사진 분석 서버에 연결할 수 없습니다.',
        },
    },
    'ru': {
        'file': 'Фото в JPG, JPEG, JFIF или PNG', 'choose': 'Выбрать фото', 'limits': 'До 8 МБ и 20 мегапикселей',
        'classify': 'Классифицировать', 'detect': 'Найти объекты', 'working': 'Фото анализируется на CPU.',
        'result': 'Результат: {label}', 'cat': 'кошка', 'dog': 'собака', 'uncertain': 'Трудно определить',
        'classification_score': 'Оценка модели для справки · {score:.1%}',
        'score_note': 'Это сумма оценок классов ImageNet. Она не гарантирует правильный ответ на загруженном фото.',
        'uncertain_note': 'Модель не нашла достаточно признаков кошки или собаки.',
        'boxes': 'Найдено объектов: {count}', 'object': 'Объект', 'score': 'Оценка модели',
        'no_boxes': 'Объекты не обнаружены.', 'photo': 'Исходное фото', 'annotated': 'Результат обнаружения',
        'errors': {
            'image_too_large': 'Уменьшите фото до 8 МБ и 20 мегапикселей.',
            'unsupported_image': 'Выберите фото в JPG, JPEG, JFIF или PNG.',
            'invalid_image': 'Не удалось открыть фото. Выберите исправный JPG, JPEG, JFIF или PNG.',
            'model_unavailable': 'Модель недоступна. Проверьте файлы весов и установку на сервере.',
            'inference_failed': 'Не удалось проанализировать фото. Попробуйте ещё раз.',
            'connection': 'Не удалось подключиться к серверу анализа фото.',
        },
    },
}


def render_result(mode, result, photo, language, text):
    picture, details = st.columns([3, 2])
    with picture:
        annotated = result.get('image_jpeg_base64')
        if annotated:
            st.image(base64.b64decode(annotated), caption=text['annotated'], width='stretch')
        else:
            st.image(photo, caption=text['photo'], width='stretch')

    with details:
        if mode == 'classify':
            st.subheader(text['result'].format(label=text[result['label']]))
            if result['score'] is None:
                st.info(text['uncertain_note'])
            else:
                st.write(text['classification_score'].format(score=result['score']))
                st.caption(text['score_note'])
        else:
            boxes = result['boxes']
            if not boxes:
                st.info(text['no_boxes'])
                return
            st.subheader(text['boxes'].format(count=len(boxes)))
            names = COCO_LABELS[language]
            st.table([
                {text['object']: names[box['class_id']], text['score']: f'{box["score"]:.1%}'}
                for box in boxes
            ])


def show_vision(mode, language, call_api):
    text = LABELS[language]
    key = f'vision_{mode}'
    # Localize the visible text of Streamlit's native upload control.
    st.html(f'''<style>
        .st-key-{key} [data-testid="stFileUploaderDropzoneInstructions"] {{display:none}}
        .st-key-{key} [data-testid="stFileUploaderDropzone"] button [data-testid="stMarkdownContainer"] p {{font-size:0}}
        .st-key-{key} [data-testid="stFileUploaderDropzone"] button [data-testid="stMarkdownContainer"] p::after {{
            content:"{text['choose']}"; font-size:1rem;
        }}
    </style>''')
    file = st.file_uploader(text['file'], type=['jpg', 'jpeg', 'jfif', 'png'], max_upload_size=8, key=key)
    st.caption(text['limits'])
    if file is None:
        return

    photo = file.getvalue()
    signature = (file.name, sha256(photo).hexdigest())
    result_key = f'{key}_result'
    if st.button(text[mode], key=f'run_{key}'):
        st.session_state.pop(result_key, None)
        with st.spinner(text['working']):
            try:
                result = call_api('POST', f'/api/vision/{mode}', timeout=50, files={'file': (file.name, photo)})
            except requests.HTTPError as exc:
                try:
                    detail = exc.response.json().get('detail')
                except (AttributeError, ValueError):
                    detail = None
                errors = text['errors']
                st.error(errors.get(detail, errors['inference_failed']) if isinstance(detail, str) else errors['inference_failed'])
                return
            except (requests.RequestException, ValueError):
                st.error(text['errors']['connection'])
                return
        st.session_state[result_key] = (signature, result)

    saved = st.session_state.get(result_key)
    if saved and saved[0] == signature:
        render_result(mode, saved[1], photo, language, text)
