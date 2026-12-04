"""Train per-appliance stage classifiers and normal-operation detectors."""

import pathlib
import sys
from datetime import datetime

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import GridSearchCV, train_test_split
from xgboost import XGBClassifier

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Common.appliances import PROFILES, profile
from Common.features import FEATURES, reading_features

DATA_ROOT = ROOT / 'DataSets'
MODEL_ROOT = ROOT / 'AI' / 'artifacts'
FIELD_ALIASES = {
    'vibration_rms_m_s2': ('vibration_rms_m_s2', 'vibration_rms'),
    'sound_rms': ('sound_rms',),
    'surface_temperature_c': ('surface_temperature_c', 'surface_temp_c'),
    'ambient_temperature_c': ('ambient_temperature_c',),
    'humidity_pct': ('humidity_pct',),
    'pressure_hpa': ('pressure_hpa',),
}


def normalize_record(record):
    # Accept the live collector column names and the older flat CSV names.
    values = {}
    for feature, aliases in FIELD_ALIASES.items():
        for alias in aliases:
            if record.get(alias) not in (None, ''):
                values[feature] = record[alias]
                break
    values['label'] = record.get('label', 'unlabeled')
    values['timestamp'] = record.get('timestamp', '')
    return values


def correct_short_label_flip(records):
    # Fix the accidental four-second rinse between two continuous wash labels.
    segments = []
    start = 0
    for index in range(1, len(records) + 1):
        if index == len(records) or records[index].get('label') != records[start].get('label'):
            segments.append((start, index - 1, records[start].get('label')))
            start = index

    for segment_index in range(1, len(segments) - 1):
        first, last, label = segments[segment_index]
        previous_label = segments[segment_index - 1][2]
        next_label = segments[segment_index + 1][2]
        start_time = datetime.fromisoformat(records[first]['timestamp'])
        end_time = datetime.fromisoformat(records[last]['timestamp'])
        duration = (end_time - start_time).total_seconds()
        if label == 'rinse' and previous_label == next_label == 'wash' and duration <= 10:
            for record in records[first:last + 1]:
                record['label'] = 'wash'
    return records


def read_sessions(appliance_type):
    # Read each session separately so adjacent sessions never share examples.
    records = []
    session_files = sorted((DATA_ROOT / appliance_type).glob('*/readings.csv'))
    for source in session_files:
        frame = pd.read_csv(source)
        session_records = [normalize_record(row) for row in frame.to_dict('records')]
        if (appliance_type == 'washer'
                and source.parent.name == 'washer_20261203_194010_722715'):
            correct_short_label_flip(session_records)
        for row in session_records:
            feature_values = reading_features(row)
            label = row.get('label')
            if (feature_values is not None
        and label != 'unlabeled'
        and label in PROFILES[appliance_type]['labels']):
                records.append((feature_values, label, source.parent.name))
    return records


def report_model(name, model, x_test, y_test, decode=None):
    predictions = model.predict(x_test)
    if decode:
        predictions = [decode[int(value)] for value in predictions]
    score = accuracy_score(y_test, predictions)
    print(f'{name} accuracy: {score:.3f}')
    print(classification_report(y_test, predictions, zero_division=0))
    print(confusion_matrix(y_test, predictions, labels=sorted(set(y_test))))
    return score


def train(appliance_type):
    profile(appliance_type)
    rows = read_sessions(appliance_type)
    if not rows:
        raise SystemExit(
            f'No usable labeled readings found under {DATA_ROOT / appliance_type}. '
            f'Collect readings with these fields: {", ".join(FEATURES)}.'
        )

    x = pd.DataFrame([row[0] for row in rows], columns=FEATURES)
    y = pd.Series([row[1] for row in rows], name='label')
    stage_model = None
    model_kind = None
    stage_labels = sorted(y.unique())

    if len(stage_labels) > 1:
        if int(y.value_counts().min()) < 4:
            raise SystemExit('Collect at least four labeled readings for each stage before training.')
        x_train, x_test, y_train, y_test = train_test_split(
            x, y, test_size=0.3, random_state=42, stratify=y
        )

        # Search includes the original 100-tree, depth-10 Random Forest setting.
        folds = min(3, int(y_train.value_counts().min()))
        search = GridSearchCV(
            RandomForestClassifier(random_state=42),
            {'n_estimators': [100, 200], 'max_depth': [10, None]},
            scoring='accuracy', cv=folds, n_jobs=1,
        )
        search.fit(x_train, y_train)
        forest = search.best_estimator_
        print(f'Random Forest settings: {search.best_params_}')
        forest_score = report_model('Random Forest', forest, x_test, y_test)

        # XGBoost takes integer class IDs; the ordered label list is saved for Pi inference.
        label_to_number = {label: number for number, label in enumerate(stage_labels)}
        xgb = XGBClassifier(
            n_estimators=100, max_depth=10, learning_rate=0.1,
            subsample=0.8, colsample_bytree=0.8,
            objective='multi:softprob', num_class=len(stage_labels),
            eval_metric='mlogloss', random_state=42, n_jobs=1,
        )
        xgb.fit(x_train, y_train.map(label_to_number))
        xgb_score = report_model(
            'XGBoost', xgb, x_test, y_test, decode=stage_labels
        )

        if xgb_score > forest_score:
            stage_model = xgb
            model_kind = 'xgboost'
            stage_model.fit(x, y.map(label_to_number))
        else:
            stage_model = forest
            model_kind = 'random_forest'
            stage_model.fit(x, y)
        print(f'Live stage model: {model_kind}')
        importances = sorted(
            zip(FEATURES, stage_model.feature_importances_),
            key=lambda item: item[1],
            reverse=True,
        )
        print('Feature importance:')
        for name, importance in importances:
            print(f'  {name}: {importance:.4f}')

    feature_matrix = x.to_numpy(dtype=float)
    labels = y.to_numpy()
    anomaly_models = {}
    for stage in stage_labels:
        normal_rows = feature_matrix[labels == stage]
        if len(normal_rows) < 20:
            print(f'Skipping {stage} anomaly model: need 20 readings, found {len(normal_rows)}.')
            continue
        detector = IsolationForest(n_estimators=200, contamination=0.02, random_state=42)
        detector.fit(normal_rows)
        anomaly_models[stage] = detector

    bundle = {
        'appliance_type': appliance_type,
        'feature_names': list(FEATURES),
        'stage_model': stage_model,
        'model_kind': model_kind,
        'stage_labels': stage_labels,
        'anomaly_models': anomaly_models,
        'training_rows': len(rows),
        'sessions': sorted(set(row[2] for row in rows)),
    }
    MODEL_ROOT.mkdir(parents=True, exist_ok=True)
    artifact = MODEL_ROOT / f'{appliance_type}.joblib'
    joblib.dump(bundle, artifact)
    print(f'Saved model to {artifact}')


def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument('appliance', choices=sorted(PROFILES))
    args = parser.parse_args()
    train(args.appliance)


if __name__ == '__main__':
    main()
