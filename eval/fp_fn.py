"""
False positives and false negatives for the decision "execute a tool or not", per system, on the golden test.

The output is JSON, not a yes/no label, so we reduce each model turn to one binary question:
did the model decide to call a tool?
  FP: the model called a tool where the golden answer was clarify, reject or no_tool
      (it acted when it should have asked, refused or done nothing).
  FN: the golden answer was a tool call and the model did something else
      (it asked, refused or did nothing when it should have acted).
Invalid JSON counts as "no tool call".

Run (no model needed, it reads the saved rows):
  python eval/fp_fn.py
Writes eval/results/fp_fn.json and eval/results/fp_fn.md.
"""
import json, os, sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "eval", "results")
SYSTEMS = [
    ("A_baseline", "A: base + prompt"),
    ("B_finetuned", "B: fine-tuned"),
    ("B_gguf_q4_k_m", "B as GGUF Q4_K_M"),
    ("B_gguf_q5_k_m", "B as GGUF Q5_K_M"),
    ("B_gguf_q8_0", "B as GGUF Q8_0 (demo)"),
]
MAX_EXAMPLES = 3


def predicted_action(row):
    try:
        return json.loads(row["raw"]).get("action")
    except (json.JSONDecodeError, AttributeError, TypeError):
        return None


def load(name):
    with open(os.path.join(RES, f"{name}_rows.jsonl"), encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def count(rows):
    fp, fn, tp, tn = [], [], 0, 0
    for r in rows:
        exp_call = r["expected_action"] == "tool_call"
        got_call = predicted_action(r) == "tool_call"
        if got_call and not exp_call:
            fp.append(r)
        elif exp_call and not got_call:
            fn.append(r)
        elif got_call:
            tp += 1
        else:
            tn += 1
    return fp, fn, tp, tn


def example(r):
    return {"conv_id": r["conv_id"], "turn": r["turn"], "user": r["user"],
            "expected": r["expected"], "raw": r["raw"]}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    out, lines = {}, ["| System | Turns | FP | FN | TP | TN |", "|---|---|---|---|---|---|"]
    for name, label in SYSTEMS:
        rows = load(name)
        fp, fn, tp, tn = count(rows)
        out[name] = {
            "label": label, "turns": len(rows), "fp": len(fp), "fn": len(fn), "tp": tp, "tn": tn,
            "fp_by_expected": dict(Counter(r["expected_action"] for r in fp)),
            "fn_by_predicted": dict(Counter(str(predicted_action(r)) for r in fn)),
            "fp_examples": [example(r) for r in fp[:MAX_EXAMPLES]],
            "fn_examples": [example(r) for r in fn[:MAX_EXAMPLES]],
        }
        lines.append(f"| {label} | {len(rows)} | {len(fp)} | {len(fn)} | {tp} | {tn} |")
    with open(os.path.join(RES, "fp_fn.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    md = ["# False positives and false negatives (tool call or not)", "",
          "FP: called a tool when the golden answer was clarify, reject or no_tool. "
          "FN: did not call a tool when the golden answer was a tool call. "
          "Golden test, per turn, model turns only.", ""] + lines + [""]
    for name, label in SYSTEMS:
        o = out[name]
        md.append(f"## {label}")
        md.append(f"FP by golden action: {o['fp_by_expected'] or '-'}; FN by predicted action: {o['fn_by_predicted'] or '-'}")
        for kind in ("fp", "fn"):
            for e in o[f"{kind}_examples"]:
                md.append(f"- {kind.upper()} {e['conv_id']} turn {e['turn']}: «{e['user']}» → `{e['raw']}`")
        md.append("")
    with open(os.path.join(RES, "fp_fn.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
