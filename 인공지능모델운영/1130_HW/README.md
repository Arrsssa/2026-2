# 1130 실습코드 제출

## 1. 실습 정보

- 과목명: 인공지능모델운영
- 학번: 2555038
- 이름: ARSALAN
- 실습일: 2026년 11월 30일
- 실습 환경: Google Colab / Python / Scikit-learn

## 2. 실습 목적

Titanic 데이터를 기반으로 데이터 전처리, 특성 공학, 파이프라인 구성, 교차검증 및 하이퍼파라미터 튜닝을 실습한다. 또한 불균형 데이터 처리 방법과 SHAP을 활용한 모델 설명 기법을 학습한다.

## 3. 제출 파일

| 번호 | 파일명 | 실습 내용 |
|---|---|---|
| 01 | Data_transformation_Pipelines | 데이터 전처리 및 파이프라인 구성 |
| 02 | Threefold_split_cshyperparameter | 데이터 분할 및 하이퍼파라미터 튜닝 |
| 03 | Preprocessing_inside_the_cv_loop | 교차검증 내부 전처리 및 데이터 누수 방지 |
| 04 | Titanic_KNN | Titanic 생존자 예측 KNN 모델 구축 |
| 05 | imbalanced_data | 불균형 데이터 처리 및 모델 성능 비교 |
| 06 | shap | Feature Importance, SHAP 및 Interaction Effects 분석 |

## 4. 사용 기술

- Pandas / NumPy
- Scikit-learn
- Matplotlib
- BaseEstimator / TransformerMixin
- Pipeline / ColumnTransformer
- StratifiedKFold / GridSearchCV
- KNN / Random Forest / XGBoost
- SMOTE / SHAP

## 5. 실행 방법

1. 각 `.ipynb` 파일을 Google Colab에서 연다.
2. 필요한 라이브러리를 설치한다.
3. 모든 코드 셀을 순서대로 실행한다.
4. 실행 결과와 모델 평가 지표를 확인한다.

## 6. 데이터 출처

[Titanic Dataset — GitHub](https://github.com/wesm/pydata-book/tree/3rd-edition/datasets/titanic)

## 7. 제출 형식

- PDF: 실습 코드, 실행 결과 및 분석 내용
- IPYNB: Google Colab에서 실행 가능한 Jupyter Notebook

각 실습은 독립적으로 실행할 수 있도록 구성한다.
