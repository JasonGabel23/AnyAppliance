#Dryer_RForest.py

import pandas as pd
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.ensemble import RandomForestClassifier
from xgboost import XGBClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

def main():
    # Load your collected, labeled sensor data
    data = pd.read_csv("../DataSets/dryer_data.csv")

    # Features = your sensor readings, label = the state you tagged during collection
    x = data[["vibration_rms", "current_rms", "surface_temp_c", "sound_rms"]]
    y = data["label"]  # e.g., "idle", "fill", "wash", "spin", "finished"

    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.3, random_state=42, stratify=y  # stratify keeps class balance in both splits
    )

    # Random Forest (your primary model)
    rf = RandomForestClassifier(n_estimators=100, max_depth=10, random_state=42)
    rf.fit(x_train, y_train)
    rf_pred = rf.predict(x_test)

    print("Accuracy:", accuracy_score(y_test, rf_pred))
    print(classification_report(y_test, rf_pred))
    print(confusion_matrix(y_test, rf_pred))

    # Feature importance — good for your poster
    importances = pd.Series(rf.feature_importances_, index=x.columns).sort_values(ascending=False)
    print(importances)

if __name__ == "__main__":
    main()