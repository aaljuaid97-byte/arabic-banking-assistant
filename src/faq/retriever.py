"""
بحث BM25 بسيط على أسئلة ساب الشائعة — بدون مكتبات خارجية.
يشمل: توحيد الكتابة العربية، حذف كلمات شائعة (فصحى + لهجة)، ومرادفات لهجية بسيطة.
"""
import json, math, os, re
from collections import Counter

FAQ_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "faq", "sab_faq.jsonl")

_DIAC = re.compile(r"[ً-ْـ]")   # التشكيل والتطويل
STOP = set("""
في من على الى إلى عن مع او أو و ثم هل ما ماذا كيف كم وش ايش إيش ليش متى وين اين أين
انا أنا ابي ابغى أبي أبغى ابغا ابغي ودي اقدر أقدر اسوي أسوي سويت ابيك
هذا هذه ذا ذي اللي الذي التي لو اذا إذا يا لي لك عندي عندك فيه فيها بس
الحين يوم مره مرة شي شيء طيب تمام لو سمحت
""".split())

# مرادفات: كلمة ← كلمة موحدة (تُطبَّق بعد التوحيد الإملائي)
SYN = {
    "كاش": "نقد", "نقدي": "نقد", "نقدا": "نقد", "فلوس": "مبلغ", "كاشير": "صراف",
    "atm": "صراف", "الصراف": "صراف", "صرافه": "صراف", "مكينه": "صراف", "مكينة": "صراف",
    "ضاعت": "فقد", "ضايعه": "فقد", "ضاع": "فقد", "فقدت": "فقد", "مفقوده": "فقد", "ضياع": "فقد",
    "انسرقت": "سرق", "سرقت": "سرق", "مسروقه": "سرق",
    "الباسورد": "مرور", "باسورد": "مرور", "كلمه": "مرور", "السر": "سري", "السري": "سري", "pin": "سري",
    "حول": "تحويل", "احول": "تحويل", "أحول": "تحويل", "حوالة": "تحويل", "حواله": "تحويل", "تحويلات": "تحويل",
    "التطبيق": "تطبيق", "الجوال": "تطبيق", "ابلكيشن": "تطبيق", "app": "تطبيق",
    "رسوم": "رسوم", "عموله": "رسوم", "عمولة": "رسوم", "كم يكلف": "رسوم",
    "الحد": "حد", "ليمت": "حد", "limit": "حد",
    "فاتوره": "فواتير", "فاتورة": "فواتير", "الفواتير": "فواتير", "سداد": "فواتير",
    "مدى": "مدى", "البطاقه": "بطاقه", "بطاقتي": "بطاقه", "كرت": "بطاقه", "الكرت": "بطاقه",
}


def normalize(text: str) -> str:
    t = _DIAC.sub("", text.lower())
    t = re.sub("[إأآا]", "ا", t)
    t = t.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    t = re.sub(r"[^\w\s]", " ", t)
    return t


def tokenize(text: str):
    out = []
    for w in normalize(text).split():
        if w in STOP or len(w) < 2:
            continue
        w = SYN.get(w, w)
        if w.startswith("ال") and len(w) > 4:      # حذف "ال" التعريف
            w = w[2:]
        elif w.startswith("وال") and len(w) > 5:
            w = w[3:]
        elif w.startswith("و") and len(w) > 4:
            w = w[1:]
        w = SYN.get(w, w)
        if w not in STOP:
            out.append(w)
    return out


class FAQRetriever:
    def __init__(self, path: str = FAQ_PATH, k1: float = 1.5, b: float = 0.75):
        with open(path, encoding="utf-8") as f:
            self.docs = [json.loads(l) for l in f if l.strip()]
        # السؤال مكرر مرتين ليكون وزنه أعلى من الجواب
        self.toks = [tokenize(d["question"] + " " + d["question"] + " " + d["answer"]) for d in self.docs]
        self.k1, self.b = k1, b
        self.avgdl = sum(map(len, self.toks)) / len(self.toks)
        df = Counter(t for doc in self.toks for t in set(doc))
        N = len(self.toks)
        self.idf = {t: math.log(1 + (N - n + 0.5) / (n + 0.5)) for t, n in df.items()}
        self.tf = [Counter(doc) for doc in self.toks]

    def search(self, query: str, top_k: int = 3, min_score: float = 2.0):
        q = tokenize(query)
        scores = []
        for i, tf in enumerate(self.tf):
            dl = len(self.toks[i])
            s = 0.0
            for t in q:
                if t in tf:
                    f = tf[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
            if s >= min_score:
                scores.append((s, i))
        scores.sort(reverse=True)
        return [{**self.docs[i], "score": round(s, 2)} for s, i in scores[:top_k]]
