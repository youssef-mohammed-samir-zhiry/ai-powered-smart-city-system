# train_model.py
"""
Trains two models:
1. Category classifier (roads/lighting/waste/other)
2. Priority classifier (High/Medium/Low)

Uses TF-IDF + Logistic Regression on Arabic text.
"""

import csv
import pickle
import os

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score
from sklearn.pipeline import Pipeline

from arabic_preprocessor import preprocess


# ---------------- Paths ----------------
DATASET_PATH = "complaints_dataset.csv"
CATEGORY_MODEL_PATH = "category_model.pkl"
PRIORITY_MODEL_PATH = "priority_model.pkl"


# ---------------- Load Dataset ----------------
def load_dataset(path):
    texts = []
    categories = []
    priorities = []

    with open(path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            texts.append(row["text"])
            categories.append(row["category"])
            priorities.append(row["priority"])

    return texts, categories, priorities


# ---------------- Build Pipeline ----------------
def build_pipeline():
    """TF-IDF + Logistic Regression with Arabic preprocessing built in."""
    return Pipeline([
        ("tfidf", TfidfVectorizer(
            preprocessor=preprocess,
            ngram_range=(1, 2),       # unigrams + bigrams
            min_df=2,                  # ignore words appearing in less than 2 docs
            max_df=0.9,                # ignore words appearing in more than 90% of docs
            sublinear_tf=True,
            token_pattern=r"\b\w+\b",
        )),
        ("clf", LogisticRegression(
            max_iter=1000,
            class_weight="balanced",   # handle imbalance
            C=1.0,
            random_state=42,
        )),
    ])


# ---------------- Train ----------------
def train_classifier(texts, labels, label_name):
    print(f"\n{'='*60}")
    print(f"Training {label_name} classifier")
    print(f"{'='*60}")

    # Split
    X_train, X_test, y_train, y_test = train_test_split(
        texts, labels, test_size=0.2, random_state=42, stratify=labels
    )

    # Train
    pipeline = build_pipeline()
    pipeline.fit(X_train, y_train)

    # Evaluate
    y_pred = pipeline.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)

    print(f"\n📊 Accuracy: {accuracy:.2%}")
    print(f"\n📋 Classification Report:")
    print(classification_report(y_test, y_pred, zero_division=0))

    return pipeline, accuracy


# ---------------- Save Model ----------------
def save_model(pipeline, path):
    with open(path, "wb") as f:
        pickle.dump(pipeline, f)
    size_kb = os.path.getsize(path) / 1024
    print(f"💾 Model saved to {path} ({size_kb:.1f} KB)")


# ---------------- Test on Sample Inputs ----------------
def test_on_samples(category_model, priority_model):
    print(f"\n{'='*60}")
    print("Testing on sample complaints")
    print(f"{'='*60}")

    samples = [
        "حريق كبير في عمارة بجوار المدرسة محتاج إطفاء فورا",
        "حفرة كبيرة جدا في الشارع الرئيسي تسببت في حوادث",
        "عمود نور مكسور في شارعنا من أسبوع",
        "قمامة متراكمة وحشرات منتشرة",
        "في حفرة صغيرة قدام البيت",
        "الإضاءة في الشارع ضعيفة شوية",
        "كابلات كهرباء مكشوفة وفيها شرر",
        "ريحة قمامة فظيعة من المخلفات الطبية",
        "مبنى مايل ممكن يقع",
    ]

    for text in samples:
        cat = category_model.predict([text])[0]
        cat_proba = max(category_model.predict_proba([text])[0])
        pri = priority_model.predict([text])[0]
        pri_proba = max(priority_model.predict_proba([text])[0])

        print(f"\n📝 {text}")
        print(f"   ➡️  Category: {cat} ({cat_proba:.0%})  |  Priority: {pri} ({pri_proba:.0%})")


# ---------------- Main ----------------
def main():
    print(f"📂 Loading dataset from {DATASET_PATH}...")

    if not os.path.exists(DATASET_PATH):
        print(f"❌ Dataset not found: {DATASET_PATH}")
        return

    texts, categories, priorities = load_dataset(DATASET_PATH)
    print(f"✅ Loaded {len(texts)} examples")

    # Train category model
    cat_model, cat_acc = train_classifier(texts, categories, "Category")
    save_model(cat_model, CATEGORY_MODEL_PATH)

    # Train priority model
    pri_model, pri_acc = train_classifier(texts, priorities, "Priority")
    save_model(pri_model, PRIORITY_MODEL_PATH)

    # Final summary
    print(f"\n{'='*60}")
    print("✅ Training complete!")
    print(f"{'='*60}")
    print(f"Category accuracy: {cat_acc:.2%}")
    print(f"Priority accuracy: {pri_acc:.2%}")

    # Quick sanity check
    test_on_samples(cat_model, pri_model)


if __name__ == "__main__":
    main()
