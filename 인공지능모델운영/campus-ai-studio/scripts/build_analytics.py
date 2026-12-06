"""Build the EDA and Titanic results served by the app. Run from Term-Project."""

import argparse
import json
from importlib.metadata import version
from pathlib import Path
from shutil import copyfileobj
from urllib.request import urlopen
from xml.etree import ElementTree

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, make_scorer, recall_score
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier


SEED = 42
N_SPLITS = 5
NUMERIC = ['Age', 'Fare', 'SibSp', 'Parch']
CATEGORICAL = ['Pclass', 'Sex', 'Embarked']
FEATURES = NUMERIC + CATEGORICAL
TARGET = 'Survived'
KEY = 'PassengerId'
ROOT = Path(__file__).resolve().parents[1]


SOURCE_REVISION = 'a892791ce5a3831134cfa2989033ecbb9289f1ea'
SOURCE_URL = f'https://raw.githubusercontent.com/wesm/pydata-book/{SOURCE_REVISION}/datasets'
EDA_FILES = ('bitly_usagov/example.txt', 'movielens/users.dat', 'movielens/ratings.dat', 'movielens/movies.dat')
TITANIC_FILES = ('train.csv', 'test.csv', 'genderclassmodel.csv')


def download_source(relative: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + '.part')
    try:
        with urlopen(f'{SOURCE_URL}/{relative}', timeout=45) as response, temporary.open('wb') as local:
            copyfileobj(response, local)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def build_eda_from_sources(directory: Path) -> dict:
    # Reproduce the algorithms of the two original EDA quiz notebooks from raw files.
    frame = pd.read_json(directory / EDA_FILES[0], lines=True)
    visits = frame.loc[frame['a'].notna(), ['a', 'tz']].copy()
    visits['tz'] = visits['tz'].fillna('Missing').replace('', 'Unknown')
    visits['os'] = visits['a'].str.contains('Windows', regex=False).map({True: 'Windows', False: 'Not Windows'})
    top = visits['tz'].value_counts().head(10).index
    order = pd.MultiIndex.from_product([top, ['Windows', 'Not Windows']], names=['tz', 'os'])
    counts = (visits[visits['tz'].isin(top)].groupby(['tz', 'os']).size()
              .reindex(order, fill_value=0).rename('count').reset_index())
    counts['ratio'] = counts['count'] / counts.groupby('tz')['count'].transform('sum')

    def read_movielens(name, columns):
        return pd.read_csv(directory / 'movielens' / f'{name}.dat', sep='::',
                           engine='python', header=None, names=columns, encoding='latin-1')

    users = read_movielens('users', ['user_id', 'gender', 'age', 'occupation', 'zip'])
    ratings = read_movielens('ratings', ['user_id', 'movie_id', 'rating', 'timestamp'])
    movies = read_movielens('movies', ['movie_id', 'title', 'genres'])
    merged = (ratings.merge(users[['user_id', 'gender']], on='user_id', validate='many_to_one')
              .merge(movies, on='movie_id', validate='many_to_one'))
    eligible = merged.groupby('movie_id').size().loc[lambda n: n.ge(250)].index
    means = (merged[merged['movie_id'].isin(eligible)]
             .pivot_table(index='movie_id', columns='gender', values='rating', aggfunc='mean')
             .dropna(subset=['M', 'F']).reset_index())
    means['diff'] = means['M'] - means['F']
    by_genre = means.merge(movies, on='movie_id', validate='one_to_one')
    by_genre['genre'] = by_genre['genres'].str.split('|', regex=False)
    by_genre = by_genre.explode('genre').assign(abs_diff=lambda d: d['diff'].abs())
    result = (by_genre.sort_values(['abs_diff', 'movie_id'], ascending=[False, True])
              .drop_duplicates('genre').sort_values(['diff', 'genre'])[['genre', 'title', 'diff']].copy())
    # Match the precision of the notebook's displayed table.
    result['diff'] = result['diff'].round(6)
    if len(counts) != 20 or len(result) != 18:
        raise ValueError('Unexpected output from source EDA files')
    return {'bitly': counts.to_dict(orient='records'), 'movielens': result.to_dict(orient='records')}



def notebook_table(directory: Path, suffix: str, columns: list[str]) -> pd.DataFrame:
    paths = list(directory.glob(f'*{suffix}.ipynb'))
    if len(paths) != 1:
        raise ValueError(f'Expected one notebook matching {suffix}.ipynb in {directory}')
    notebook = json.loads(paths[0].read_text(encoding='utf-8'))
    for cell in notebook['cells']:
        for output in cell.get('outputs', []):
            rendered = ''.join(output.get('data', {}).get('text/html', []))
            start = rendered.find('<table')
            end = rendered.find('</table>', start)
            if start < 0 or end < 0:
                continue
            table = ElementTree.fromstring(rendered[start:end + len('</table>')])
            headers = [cell.text for cell in table.findall('./thead/tr/th') if cell.text]
            if set(columns).issubset(headers):
                rows = [[cell.text for cell in row.findall('td')] for row in table.findall('./tbody/tr')]
                return pd.DataFrame(rows, columns=headers)[columns].copy()
    raise ValueError(f'The saved notebook has no result table with columns {columns}')


def build_eda(directory: Path) -> dict:
    # Reuse the saved, checked tables from EDA_Quiz_Answers without rerunning or changing the notebooks.
    bitly = notebook_table(directory, 'Quiz_01_Bitly', ['tz', 'os', 'count', 'ratio'])
    bitly = bitly.astype({'count': int, 'ratio': float})
    totals = bitly.groupby('tz')['count'].transform('sum')
    if (len(bitly) != 20 or bitly['tz'].nunique() != 10 or bitly.duplicated(['tz', 'os']).any()
            or set(bitly['os']) != {'Windows', 'Not Windows'} or not np.allclose(bitly['ratio'], bitly['count'] / totals, atol=1e-6)):
        raise ValueError('Unexpected Bitly table in the verified notebook')
    bitly['ratio'] = bitly['count'] / totals

    movielens = notebook_table(directory, 'Quiz_02_MovieLens', ['genre', 'title', 'diff'])
    movielens = movielens.astype({'diff': float})
    if len(movielens) != 18 or not movielens['genre'].is_unique or not movielens['diff'].between(-4, 4).all():
        raise ValueError('Unexpected MovieLens table in the verified notebook')
    return {'bitly': bitly.to_dict(orient='records'), 'movielens': movielens.to_dict(orient='records')}


def model_pipelines() -> dict[str, Pipeline]:
    preprocessing = ColumnTransformer([
        ('numeric', Pipeline([('impute', SimpleImputer(strategy='median')), ('scale', StandardScaler())]), NUMERIC),
        ('category', Pipeline([('impute', SimpleImputer(strategy='most_frequent')),
                              ('encode', OneHotEncoder(handle_unknown='ignore', sparse_output=False))]), CATEGORICAL),
    ])
    models = {
        'KNN': KNeighborsClassifier(n_neighbors=5),
        'Logistic Regression': LogisticRegression(max_iter=1000, random_state=SEED),
        'Naive Bayes': GaussianNB(),
        'Decision Tree': DecisionTreeClassifier(max_depth=5, min_samples_leaf=5, random_state=SEED),
        'Random Forest': RandomForestClassifier(n_estimators=250, min_samples_leaf=3, random_state=SEED, n_jobs=1),
        'XGBoost': XGBClassifier(
            n_estimators=160, max_depth=3, learning_rate=0.05, subsample=0.9, colsample_bytree=0.9,
            tree_method='hist', eval_metric='logloss', random_state=SEED, n_jobs=1,
        ),
    }
    return {name: Pipeline([('preprocess', preprocessing), ('classify', model)]) for name, model in models.items()}


def compare_by_passenger_id(predictions: pd.DataFrame, baseline: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    if (not predictions[KEY].is_unique or not baseline[KEY].is_unique
            or predictions[KEY].isna().any() or baseline[KEY].isna().any()
            or set(predictions[KEY]) != set(baseline[KEY]) or not baseline[TARGET].isin([0, 1]).all()):
        raise ValueError('test.csv and genderclassmodel.csv must contain matching, unique PassengerId values')
    matched = predictions.merge(baseline.rename(columns={TARGET: 'BaselinePrediction'}), on=KEY, validate='one_to_one')
    matched['MatchesBaseline'] = matched['Prediction'].eq(matched['BaselinePrediction'])
    agreements = int(matched['MatchesBaseline'].sum())
    return matched, {
        'file': 'genderclassmodel.csv',
        'compared': len(matched),
        'agreements': agreements,
        'disagreements': len(matched) - agreements,
        'agreement_rate': agreements / len(matched),
    }


def build_titanic(directory: Path) -> tuple[dict, pd.DataFrame]:
    train = pd.read_csv(directory / 'train.csv', usecols=[TARGET, *FEATURES])
    test = pd.read_csv(directory / 'test.csv', usecols=[KEY, *FEATURES])
    baseline = pd.read_csv(directory / 'genderclassmodel.csv', usecols=[KEY, TARGET])
    folds = StratifiedKFold(n_splits=N_SPLITS, shuffle=True, random_state=SEED)
    scores = {
        'recall': make_scorer(recall_score, zero_division=0),
        'f1': make_scorer(f1_score, zero_division=0),
        'auroc': 'roc_auc',
        # Match the instructor's PR_AUC calculation: average precision (AP).
        'pr_auc': 'average_precision',
    }
    pipelines = model_pipelines()
    features, labels = train[FEATURES], train[TARGET]
    metrics = []
    for name, pipeline in pipelines.items():
        results = cross_validate(pipeline, features, labels, cv=folds, scoring=scores, error_score='raise')
        metrics.append({'model': name, **{metric: float(results[f'test_{metric}'].mean()) for metric in scores}})
    metrics.sort(key=lambda row: (row['pr_auc'], row['f1']), reverse=True)
    winner = metrics[0]['model']
    selected = pipelines[winner].fit(features, labels)
    predictions = pd.DataFrame({
        KEY: test[KEY],
        'Prediction': selected.predict(test[FEATURES]).astype(int),
        'SurvivalProbability': selected.predict_proba(test[FEATURES])[:, 1],
    })
    paired, agreement = compare_by_passenger_id(predictions, baseline)
    result = {
        'train_rows': len(train),
        'test_rows': len(test),
        'cv_folds': N_SPLITS,
        'seed': SEED,
        'features': FEATURES,
        'models': metrics,
        'selected_model': winner,
        'baseline': agreement,
        'versions': {name: version(name) for name in ('scikit-learn', 'xgboost', 'pandas', 'numpy')},
    }
    return result, paired


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--eda-quizzes', type=Path, help='Read outputs from executed Bitly and MovieLens notebooks')
    mode.add_argument('--download-sources', action='store_true', help='Download the pinned public datasets and compute EDA directly')
    parser.add_argument('--titanic-dir', type=Path, default=ROOT / 'data' / 'local' / 'titanic')
    args = parser.parse_args()
    if args.download_sources:
        source_dir = ROOT / 'data' / 'local' / 'eda_sources'
        for relative in EDA_FILES:
            download_source(relative, source_dir / relative)
        for filename in TITANIC_FILES:
            download_source(f'titanic/{filename}', args.titanic_dir / filename)
        eda = build_eda_from_sources(source_dir)
    else:
        eda = build_eda(args.eda_quizzes)
    titanic, predictions = build_titanic(args.titanic_dir)
    out = ROOT / 'data' / 'analytics'
    out.mkdir(exist_ok=True, parents=True)
    predictions.to_csv(out / 'titanic_predictions.csv', index=False, float_format='%.8f')
    temporary = out / 'results.json.tmp'
    temporary.write_text(json.dumps({**eda, 'titanic': titanic}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(out / 'results.json')
    print(f'Bitly: {len(eda["bitly"])} rows; MovieLens: {len(eda["movielens"])} genres')
    print(json.dumps(titanic, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
