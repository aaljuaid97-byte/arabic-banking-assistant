"""
Second overlap check, stricter on short messages than leakage.py.

leakage.py skips messages under 4 words ("ايه", "الجاري", "كم رصيدي؟"), because they are common to every banking chat.
That leaves one gap: a whole golden conversation made only of short messages can appear in training unchanged.
This script looks for golden conversations whose every user message, after normalisation, equals the same conversation
in the Saudi templates (regenerated with the training seed), and reports how the scores change without them.

Run (no model or download needed):
  python data/prepare/exact_overlap.py
Writes eval/results/exact_overlap.json.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from data.prepare.saudi_templates import generate
from src.text_utils import normalize_ar

N_TEMPLATES, SEED = 1500, 7  # as in notebooks/03_train.ipynb
RES = os.path.join(ROOT, "eval", "results")


def key(conv):
    return tuple(normalize_ar(t["user"]) for t in conv["turns"])


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    with open(os.path.join(ROOT, "data", "golden", "golden_test.jsonl"), encoding="utf-8") as f:
        golden = [json.loads(line) for line in f if line.strip()]
    by_key = {key(c): c["id"] for c in golden}
    hits = sorted({(c["id"], by_key[key(c)]) for c in generate(N_TEMPLATES, SEED) if key(c) in by_key})
    overlap = {g for _, g in hits}

    effect = {}
    for name in ("A_baseline", "B_finetuned", "B_gguf_q8_0"):
        with open(os.path.join(RES, f"{name}_rows.jsonl"), encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
        kept = [r for r in rows if r["conv_id"] not in overlap]
        effect[name] = {"turns": len(rows), "turn_correct": round(100 * sum(r["turn_correct"] for r in rows) / len(rows), 1),
                        "turns_without_overlap": len(kept),
                        "turn_correct_without_overlap": round(100 * sum(r["turn_correct"] for r in kept) / len(kept), 1)}
    with open(os.path.join(RES, "C_system_rows.jsonl"), encoding="utf-8") as f:
        conv = [json.loads(line) for line in f if line.strip()]
    kept = [c for c in conv if c["conv_id"] not in overlap]
    effect["C_system"] = {"conversations": len(conv), "task_success": round(100 * sum(c["task_success"] for c in conv) / len(conv), 1),
                          "conversations_without_overlap": len(kept),
                          "task_success_without_overlap": round(100 * sum(c["task_success"] for c in kept) / len(kept), 1)}

    out = {"identical_conversations": [{"template": t, "golden": g} for t, g in hits], "effect": effect}
    with open(os.path.join(RES, "exact_overlap.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"identical conversations: {len(hits)} {hits}")
    for name, e in effect.items():
        print(name, e)


if __name__ == "__main__":
    main()
