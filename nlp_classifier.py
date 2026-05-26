# nlp_classifier.py
"""
Lightweight Arabic NLP classifier using trained TF-IDF + Logistic Regression models.
Falls back to keyword matching if models are not found.
"""

import os
import pickle

# ---------------- Paths ----------------
CATEGORY_MODEL_PATH = "category_model.pkl"
PRIORITY_MODEL_PATH = "priority_model.pkl"


# ---------------- Lazy-loaded models ----------------
_category_model = None
_priority_model = None
_models_loaded = False


def load_models():
    """Load the trained ML models (called once at startup)."""
    global _category_model, _priority_model, _models_loaded

    if _models_loaded:
        return True

    try:
        if not os.path.exists(CATEGORY_MODEL_PATH):
            print(f"⚠️  {CATEGORY_MODEL_PATH} not found. Run: python train_model.py")
            return False
        if not os.path.exists(PRIORITY_MODEL_PATH):
            print(f"⚠️  {PRIORITY_MODEL_PATH} not found. Run: python train_model.py")
            return False

        print("📂 Loading trained ML models...")
        with open(CATEGORY_MODEL_PATH, "rb") as f:
            _category_model = pickle.load(f)
        with open(PRIORITY_MODEL_PATH, "rb") as f:
            _priority_model = pickle.load(f)

        _models_loaded = True
        print("✅ ML models loaded successfully!")
        return True
    except Exception as e:
        print(f"❌ Failed to load models: {e}")
        return False


def get_classifier():
    """Compatibility helper - just ensures models are loaded."""
    load_models()
    return _category_model is not None and _priority_model is not None


# ---------------- Fallback: Keyword Matching ----------------
CATEGORY_KEYWORDS = {
    "waste": ["قمامة", "زبالة", "نفايات", "مخلفات", "garbage", "trash"],
    "lighting": ["نور", "إنارة", "إضاءة", "كهرباء", "عمود", "لمبة", "light", "lamp"],
    "roads": ["طريق", "شارع", "حفرة", "إسفلت", "رصيف", "كوبري", "road", "hole"],
}

HIGH_PRIORITY_KEYWORDS = ["حريق", "خطر", "حادث", "إنفجار", "ضحايا", "عاجل", "fire", "accident"]
MEDIUM_PRIORITY_KEYWORDS = ["مكسور", "بايظ", "مش شغال", "متراكم", "urgent"]


def classify_with_keywords(text):
    """Simple keyword-based fallback."""
    if not text:
        return "other"

    text_lower = text.lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if kw in text_lower:
                return category
    return "other"


def priority_with_keywords(text):
    """Simple keyword-based priority fallback."""
    if not text:
        return "Low"

    text_lower = text.lower()
    for kw in HIGH_PRIORITY_KEYWORDS:
        if kw in text_lower:
            return "High"
    for kw in MEDIUM_PRIORITY_KEYWORDS:
        if kw in text_lower:
            return "Medium"
    return "Low"


# ---------------- Main Classification API ----------------
def classify(text):
    """
    Classify text into a category.
    Returns: 'roads', 'lighting', 'waste', or 'other'
    """
    if not text or not text.strip():
        return "other"

    if not _models_loaded:
        load_models()

    if _category_model is not None:
        try:
            return _category_model.predict([text])[0]
        except Exception as e:
            print(f"⚠️ Category model error, using fallback: {e}")
            return classify_with_keywords(text)

    return classify_with_keywords(text)


def get_priority(text):
    """
    Determine priority level.
    Returns: 'High', 'Medium', or 'Low'
    """
    if not text or not text.strip():
        return "Low"

    if not _models_loaded:
        load_models()

    if _priority_model is not None:
        try:
            return _priority_model.predict([text])[0]
        except Exception as e:
            print(f"⚠️ Priority model error, using fallback: {e}")
            return priority_with_keywords(text)

    return priority_with_keywords(text)


def classify_complaint(text):
    """
    Classify both category and priority in one call.
    Returns dict with 'category', 'priority', and confidence scores.
    """
    if not text or not text.strip():
        return {
            "category": "other",
            "priority": "Low",
            "category_score": 0.0,
            "priority_score": 0.0,
        }

    if not _models_loaded:
        load_models()

    # Use ML models if available
    if _category_model is not None and _priority_model is not None:
        try:
            cat = _category_model.predict([text])[0]
            cat_proba = float(max(_category_model.predict_proba([text])[0]))

            pri = _priority_model.predict([text])[0]
            pri_proba = float(max(_priority_model.predict_proba([text])[0]))

            return {
                "category": cat,
                "priority": pri,
                "category_score": round(cat_proba, 3),
                "priority_score": round(pri_proba, 3),
            }
        except Exception as e:
            print(f"⚠️ ML classification error, using fallback: {e}")

    # Fallback: keyword matching
    return {
        "category": classify_with_keywords(text),
        "priority": priority_with_keywords(text),
        "category_score": 0.5,  # unknown confidence
        "priority_score": 0.5,
    }


# ---------------- Test ----------------
if __name__ == "__main__":
    load_models()

    test_cases = [
        "حريق في المبنى المجاور للمدرسة",
        "حفرة كبيرة جداً في الشارع تسببت في حادث سيارة",
        "عمود نور مكسور في الشارع",
        "قمامة متراكمة لمدة أسبوع",
        "هناك شجرة متساقطة على الطريق",
        "في حفرة صغيرة قدام البيت",
        "ريحة قمامة فظيعة وفئران",
        "كابلات كهرباء مكشوفة وفيها شرر",
    ]

    print("\n" + "=" * 70)
    print("Testing NLP Classifier")
    print("=" * 70)

    for text in test_cases:
        result = classify_complaint(text)
        print(f"\n📝 {text}")
        print(f"   Category: {result['category']:10} ({result['category_score']:.0%})")
        print(f"   Priority: {result['priority']:10} ({result['priority_score']:.0%})")
