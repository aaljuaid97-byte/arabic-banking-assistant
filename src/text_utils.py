"""توحيد الكتابة العربية — يُستخدم في البنك الوهمي وفي التصحيح."""
import re

_DIAC = re.compile(r"[ً-ْـ]")
_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def normalize_ar(text: str) -> str:
    t = _DIAC.sub("", str(text)).translate(_AR_DIGITS).strip().lower()
    t = re.sub("[إأآا]", "ا", t)
    t = t.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    return re.sub(r"\s+", " ", t)
