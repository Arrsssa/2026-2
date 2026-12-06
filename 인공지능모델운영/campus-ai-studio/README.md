# Campus AI Studio | 인공지능모델운영 기말 프로젝트

**[Campus AI Studio 웹 시연 열기](https://web-production-8c053c16.up.railway.app/)** · 브라우저에서 바로 실행할 수 있습니다.

AI 모델을 직접 학습시키는 데 그치지 않고, **웹 화면에서 모델을 실행하고 결과와 근거를 확인하는 과정**을 구현한 실습 프로젝트입니다. 사용자는 Streamlit 화면에서 댓글·문서·이미지를 입력하고, FastAPI는 요청에 맞는 모델이나 분석 결과를 반환합니다. 기본 UI는 한국어입니다.

## 무엇을 할 수 있나요?

| 기능 | 사용한 모델·기술 | 결과와 확인 방법 |
| --- | --- | --- |
| **댓글 자동 답변** | Gemini + LangChain 도구 호출 | 가상 제품 **Study Light**에 대한 댓글을 직접 입력하면 FAQ를 조회해 **답변 초안**을 작성합니다. 찾은 근거와 초안을 확인할 수 있으며, 실제 댓글을 자동으로 게시하지 않습니다. [에이전트](backend/agent.py) · [FAQ 도구](backend/tools.py) |
| **문서 질의응답(RAG)** | Gemini 임베딩 + 벡터 검색 + Gemini 답변 생성 | PDF 또는 TXT에서 질문과 관련된 내용을 찾아 답변합니다. PDF는 인용문과 페이지 번호를 표시하고, 근거가 없으면 답을 찾지 못했다고 표시합니다. 질문 TXT를 별도로 올려 여러 질문을 실행할 수도 있습니다. [검색·답변 처리](backend/rag.py) · [질문 파일 화면](frontend/rag_batch.py) |
| **데이터 분석 · Titanic** | pandas + 분류 모델 6종 | Bitly의 운영체제 비율과 MovieLens의 장르별 평점 차이를 시각화합니다. Titanic에서는 5겹 교차 검증으로 모델을 비교합니다. [분석 스크립트](scripts/build_analytics.py) · [계산 결과](data/analytics/) |
| **고양이·강아지 분류** | 사전 학습된 ResNet-18 | **사진 전체**를 보고 고양이 또는 강아지로 분류합니다. 점수가 기준에 미치지 못하면 `판별 어려움`으로 표시합니다. [분류·탐지 코드](backend/vision.py) |
| **객체 탐지** | 사전 학습된 YOLOv8n | **사진 속 여러 객체의 종류와 위치**를 찾아 사각형과 이름을 표시합니다. 예를 들어 한 사진에서 고양이 두 마리와 리모컨의 위치를 각각 보여 줍니다. [분류·탐지 코드](backend/vision.py) · [이미지 업로드 화면](frontend/vision.py) |

### Titanic: 평가 점수와 기준 예측 일치율의 차이

KNN, 로지스틱 회귀, 나이브 베이즈, 결정 트리, 랜덤 포레스트, XGBoost를 비교했습니다. Recall, F1, AUROC, PR-AUC는 **실제 생존 여부가 있는 `train.csv`의 검증 폴드에서 계산**했습니다. 평균 PR-AUC가 가장 높았던 모델은 랜덤 포레스트입니다. `test.csv`의 **377/418(90.19%)은 기준 예측 파일과의 일치율**이며, 실제 생존 여부를 기준으로 계산한 정확도가 아닙니다.

## 폴더 안내

| 경로 | 역할 |
| --- | --- |
| [`frontend/`](frontend/) | Streamlit 화면, 한국어·러시아어 표시, 댓글·파일 입력 및 결과 표시 |
| [`backend/`](backend/) | FastAPI, 모델 실행, FAQ 검색, 문서 검색 및 [SQLite 기록 저장](backend/storage.py) |
| [`scripts/`](scripts/) | EDA/Titanic 재현 스크립트와 컴퓨터 비전 가중치 준비 |
| [`data/analytics/`](data/analytics/) | 웹 화면에서 읽는 분석 결과 JSON과 Titanic 예측 CSV |
| [`demo/`](demo/) | [한국어 시연 순서](demo/defense_ko.md), [시연용 PDF](demo/studio_rules_ko.pdf), 댓글 처리 확인 스크립트 |
| [`tests/`](tests/) | 웹훅, 에이전트, RAG, SQLite 및 제품 시연에 대한 자동 테스트 |

<details>
<summary>개발자용 실행 가이드: 로컬 실행, API, 분석 재현, Docker, Railway</summary>

## 로컬 실행 (Windows / Python 3.11)

프로젝트 루트에서 PowerShell을 열고 가상 환경을 만든 뒤 의존성을 설치합니다.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

FastAPI는 환경 변수나 로컬 `.env`에서 `GEMINI_API_KEY`를 읽습니다. `.env.example`을 참고해 설정하고 실제 키는 Git에 올리지 마세요. 댓글 답변의 기본 모델은 `gemini-3.1-flash-lite`이며, LangChain 1.5.2, `langchain-openai` 1.8.7 및 `ChatOpenAI`를 Gemini의 OpenAI 호환 API와 함께 사용합니다.

아래 두 명령을 각각 별도의 터미널에서 실행합니다.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

[Streamlit 화면](http://127.0.0.1:8501) · [FastAPI 문서](http://127.0.0.1:8000/docs). FastAPI의 주소를 변경했다면 Streamlit 프로세스에 `COMMENT_API_URL`을 설정합니다.

## 댓글 자동 답변

`댓글 자동 답변 → 시연`에서 예시를 선택하거나 댓글을 직접 작성합니다. 예시 선택은 입력란만 채우므로 전송하기 전에 내용을 수정할 수 있습니다. 전송한 댓글은 웹훅으로 접수됩니다. 에이전트는 `lookup_faq(query)`로 관련 정보를 확인한 뒤 초안을 작성하며, FAQ에 없는 정보는 확인이 필요하다고 안내합니다. 댓글, 도구 호출 내역, 초안과 설정은 SQLite에 저장됩니다.

자동 답변을 끄면 새 댓글은 `skipped` 상태로 기록됩니다. 이미 접수된 작업은 접수 당시 설정으로 마무리됩니다. 실패한 댓글은 기록에서 원인을 확인하고 `다시 시도`를 눌러 같은 기록을 수동으로 처리할 수 있습니다. 수동 재시도는 현재 말투 설정을 사용하며, 자동 답변을 꺼도 사용할 수 있습니다. `새로고침`은 상태만 다시 불러옵니다.

| API | 동작 |
| --- | --- |
| `POST /webhook/comment` | `comment_id`, `post_id`, `author`, `content`를 받습니다. `created_at`과 `platform`은 선택입니다. 새 ID는 `202`, 중복 ID는 `200`과 `duplicate: true`, 잘못된 입력은 `422`를 반환합니다. |
| `GET /api/comments` | 댓글 내역, 초안 및 처리 상태를 반환합니다. |
| `GET /api/comments/{comment_id}` | 실패 원인 또는 확인된 도구 호출을 포함한 상세 정보를 반환합니다. 없는 ID는 `404`입니다. |
| `POST /api/comments/{comment_id}/retry` | `{"failed_attempt": 1}`처럼 실패한 시도 번호를 받습니다. 재처리를 접수하면 `202`, 이미 사용된 시도 또는 재시도할 수 없는 상태는 `409`, 없는 ID는 `404`를 반환합니다. |
| `GET /api/settings` / `PATCH /api/settings` | `auto_reply`와 `tone`을 조회하거나 일부 변경합니다. 말투 값은 `friendly`, `professional`, `concise`입니다. |
| `GET /api/demo` | 기본값은 한국어 시연 댓글과 FAQ 예시입니다. `?lang=ru`는 러시아어 예시를 반환합니다. |

## 테스트

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

자동 테스트는 Gemini의 HTTP 응답을 모의하고 로컬 FAQ를 실행합니다. 실제 Gemini와의 연동을 확인하려면 Google AI Studio에서 키에 연결된 프로젝트의 요금제를 확인한 뒤, FastAPI를 실행한 상태에서 다음 명령을 실행합니다.

```powershell
$env:PYTHONIOENCODING = 'utf-8'
.\.venv\Scripts\python.exe demo/smoke_auto_reply.py
```

검증 스크립트는 한국어 가상 댓글을 전송하고 초안과 FAQ 내용을 확인한 뒤, 동일한 ID를 다시 전송해 중복 처리를 점검합니다. Streamlit에서는 `댓글 자동 답변 → 댓글 내역 → 새로고침`으로 이동해 `도구 호출 내역`을 확인할 수 있습니다.

## 문서 질의응답 (RAG)

1. `문서 질의응답`에서 텍스트를 추출할 수 있는 PDF 또는 TXT를 올리고 `문서 검색 준비`를 누릅니다.
2. 질문을 입력한 뒤 `질문하기`를 누릅니다. 여러 질문을 실행하려면 `Golden Set` 패널에 별도의 질문 TXT를 올리고 언어를 선택합니다. 모델에는 질문만 전송되며 정답표는 보내지 않습니다. 결과는 TXT로 받을 수 있습니다.
3. 답변은 검색된 최대 두 개의 문서 조각을 근거로 합니다. 인용문이 실제 조각에 있는지 확인하고, PDF는 파일 기준으로 1부터 세는 페이지 번호를 표시합니다. 근거를 찾지 못하면 답을 찾을 수 없다고 안내합니다.

| API | 동작 |
| --- | --- |
| `POST /api/rag/documents` | multipart 필드 `file`을 받아 인덱스 ID, 파일명, 조각 수 및 PDF 페이지 수를 반환합니다. |
| `POST /api/rag/documents/{document_id}/questions` | `question`과 선택 항목 `language`(기본 `ko`, `ru` 지원)를 받아 답변과 확인된 인용문을 반환합니다. |

텍스트 임베딩에는 `gemini-embedding-001`, 답변 생성에는 `gemini-3.5-flash-lite`를 사용합니다. LangChain `InMemoryVectorStore`에는 최근 사용한 문서 인덱스를 최대 8개 보관합니다. 서버를 재시작하면 인덱스를 다시 준비해야 합니다. 최대 4MB, PDF 30쪽, 추출 텍스트 24,000자까지 지원합니다. TXT는 UTF-8 또는 BOM이 있는 UTF-16이어야 하며, PDF에는 텍스트 레이어가 필요합니다.

[시연용 가상 실습실 규정 PDF](demo/studio_rules_ko.pdf)로 다음 두 경우를 확인할 수 있습니다.

- `제출한 실습 기록지는 어느 보관함에 며칠 동안 보관하나요?` → 2쪽 근거를 인용해 답변
- `야간 주차권 한 장의 가격은 얼마인가요?` → 문서에서 근거를 찾지 못했다고 안내

## 데이터 분석 · 타이타닉

웹 화면은 미리 계산한 Bitly·MovieLens 그래프와 Titanic 분류 모델 6개의 평가 결과를 보여 줍니다. FastAPI는 `GET /api/analytics/results`에서 `data/analytics/results.json`을 제공합니다. 화면을 열 때 학습을 다시 시작하지 않습니다. [PassengerId별 예측 결과와 기준 예측 비교](data/analytics/titanic_predictions.csv)

### 새 복사본에서 재현하기 (Windows / Python 3.11)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-analytics.txt
.\.venv\Scripts\python.exe scripts/build_analytics.py --download-sources
```

의존성과 [pydata-book의 고정된 리비전](https://github.com/wesm/pydata-book/tree/a892791ce5a3831134cfa2989033ecbb9289f1ea/datasets)의 원본 파일 7개를 다운로드하려면 인터넷이 필요합니다. 이 명령은 Bitly와 MovieLens 표를 원본 데이터에서 계산하고 Titanic 모델을 평가합니다. 다운로드한 데이터는 Git에서 제외된 `data/local/`에 저장됩니다. `--download-sources`로 실행할 때마다 원본 데이터를 다시 받습니다. 별도의 노트북, Docker 또는 Gemini는 필요하지 않습니다.

### 기존에 실행한 노트북을 사용하는 방법

[Bitly 원본](https://github.com/wesm/pydata-book/blob/3rd-edition/datasets/bitly_usagov/example.txt)과 [MovieLens 원본](https://github.com/wesm/pydata-book/tree/3rd-edition/datasets/movielens)은 `pydata-book`의 `3rd-edition` 브랜치에서 가져왔습니다. 이 방법에서는 별도의 `EDA_Quiz_Answers` 폴더에 있는 `2555038_ARSALAN_Quiz_01_Bitly.ipynb`와 `2555038_ARSALAN_Quiz_02_MovieLens.ipynb`에 이미 저장된 출력 표를 사용합니다. [Titanic 파일](https://github.com/wesm/pydata-book/tree/3rd-edition/datasets/titanic) `train.csv`, `test.csv`, `genderclassmodel.csv`는 `data/local/titanic`에 두거나 `--titanic-dir`로 위치를 지정합니다.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-analytics.txt
$quizRoot = Join-Path ((Get-ChildItem -LiteralPath '..' -Directory | Where-Object Name -like 'Data Preprocessing*').FullName) 'EDA_Quiz_Answers'
.\.venv\Scripts\python.exe scripts/build_analytics.py --eda-quizzes $quizRoot --titanic-dir data/local/titanic
```

두 방법 모두 `data/analytics/results.json`과 `data/analytics/titanic_predictions.csv`를 생성합니다. Titanic 평가는 실제 생존 여부가 있는 `train.csv`를 대상으로 층화 5겹 교차 검증을 사용합니다. 결측값 대체, 스케일링, 범주 인코딩은 각 학습 폴드 안에서 수행합니다. PR-AUC는 수업 예제와 같이 Average Precision(AP)으로 계산하며, 평균 PR-AUC가 가장 높은 모델을 전체 `train.csv`로 다시 학습합니다.

`test.csv`에는 실제 생존 여부가 없습니다. 따라서 **377/418(90.19%)은 `PassengerId`로 대응시킨 기준 예측(`genderclassmodel.csv`)과의 일치율이며, 실제 정답에 대한 정확도가 아닙니다.**

## 컴퓨터 비전 (CPU)

Windows 및 Python 3.11 환경에서 추가 의존성을 설치하고 공식 가중치를 받습니다. `--samples`는 공개 시연 이미지도 준비합니다.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-vision.txt
.\.venv\Scripts\python.exe -m scripts.fetch_vision_assets --samples
```

- **고양이·강아지 분류:** ResNet-18의 `IMAGENET1K_V1` 가중치와 해당 전처리를 사용합니다. 가장 높은 원본 클래스가 고양이 또는 강아지 그룹에 속하고, 해당 그룹의 합산 점수가 0.60 이상이며 다른 그룹보다 0.25 이상 높을 때만 분류 결과를 표시합니다. 그렇지 않으면 `판별 어려움`이 표시됩니다. 화면의 점수는 모델의 참고 점수이며 정확도와는 다릅니다.
- **객체 탐지:** `yolov8n.pt`로 COCO 클래스의 이름과 경계 상자를 표시합니다. 입력 크기는 640, 검출 점수 기준은 0.25입니다.

두 기능 모두 확장자 대소문자와 관계없이 JPG, JPEG, JFIF, PNG(최대 8MB 및 2,000만 픽셀)를 지원합니다. FastAPI는 파일 내용으로 형식을 확인합니다. 첫 요청에서 모형을 불러온 뒤 같은 FastAPI 프로세스에서 재사용합니다. 이미지 분석 자체에는 인터넷이나 Gemini 키가 필요하지 않습니다.

`POST /api/vision/classify`와 `POST /api/vision/detect`는 multipart 필드 `file`을 받습니다. 시연에는 `data/local/vision/samples`의 `cat.png`(분류)와 `multiple.png`(탐지)를 사용할 수 있습니다.

## Docker로 로컬 실행

Docker의 Linux Engine을 실행한 상태에서 프로젝트 루트에서 이미지를 빌드합니다. 빌드할 때 CPU용 의존성과 공식 모델 가중치를 받고, 계산된 EDA/Titanic 결과를 이미지에 포함합니다. Compose는 같은 이미지에서 FastAPI와 Streamlit을 각각 실행합니다. SQLite는 컨테이너 외부의 `comments_db` 볼륨에 저장됩니다. Docker 없이 실행할 경우 기본 위치는 `data/local/comments.sqlite3`이며 `COMMENT_DB_PATH`로 변경할 수 있습니다.

```powershell
$env:COMPOSE_DISABLE_ENV_FILE = '1'
docker compose --project-name campus-ai-studio-local build api
```

댓글 답변과 RAG를 사용하려면 실행 전 현재 PowerShell 세션에 `GEMINI_API_KEY`를 설정합니다. PowerShell 7에서는 입력 내용을 화면에 표시하지 않고 입력할 수 있습니다.

```powershell
$env:GEMINI_API_KEY = Read-Host -MaskInput 'Gemini API 키'
```

```powershell
docker compose --project-name campus-ai-studio-local up -d --no-build --pull never --wait
```

[Streamlit 8511](http://127.0.0.1:8511/) · [FastAPI 문서 8010](http://127.0.0.1:8010/docs). 포트는 로컬에서만 접근할 수 있습니다. `.env`는 빌드 대상에서 제외되며 키는 실행 시 FastAPI에만 전달됩니다. EDA와 컴퓨터 비전에는 키가 필요하지 않습니다. 재시작으로 중단된 댓글은 `failed`로 표시되며 기록에서 수동 재시도할 수 있습니다.

병렬로 실행하려면 이미지 태그, Compose 프로젝트 이름 및 포트를 따로 지정합니다. Compose 프로젝트마다 별도의 볼륨을 사용합니다.

```powershell
$env:COMPOSE_DISABLE_ENV_FILE = '1'
$env:CAMPUS_STUDIO_IMAGE = 'campus-ai-studio:railway-check'
$env:CAMPUS_API_PORT = '8016'
$env:CAMPUS_WEB_PORT = '8517'
docker compose -p campus-ai-studio-railway-check build api
# FastAPI를 실행하기 전에 환경 변수 GEMINI_API_KEY를 설정하세요.
docker compose -p campus-ai-studio-railway-check up -d --no-build --pull never --wait
```

## Railway 배포 설정

두 서비스 모두 `Arrsssa/2026-2`의 `main` 브랜치를 연결하고 **Root Directory**를 `/인공지능모델운영/campus-ai-studio`로 설정합니다. Railway는 이 폴더의 `Dockerfile`로 빌드합니다. 두 서비스는 같은 프로젝트·환경·리전에 배치하고 각각 복제본 1개로 실행합니다. [모노레포 설정](https://docs.railway.com/deployments/monorepo) · [Dockerfile](https://docs.railway.com/builds/dockerfiles) · [내부 네트워크](https://docs.railway.com/networking/private-networking/how-it-works)

| 설정 | `web` · Streamlit | `api` · FastAPI |
| --- | --- | --- |
| 접속 | 공개 HTTP 도메인, Target Port `8501` | 내부 DNS `api.railway.internal`, 포트 `8000` |
| 환경 변수 | `PORT=8501`, `COMMENT_API_URL=http://api.railway.internal:8000` | `PORT=8000`, `COMMENT_DB_PATH=/app/state/comments.sqlite3`, `RAILWAY_RUN_UID=0`, 비밀 변수 `GEMINI_API_KEY` |
| 영구 볼륨 | 없음 | `/app/state` |
| Healthcheck Path | `/_stcore/health` | `/api/settings` |

**`web` 시작 명령**

```sh
python -m streamlit run frontend/app.py --server.address 0.0.0.0 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

**`api` 시작 명령**

```sh
python -m uvicorn backend.main:create_app --factory --host 0.0.0.0 --port 8000 --no-access-log
```

Public Networking은 `web`에서만 켭니다. Railway가 root 소유로 마운트한 볼륨에 SQLite를 기록할 수 있도록 `RAILWAY_RUN_UID=0`은 `api`에만 설정합니다. `GEMINI_API_KEY`는 `api` 서비스의 Variables에만 저장하며, Git이나 Docker 빌드의 `ARG`·`ENV`에 넣지 않습니다. 공개 시연에는 가상의 댓글과 문서만 사용하세요. [도메인·포트 설정](https://docs.railway.com/networking/domains/working-with-domains) · [볼륨 권한](https://docs.railway.com/volumes#permissions)

</details>
