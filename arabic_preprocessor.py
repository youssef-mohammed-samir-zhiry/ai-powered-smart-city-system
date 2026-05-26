# arabic_preprocessor.py
"""
Arabic text preprocessing pipeline.
Handles normalization, stopwords, and basic stemming.
"""

import re

# ---------------- Arabic Stopwords ----------------
ARABIC_STOPWORDS = {
    "في", "من", "على", "إلى", "عن", "مع", "هذا", "هذه", "ذلك", "تلك",
    "التي", "الذي", "اللي", "هو", "هي", "هم", "نحن", "أنت", "أنا",
    "كان", "كانت", "يكون", "تكون", "ليس", "ليست", "لم", "لن", "لا",
    "ما", "ماذا", "متى", "أين", "كيف", "لماذا", "هل", "أن", "إن",
    "قد", "كل", "بعض", "غير", "بين", "حيث", "لكن", "أو", "و", "ف",
    "ثم", "بل", "إذا", "حتى", "فقط", "أيضا", "أيضاً", "كما", "مثل",
    "عند", "عندما", "بعد", "قبل", "خلال", "أمام", "وراء", "تحت", "فوق",
    "داخل", "خارج", "يا", "أيها", "أيتها", "ال", "لـ", "بـ", "كـ", "وـ",
    "تم", "تمت", "يتم", "ده", "دي", "دول", "كده", "زي", "علشان", "عشان",
}

# ---------------- Diacritics (Tashkeel) ----------------
ARABIC_DIACRITICS = re.compile(r"""
    [\u0617-\u061A\u064B-\u0652\u0670\u06D6-\u06ED]
""", re.VERBOSE)


# ---------------- Normalization Functions ----------------
def remove_diacritics(text):
    """Remove Arabic diacritics (tashkeel)."""
    return ARABIC_DIACRITICS.sub("", text)


def normalize_alef(text):
    """Unify all forms of alef to the basic alef."""
    text = re.sub(r"[إأآا]", "ا", text)
    return text


def normalize_yaa(text):
    """Unify yaa/alef maksura."""
    text = re.sub(r"[ىي]", "ي", text)
    return text


def normalize_taa(text):
    """Convert taa marbouta to haa."""
    text = re.sub(r"ة", "ه", text)
    return text


def normalize_hamza(text):
    """Remove hamzas on top of letters."""
    text = re.sub(r"[ؤئء]", "", text)
    return text


def remove_tatweel(text):
    """Remove tatweel (kashida)."""
    return re.sub(r"ـ", "", text)


def remove_punctuation(text):
    """Remove Arabic and English punctuation."""
    arabic_punct = r"[،؛؟!.…«»\"\'()\[\]{}\-_/\\]"
    text = re.sub(arabic_punct, " ", text)
    text = re.sub(r"[!\"#$%&'()*+,-./:;<=>?@\[\]^_`{|}~]", " ", text)
    return text


def remove_numbers(text):
    """Remove Arabic and English digits."""
    text = re.sub(r"[0-9٠-٩]", "", text)
    return text


def remove_extra_whitespace(text):
    """Collapse multiple spaces into one."""
    return re.sub(r"\s+", " ", text).strip()


def remove_repeated_chars(text):
    """Reduce 3+ repeated chars to 2 (e.g., 'كبييييير' -> 'كبيير')."""
    return re.sub(r"(.)\1{2,}", r"\1\1", text)


def remove_english_chars(text):
    """Optional: remove English characters."""
    return re.sub(r"[a-zA-Z]", "", text)


# ---------------- Light Stemming ----------------
PREFIXES = ["ال", "وال", "بال", "كال", "فال", "لل", "و", "ف", "ب", "ك", "ل"]
SUFFIXES = ["ها", "هم", "هن", "كم", "كن", "نا", "ون", "ين", "ات", "ان", "ه", "ك", "ي", "ت", "ا"]


def light_stem(word):
    """
    Very light stemmer - removes common prefixes and suffixes.
    Won't perfectly extract roots but unifies similar word forms.
    """
    if len(word) < 4:
        return word

    # Try removing prefixes
    for prefix in sorted(PREFIXES, key=len, reverse=True):
        if word.startswith(prefix) and len(word) - len(prefix) >= 3:
            word = word[len(prefix):]
            break

    # Try removing suffixes
    for suffix in sorted(SUFFIXES, key=len, reverse=True):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[:-len(suffix)]
            break

    return word


def remove_stopwords(text):
    """Remove Arabic stopwords."""
    words = text.split()
    return " ".join(w for w in words if w not in ARABIC_STOPWORDS)


# ---------------- Main Preprocessing Pipeline ----------------
def preprocess(text, apply_stemming=True):
    """
    Full Arabic preprocessing pipeline.
    
    Args:
        text: input Arabic text
        apply_stemming: whether to apply light stemming
    
    Returns:
        cleaned, normalized text ready for ML model
    """
    if not text or not isinstance(text, str):
        return ""

    # 1. Lowercase (helpful for any English mixed in)
    text = text.lower()

    # 2. Remove diacritics
    text = remove_diacritics(text)

    # 3. Remove tatweel
    text = remove_tatweel(text)

    # 4. Reduce repeated characters
    text = remove_repeated_chars(text)

    # 5. Normalize letters
    text = normalize_alef(text)
    text = normalize_yaa(text)
    text = normalize_taa(text)
    text = normalize_hamza(text)

    # 6. Remove punctuation and numbers
    text = remove_punctuation(text)
    text = remove_numbers(text)

    # 7. Clean whitespace
    text = remove_extra_whitespace(text)

    # 8. Remove stopwords
    text = remove_stopwords(text)

    # 9. Apply light stemming
    if apply_stemming:
        words = text.split()
        words = [light_stem(w) for w in words]
        text = " ".join(words)

    # 10. Final whitespace cleanup
    text = remove_extra_whitespace(text)

    return text


# ---------------- Test ----------------
if __name__ == "__main__":
    test_texts = [
        "في الشارع دا فيه حُفرة كبيييره أوي والعربيات بتقع فيها!",
        "حَرِيق كبير في عمارة سكنية بالقرب من المدرسة، الإطفاء لازم يجي بسرعة!!!",
        "القمامة متراكمة من 3 أيام والريحه فظيعة",
        "عمود النور مكسور والشارع ضلمه طول الليل",
        "أنا عايز أبلغ عن مشكلة في الكهرباء عندنا",
    ]

    print("=" * 70)
    print("Testing Arabic Preprocessor")
    print("=" * 70)

    for text in test_texts:
        cleaned = preprocess(text)
        print(f"\nقبل:  {text}")
        print(f"بعد:  {cleaned}")
