"""
يجمع المصادر الثلاثة ← فحص تسرّب ← تقسيم train/val ← أمثلة (prompt, completion) جاهزة للتدريب.
يشترط وجود الاختبار الذهبي (data/golden/golden_test.jsonl) لأن فحص التسرّب يقارن به.

تشغيل: python data/prepare/build_training_set.py
المخرجات (data/processed/):
  train.jsonl / val.jsonl      أمثلة {"prompt","completion","source","dialect","case_type","conv_id"}
  leakage_report.json          نتيجة فحص التسرّب
  stats.json                   أحجام وتوزيعات (للـ Dataset Card)
"""
import json, os, random, sys
from collections import Counter
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from data.prepare.leakage import check
from src.prompting import model_turn_examples

P = os.path.join(ROOT, "data", "processed")
SOURCES = {"saudi_templates": "saudi_templates.jsonl", "arabic_function_calling": "afc.jsonl", "arbanking77": "arbanking.jsonl"}
VAL_SHARE, SEED = 0.10, 42


def load(name):
    path = os.path.join(P, name)
    if not os.path.exists(path):
        sys.exit(f"❌ missing {path} — run the previous step first")
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def main():
    if not os.path.exists(os.path.join(ROOT, "data", "golden", "golden_test.jsonl")):
        sys.exit("❌ golden test not found — commit it before building training data")
    convs = []
    for src, fn in SOURCES.items():
        convs += load(fn)
    clean, rep = check(convs)
    json.dump(rep, open(os.path.join(P, "leakage_report.json"), "w"), ensure_ascii=False, indent=1)

    rnd = random.Random(SEED)
    rnd.shuffle(clean)
    # التقسيم على مستوى المحادثة (ما تنقسم محادثة بين train و val)
    n_val = int(len(clean) * VAL_SHARE)
    splits = {"val": clean[:n_val], "train": clean[n_val:]}
    stats = {"conversations_before_leakage_check": len(convs), "dropped_by_leakage_check": rep["dropped"]}
    for name, cs in splits.items():
        rows = []
        for c in cs:
            for ex in model_turn_examples(c, c.get("tools")):
                rows.append({**ex, "source": c["source"], "dialect": c["dialect"], "case_type": c["case_type"], "conv_id": c["id"]})
        rnd.shuffle(rows)
        with open(os.path.join(P, f"{name}.jsonl"), "w", encoding="utf-8") as f:
            for r in rows: f.write(json.dumps(r, ensure_ascii=False) + "\n")
        stats[name] = {"conversations": len(cs), "examples": len(rows),
                       "by_source": dict(Counter(r["source"] for r in rows)),
                       "by_dialect": dict(Counter(r["dialect"] for r in rows)),
                       "by_action": dict(Counter(json.loads(r["completion"].replace("<|im_end|>", ""))["action"] for r in rows)),
                       "max_prompt_chars": max(len(r["prompt"]) for r in rows)}
    json.dump(stats, open(os.path.join(P, "stats.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(stats, ensure_ascii=False, indent=1))
    print(f"\nleakage: dropped {rep['dropped']} of {rep['checked']} conversations (threshold {rep['threshold']})")


if __name__ == "__main__":
    main()
