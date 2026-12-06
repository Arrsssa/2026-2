# Term-Project · 인공지능모델운영

Campus AI Studio объединяет агент комментариев, EDA/Titanic, ResNet‑18, YOLOv8 Nano и RAG в учебном приложении на FastAPI и Streamlit.

| Где | Что лежит |
| --- | --- |
| `backend/`, `frontend/` | FastAPI и Streamlit для пяти модулей |
| `tests/`, `demo/` | Локальные тесты и сквозной сценарий с синтетическим комментарием |

## Локальный запуск Campus AI Studio

Из корня проекта в PowerShell создайте окружение Python 3.11 и установите зависимости.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

FastAPI читает `GEMINI_API_KEY` из окружения или локального `.env`. Для нового окружения используйте `.env.example` как шаблон. `GEMINI_MODEL` по умолчанию — `gemini-3.1-flash-lite`. Агент использует LangChain 1.5.2, `langchain-openai` 1.8.7 и `ChatOpenAI` с OpenAI-совместимым Gemini API. Связка выбрана с учётом разночтения в ТЗ.

Запустите в двух терминалах.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

Дашборд доступен на [127.0.0.1:8501](http://127.0.0.1:8501), схема API — на [127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). Если меняете адрес FastAPI, задайте `COMMENT_API_URL` в окружении процесса Streamlit.

Главная Campus AI Studio открывается на корейском и ведёт к автоответам, RAG, анализу данных, классификации кошек и собак и обнаружению объектов. Переключатель `한국어 / Русский` действует на все разделы. Русский режим сохраняется при переходах и перезагрузке страницы через `?lang=ru`. Исходный текст комментариев и сгенерированные черновики отображаются на языке записи. [한국어 시연 가이드](demo/defense_ko.md)

### API автоответов

| Метод и маршрут | Поведение |
| --- | --- |
| `POST /webhook/comment` | Принимает `comment_id`, `post_id`, `author`, `content`, опционально `created_at`, `platform`. Новый ID получает `202`. Повтор получает `200` с `duplicate: true` и текущим статусом первого запроса. Некорректные данные получают `422`. |
| `GET /api/comments` | Возвращает историю комментариев, черновики и статусы. |
| `GET /api/comments/{comment_id}` | Возвращает детали, включая причину сбоя или подтверждённые вызовы инструмента для готового черновика. Для неизвестного ID возвращает `404`. |
| `POST /api/comments/{comment_id}/retry` | Принимает номер сбойной попытки, например `{"failed_attempt": 1}`. Для текущего `failed` ставит ту же запись в очередь и возвращает `202`. Уже использованная попытка или другой статус дают `409`, неизвестный ID даёт `404`. |
| `GET /api/settings` / `PATCH /api/settings` | Читает и частично обновляет настройки `auto_reply` и `tone`. Тон возвращается как `friendly`, `professional` или `concise`. PATCH также принимает прежние русские значения. |
| `GET /api/demo` | Возвращает синтетический комментарий и пример FAQ на корейском. `?lang=ru` возвращает русские примеры. |

`lookup_faq(query)` ищет по ключевым словам в синтетическом FAQ и возвращает найденные факты или сообщение об отсутствии данных. Во вкладке «Демо» показан вымышленный товар Study Light, четыре примера и поле для свободного вопроса. Выбор примера заполняет поле, отправка выполняется отдельной кнопкой. В истории SQLite сохраняются комментарий, вызов FAQ и черновик. Автоматической публикации нет. Выключение автоответов сохраняет новые комментарии со статусом `skipped`. Принятые до переключения задачи завершаются с настройками, действовавшими при приёме.

В деталях сбойного комментария доступны причина и кнопка `다시 시도` / `Повторить`. Ручной повтор использует текущий тон и обновляет статус в той же записи. `새로고침` / `Обновить историю` только перечитывает состояние. Переключатель автоответов управляет автоматической обработкой новых комментариев. Ручной повтор ранее сбойного комментария доступен и при выключенной автоматике.

## Проверка

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Тесты используют эмулятор HTTP-ответов Gemini и выполняют локальный FAQ. Для отдельной проверки с реальным Gemini убедитесь, что у проекта ключа в Google AI Studio указан тариф Free, и запустите сквозной сценарий при работающем FastAPI.

```powershell
$env:PYTHONIOENCODING = 'utf-8'
.\.venv\Scripts\python.exe demo/smoke_auto_reply.py
```

Сценарий отправляет корейский синтетический комментарий напрямую, дожидается черновика, сверяет данные FAQ и повторяет тот же ID. В Streamlit перейдите в `댓글 자동 답변`, откройте `댓글 내역`, нажмите `새로고침` и раскройте `도구 호출 내역` для выбранного комментария.

## RAG по документам

В общей панели откройте `문서 질의응답` / `Вопросы по документу`. Загрузите текстовый PDF или TXT, нажмите `문서 검색 준비`, введите вопрос и нажмите `질문하기`. Ответ опирается на два ближайших фрагмента выбранного документа. Цитата сверяется с найденным текстом. Для PDF указывается номер страницы файла, начиная с 1. Если в найденных фрагментах нет подтверждения, панель сообщает, что ответа в документе нет.

| Метод и маршрут | Поведение |
| --- | --- |
| `POST /api/rag/documents` | Принимает multipart-поле `file`. Возвращает ID индекса, имя файла, число фрагментов и число страниц для PDF. |
| `POST /api/rag/documents/{document_id}/questions` | Принимает `question` и опциональный `language` (`ko` по умолчанию, также `ru`). Возвращает ответ и проверенные цитаты. |

FastAPI извлекает текст, передаёт фрагменты в `gemini-embedding-001` и хранит векторы в LangChain `InMemoryVectorStore`. Для ответа `gemini-3.5-flash-lite` получает результаты поиска. Индексы хранятся в памяти процесса, сохраняется до восьми недавно использованных документов. Входные ограничения: 4 МБ, 30 страниц PDF, 24 000 символов текста. Для TXT поддерживаются UTF-8 и UTF-16 с BOM. Для PDF нужен текстовый слой.

Для демонстрации используйте [корейские вымышленные правила студии](demo/studio_rules_ko.pdf). Вопрос `제출한 실습 기록지는 어느 보관함에 며칠 동안 보관하나요?` проверяет факт на с. 2. Вопрос `야간 주차권 한 장의 가격은 얼마인가요?` проверяет ответ при отсутствии сведений.

## Анализ данных и Titanic

В `데이터 분석 · 타이타닉` показаны готовые графики Bitly и MovieLens и метрики шести классификаторов. FastAPI отдаёт результаты по `GET /api/analytics/results` из `data/analytics/results.json`. При открытии страницы обучение не запускается. [Прогнозы и совпадения по каждому PassengerId](data/analytics/titanic_predictions.csv)

### Пересчёт из чистой копии (Windows / Python 3.11)

Из корня Campus AI Studio:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-analytics.txt
.\.venv\Scripts\python.exe scripts/build_analytics.py --download-sources
```

Интернет нужен для зависимостей и загрузки семи исходных файлов из [фиксированной ревизии pydata-book](https://github.com/wesm/pydata-book/tree/a892791ce5a3831134cfa2989033ecbb9289f1ea/datasets). Этот режим вычисляет таблицы Bitly и MovieLens непосредственно из исходных данных и запускает оценку Titanic. Скачанные данные находятся в игнорируемой папке `data/local/`; повторный запуск с флагом скачивает исходники заново. Соседние ноутбуки, Docker и Gemini не нужны. Результаты записи описаны ниже.

### Альтернатива: уже выполненные ноутбуки


Проверенные исходники EDA — [Bitly `bitly_usagov/example.txt`](https://github.com/wesm/pydata-book/blob/3rd-edition/datasets/bitly_usagov/example.txt) и [MovieLens `users.dat`, `ratings.dat`, `movies.dat`](https://github.com/wesm/pydata-book/tree/3rd-edition/datasets/movielens) из `pydata-book` (ветка `3rd-edition`). Ранее проверенные расчётные таблицы находятся в собственных `2555038_ARSALAN_Quiz_01_Bitly.ipynb` и `2555038_ARSALAN_Quiz_02_MovieLens.ipynb` в соседней `EDA_Quiz_Answers`. Скрипт извлекает сохранённые таблицы из этих двух ноутбуков. Для Titanic нужны `train.csv`, `test.csv` и `genderclassmodel.csv` из [того же репозитория](https://github.com/wesm/pydata-book/tree/3rd-edition/datasets/titanic). Положите их в `data/local/titanic` или укажите другую папку через `--titanic-dir`. Сырые данные и ноутбуки остаются в своих исходных местах.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-analytics.txt
$quizRoot = Join-Path ((Get-ChildItem -LiteralPath '..' -Directory | Where-Object Name -like 'Data Preprocessing*').FullName) 'EDA_Quiz_Answers'
.\.venv\Scripts\python.exe scripts/build_analytics.py --eda-quizzes $quizRoot --titanic-dir data/local/titanic
```

Скрипт записывает `data/analytics/results.json` и `data/analytics/titanic_predictions.csv`. Приложение при открытии читает готовый JSON через FastAPI. Для Titanic используется стратифицированная кросс-валидация на пяти фолдах. Заполнение пропусков, масштабирование и кодирование категорий входят в обучаемый pipeline. PR-AUC рассчитана как average precision (AP), как в скрипте преподавателя. Победитель по средней PR-AUC переобучается на всём `train.csv`. Результат 377/418 (90,19%) на `test.csv` показывает совпадение с `genderclassmodel.csv` после соединения по `PassengerId`. Это сравнение прогнозов без истинной разметки `test.csv`.

## Компьютерное зрение на CPU

В текущем окружении Windows и Python 3.11 установите дополнительные зависимости и заранее загрузите официальные веса. Команда с `--samples` также готовит публичные фото для демонстрации.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-vision.txt
.\.venv\Scripts\python.exe -m scripts.fetch_vision_assets --samples
```

`고양이·강아지 분류` использует ResNet-18 с `IMAGENET1K_V1` и предобработкой из этих весов. Приложение выдаёт ответ, если исходный класс с максимальной оценкой относится к группе домашних кошек или собак, суммарный балл группы не ниже 0,60, а отрыв от второй группы не меньше 0,25. Иначе выводится `판별 어려움`. Балл отображается как справочная оценка модели. Пороги и группировка выбраны для этого приложения.

`객체 탐지` использует `yolov8n.pt` и показывает рамки и список найденных классов COCO. Размер входа для YOLO — 640, порог оценки детекции — 0,25. Оба модуля принимают `.jpg`, `.jpeg`, `.jfif` и `.png` в любом регистре до 8 МБ и 20 мегапикселей. FastAPI определяет JPEG, включая JFIF, или PNG по содержимому. Модели загружаются при первом подходящем запросе и затем используются повторно в процессе FastAPI. Во время анализа сеть и ключи этим модулям не требуются.

Маршруты `POST /api/vision/classify` и `POST /api/vision/detect` принимают multipart-поле `file`. Для короткого показа загрузите `cat.png` в классификатор и `multiple.png` в детектор из `data/local/vision/samples` после подготовки файлов командой выше.

## Docker · локальная сборка и запуск

Из корня Term-Project с запущенным Linux Engine соберите образ `campus-ai-studio:local`. При сборке скачиваются CPU-зависимости и официальные веса. Готовые результаты EDA/Titanic входят в образ. Compose запускает FastAPI и Streamlit из одного образа. Том `comments_db` хранит SQLite за пределами контейнера. Локальный запуск FastAPI использует `data/local/comments.sqlite3`, путь можно задать через `COMMENT_DB_PATH`.

```powershell
$env:COMPOSE_DISABLE_ENV_FILE = '1'
docker compose --project-name campus-ai-studio-local build api
```

Для автоответов и RAG установите `GEMINI_API_KEY` в окружении текущего PowerShell перед запуском. Если переменная ещё не задана, в PowerShell 7 можно вводить её значение скрыто:

```powershell
$env:GEMINI_API_KEY = Read-Host -MaskInput 'Ключ Gemini'
```

```powershell
docker compose --project-name campus-ai-studio-local up -d --no-build --pull never --wait
```

Откройте [Streamlit на 127.0.0.1:8511](http://127.0.0.1:8511/) или [документацию FastAPI на 127.0.0.1:8010](http://127.0.0.1:8010/docs). Проброс портов ограничен localhost. Файлы `.env` исключены из контекста сборки. При запуске только FastAPI получает переменную ключа. Для компьютерного зрения и EDA ключ не требуется. При рестарте незавершённые записи переходят в `failed` с причиной прерывания. Их можно повторить вручную через историю.

Для параллельного запуска задайте отдельные тег, проект и порты. Проект Compose создаёт собственный именованный том.

```powershell
$env:COMPOSE_DISABLE_ENV_FILE = '1'
$env:CAMPUS_STUDIO_IMAGE = 'campus-ai-studio:railway-check'
$env:CAMPUS_API_PORT = '8016'
$env:CAMPUS_WEB_PORT = '8517'
docker compose -p campus-ai-studio-railway-check build api
# Задайте GEMINI_API_KEY в окружении перед запуском FastAPI.
docker compose -p campus-ai-studio-railway-check up -d --no-build --pull never --wait
```

## Railway · два сервиса

Для обеих служб укажите `Arrsssa/2026-2`, ветку `main` и **Root Directory** `/인공지능모델운영/campus-ai-studio`. Railway соберёт их из `Dockerfile` в корне этой папки. Службы должны находиться в одном проекте, в одном новом окружении Railway и в одном регионе. У каждой службы одна реплика. [Настройка монорепозитория](https://docs.railway.com/deployments/monorepo) · [Dockerfile](https://docs.railway.com/builds/dockerfiles) · [Внутренняя сеть](https://docs.railway.com/networking/private-networking/how-it-works)

| Настройка | `web` · Streamlit | `api` · FastAPI |
| --- | --- | --- |
| Доступ | Публичный HTTP-домен, Target Port `8501` | Внутренний DNS `api.railway.internal`, порт `8000` |
| Переменные | `PORT=8501`, `COMMENT_API_URL=http://api.railway.internal:8000` | `PORT=8000`, `COMMENT_DB_PATH=/app/state/comments.sqlite3`, `RAILWAY_RUN_UID=0`, секрет `GEMINI_API_KEY` |
| Постоянный том | — | `/app/state` |
| Healthcheck Path | `/_stcore/health` | `/api/settings` |

**Start Command для `web`**

```sh
python -m streamlit run frontend/app.py --server.address 0.0.0.0 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

**Start Command для `api`**

```sh
python -m uvicorn backend.main:create_app --factory --host 0.0.0.0 --port 8000 --no-access-log
```

Включите Public Networking только у `web`. Используйте `RAILWAY_RUN_UID=0` только у `api`, чтобы процесс мог писать в том, который Railway монтирует с владельцем root. Ключ Gemini задаётся в Variables службы `api` при запуске. Dockerfile не принимает его через `ARG` или `ENV`. Для публичной демонстрации используйте синтетические комментарии и документы. [Домены и порты](https://docs.railway.com/networking/domains/working-with-domains) · [Права на том Railway](https://docs.railway.com/volumes#permissions)
