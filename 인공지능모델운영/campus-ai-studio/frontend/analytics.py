import altair as alt
import requests
import streamlit as st


GENRES = {
    'Musical': ('뮤지컬', 'Мюзикл'), 'Romance': ('로맨스', 'Мелодрама'),
    'Thriller': ('스릴러', 'Триллер'), 'Animation': ('애니메이션', 'Анимация'),
    "Children's": ('어린이', 'Детский'), 'Mystery': ('미스터리', 'Детектив'),
    'Fantasy': ('판타지', 'Фэнтези'), 'Documentary': ('다큐멘터리', 'Документальный'),
    'Film-Noir': ('필름 누아르', 'Нуар'), 'Crime': ('범죄', 'Криминал'),
    'Sci-Fi': ('SF', 'Фантастика'), 'Adventure': ('모험', 'Приключения'),
    'Horror': ('공포', 'Ужасы'), 'Drama': ('드라마', 'Драма'), 'War': ('전쟁', 'Военный'),
    'Comedy': ('코미디', 'Комедия'), 'Action': ('액션', 'Боевик'), 'Western': ('서부극', 'Вестерн'),
}

LABELS = {
    'ko': {
        'eda': '탐색적 데이터 분석',
        'bitly': 'Bitly · 시간대별 운영체제 비율',
        'bitly_note': '요청이 가장 많은 10개 시간대의 운영체제 비율입니다. 빈 시간대는 미상으로 표시했습니다.',
        'zone': '시간대', 'share': '요청 비율', 'os': '운영체제', 'other_os': '기타', 'count': '요청 수', 'unknown': '미상',
        'movielens': 'MovieLens · 장르별 평점 차이',
        'movielens_note': '평점이 250개 이상인 영화 중 평점 차이의 절댓값이 가장 큰 영화를 장르별로 표시합니다.',
        'genre': '장르', 'film': '영화', 'difference': '남성 평균 − 여성 평균',
        'positive': '남성 평균이 높음', 'negative': '여성 평균이 높음',
        'titanic': '타이타닉 · 생존 예측 모델 비교',
        'cv': 'train.csv {rows}명 · 층화 {folds}겹 교차 검증 평균',
        'cv_note': '결측값 대체, 표준화 및 범주 인코딩은 각 폴드의 학습 데이터로만 학습했습니다. PR-AUC는 평균 정밀도(AP)로 계산했습니다.',
        'cv_diagram': '데이터를 어떻게 나눴나요? · 교차 검증 그림',
        'cv_split': '생존 여부가 표시된 train.csv의 {rows}명을 {folds}개 그룹으로 나눴습니다. 각 그룹의 생존자 비율은 비슷하게 유지했습니다.',
        'cv_group': '그룹', 'cv_run': '실행 순서', 'cv_role': '데이터 용도',
        'cv_fit': '학습', 'cv_check': '검증',
        'cv_why': '매번 한 그룹을 검증용으로 남기고 나머지로 학습합니다. 검증 데이터의 정보가 학습에 들어가지 않도록, 전처리 기준도 그때의 학습 데이터로만 정합니다.',
        'cv_final': '각 그룹은 한 번씩 검증에 쓰입니다. test.csv는 교차 검증에 넣지 않고 최종 예측에만 사용했습니다.',
        'model': '모델', 'winner': '선택 모델 · {model}',
        'winner_note': '교차 검증 PR-AUC가 가장 높은 모델을 전체 train.csv로 학습해 test.csv를 예측했습니다.',
        'agreement': '기준 예측과의 일치율',
        'agreement_note': 'PassengerId 기준으로 {total}건을 비교해 {matched}건이 일치했습니다. test.csv에는 실제 정답이 없어 이 값으로 모델 정확도를 판단할 수 없습니다.',
        'error': '계산된 분석 결과를 불러오지 못했습니다.',
    },
    'ru': {
        'eda': 'Разведочный анализ данных',
        'bitly': 'Bitly · ОС по часовым поясам',
        'bitly_note': 'Доли ОС в десяти самых частых часовых поясах. Пустой часовой пояс отмечен как «Не указан».',
        'zone': 'Часовой пояс', 'share': 'Доля запросов', 'os': 'ОС', 'other_os': 'Другие', 'count': 'Запросы', 'unknown': 'Не указан',
        'movielens': 'MovieLens · разница оценок по жанрам',
        'movielens_note': 'Для каждого жанра показан фильм с наибольшей абсолютной разницей среди фильмов с ≥250 оценками.',
        'genre': 'Жанр', 'film': 'Фильм', 'difference': 'Среднее мужчин − среднее женщин',
        'positive': 'Выше у мужчин', 'negative': 'Выше у женщин',
        'titanic': 'Titanic · сравнение моделей выживания',
        'cv': 'train.csv, {rows} пассажиров · среднее по {folds} стратифицированным фолдам',
        'cv_note': 'Заполнение пропусков, масштабирование и кодирование обучались внутри каждого фолда. PR-AUC рассчитана методом average precision (AP).',
        'cv_diagram': 'Как делили данные · схема кросс-валидации',
        'cv_split': 'Размеченные данные {rows} пассажиров из train.csv разделили на {folds} групп. Доля выживших в группах примерно одинаковая.',
        'cv_group': 'Группа', 'cv_run': 'Прогон', 'cv_role': 'Назначение',
        'cv_fit': 'Обучение', 'cv_check': 'Проверка',
        'cv_why': 'В каждом прогоне одну группу оставляем для проверки, на остальных обучаем модель. Параметры предобработки считаем только по обучающим группам, чтобы данные проверки не повлияли на обучение.',
        'cv_final': 'Каждая группа служит для проверки один раз. test.csv не участвует в кросс-валидации: на нём делаем только итоговый прогноз.',
        'model': 'Модель', 'winner': 'Выбранная модель · {model}',
        'winner_note': 'Модель с наибольшей средней PR-AUC переобучена на всём train.csv для прогноза на test.csv.',
        'agreement': 'Совпадение с базовым прогнозом',
        'agreement_note': 'По PassengerId совпали {matched} из {total} прогнозов. Для test.csv нет истинной разметки, поэтому показатель не измеряет точность модели.',
        'error': 'Не удалось загрузить готовые результаты анализа.',
    },
}


def bitly_chart(records, text):
    rows = [
        {**row, 'zone': text['unknown'] if row['tz'] == 'Unknown' else row['tz'],
         'platform': 'Windows' if row['os'] == 'Windows' else text['other_os']}
        for row in records
    ]
    return alt.Chart(alt.Data(values=rows)).mark_bar().encode(
        x=alt.X('ratio:Q', title=text['share'], stack='zero', axis=alt.Axis(format='.0%'), scale=alt.Scale(domain=[0, 1])),
        y=alt.Y('zone:N', title=text['zone'], sort=list(dict.fromkeys(row['zone'] for row in rows))),
        color=alt.Color('platform:N', title=text['os'], scale=alt.Scale(
            domain=['Windows', text['other_os']], range=['#147A70', '#B8CAF1'],
        )),
        tooltip=[alt.Tooltip('zone:N', title=text['zone']), alt.Tooltip('platform:N', title=text['os']),
                 alt.Tooltip('count:Q', title=text['count']), alt.Tooltip('ratio:Q', title=text['share'], format='.1%')],
    ).properties(height=370)


def movielens_chart(records, text, language):
    rows = [
        {**row, 'label': GENRES[row['genre']][0 if language == 'ko' else 1],
         'direction': text['positive'] if row['diff'] >= 0 else text['negative']}
        for row in records
    ]
    limit = max(abs(row['diff']) for row in rows) * 1.08
    return alt.Chart(alt.Data(values=rows)).mark_bar().encode(
        x=alt.X('diff:Q', title=text['difference'], scale=alt.Scale(domain=[-limit, limit])),
        y=alt.Y('label:N', title=text['genre'], sort=[row['label'] for row in rows]),
        color=alt.Color('direction:N', title=None, scale=alt.Scale(
            domain=[text['negative'], text['positive']], range=['#9363B1', '#147A70'],
        )),
        tooltip=[alt.Tooltip('label:N', title=text['genre']), alt.Tooltip('title:N', title=text['film']),
                 alt.Tooltip('diff:Q', title=text['difference'], format='+.3f')],
    ).properties(height=370)


def cv_chart(fold_count, text):
    folds = list(range(1, fold_count + 1))
    cells = [
        {'group': group, 'run': run, 'role': text['cv_check'] if group == run else text['cv_fit']}
        for run in folds for group in folds
    ]
    return alt.Chart(alt.Data(values=cells)).mark_rect(cornerRadius=4).encode(
        x=alt.X('group:O', title=text['cv_group'], sort=folds, scale=alt.Scale(padding=0.08)),
        y=alt.Y('run:O', title=text['cv_run'], sort=folds, scale=alt.Scale(padding=0.08)),
        color=alt.Color('role:N', title=None, scale=alt.Scale(
            domain=[text['cv_fit'], text['cv_check']], range=['#C3D6EE', '#D05B24'],
        ), legend=alt.Legend(orient='bottom')),
        tooltip=[alt.Tooltip('run:O', title=text['cv_run']),
                 alt.Tooltip('group:O', title=text['cv_group']),
                 alt.Tooltip('role:N', title=text['cv_role'])],
    ).properties(height=165)


def show_analytics(language, call_api):
    text = LABELS[language]
    try:
        data = call_api('GET', '/api/analytics/results')
    except (requests.RequestException, ValueError):
        st.error(text['error'])
        return

    st.subheader(text['eda'])
    left, right = st.columns(2)
    with left:
        st.markdown(f'**{text["bitly"]}**')
        st.altair_chart(bitly_chart(data['bitly'], text), width='stretch', theme=None)
        st.caption(text['bitly_note'])
    with right:
        st.markdown(f'**{text["movielens"]}**')
        st.altair_chart(movielens_chart(data['movielens'], text, language), width='stretch', theme=None)
        st.caption(text['movielens_note'])

    titanic = data['titanic']
    st.subheader(text['titanic'])
    st.caption(text['cv'].format(rows=titanic['train_rows'], folds=titanic['cv_folds']))
    with st.expander(text['cv_diagram']):
        st.write(text['cv_split'].format(rows=titanic['train_rows'], folds=titanic['cv_folds']))
        st.altair_chart(cv_chart(titanic['cv_folds'], text), width='stretch')
        st.write(text['cv_why'])
        st.caption(text['cv_final'])
    st.table([
        {text['model']: row['model'], 'Recall': f'{row["recall"]:.4f}', 'F1': f'{row["f1"]:.4f}',
         'AUROC': f'{row["auroc"]:.4f}', 'PR-AUC': f'{row["pr_auc"]:.4f}'}
        for row in titanic['models']
    ])
    st.caption(text['cv_note'])
    st.markdown(f'**{text["winner"].format(model=titanic["selected_model"])}**')
    st.caption(text['winner_note'])
    baseline = titanic['baseline']
    st.metric(text['agreement'], f'{baseline["agreement_rate"]:.2%}')
    st.caption(baseline['file'])
    st.write(text['agreement_note'].format(total=baseline['compared'], matched=baseline['agreements']))
