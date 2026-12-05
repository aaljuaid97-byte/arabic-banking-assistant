"""
فحص التسرّب بين بيانات التدريب والاختبار الذهبي (شرط إلزامي في الإرشادات).
  - تطابق حرفي بعد التوحيد، أو تشابه تقريبي: Jaccard على 5-grams من الحروف >= 0.6
  - الرسائل القصيرة (أقل من 4 كلمات) مثل "ايه" و"نعم" و"السلام عليكم" لا تُعتبر تسرّباً:
    هي ردود عامة لا تكشف شيئاً عن الاختبار. نعدّها ونذكرها في التقرير بشفافية.
  - أي محادثة تدريب فيها رسالة طويلة مشابهة لرسالة في الاختبار الذهبي تُحذف كاملة.
"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from src.text_utils import normalize_ar

THRESHOLD, MIN_WORDS, N = 0.6, 4, 5


def grams(t: str) -> set:
    t = " " + normalize_ar(t) + " "
    return {t[i:i + N] for i in range(max(1, len(t) - N + 1))}


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def load_golden_messages(path=None):
    path = path or os.path.join(ROOT, "data", "golden", "golden_test.jsonl")
    msgs = [t["user"] for l in open(path, encoding="utf-8") for t in json.loads(l)["turns"]]
    return [(m, grams(m)) for m in msgs if len(m.split()) >= MIN_WORDS], {normalize_ar(m) for m in msgs if len(m.split()) < MIN_WORDS}


def check(convs: list, golden_path=None):
    """يرجع (المحادثات النظيفة، تقرير)."""
    long_gold, short_gold = load_golden_messages(golden_path)
    clean, dropped, short_overlap, max_sim = [], [], 0, 0.0
    for c in convs:
        bad = None
        for t in c["turns"]:
            u = t["user"]
            if len(u.split()) < MIN_WORDS:
                short_overlap += normalize_ar(u) in short_gold
                continue
            g = grams(u)
            for gm, gg in long_gold:
                s = jaccard(g, gg)
                max_sim = max(max_sim, s if s < THRESHOLD else max_sim)
                if s >= THRESHOLD:
                    bad = {"id": c["id"], "train": u, "golden": gm, "similarity": round(s, 3)}
                    break
            if bad: break
        (dropped if bad else clean).append(bad or c)
    report = {"checked": len(convs), "dropped": len(dropped), "kept": len(clean), "threshold": THRESHOLD,
              "method": f"char {N}-gram Jaccard on normalized text, messages >= {MIN_WORDS} words",
              "short_generic_overlaps": short_overlap, "max_similarity_kept": round(max_sim, 3),
              "dropped_examples": dropped[:50]}
    return clean, report


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data", "processed", "saudi_templates.jsonl")
    convs = [json.loads(l) for l in open(src, encoding="utf-8")]
    clean, rep = check(convs)
    print(json.dumps({k: v for k, v in rep.items() if k != "dropped_examples"}, ensure_ascii=False, indent=1))
    for d in rep["dropped_examples"][:10]:
        print(" DROP", d)
