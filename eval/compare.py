"""
مقارنة الأنظمة على الاختبار الذهبي.

  - جدول: الكل / سعودي / فصحى / حسب نوع الحالة
  - عدّ التغيّرات (خطأ←صح، صح←خطأ) بين كل نظامين على نفس الأدوار
  - اختبار McNemar الدقيق (ثنائي الحدين) على الأدوار المختلفة فقط

تشغيل: python eval/compare.py
يقرأ eval/results/{A_baseline,B_finetuned,B_gguf_<quant>}_rows.jsonl (مستوى الدور) و C_system_rows.jsonl (مستوى المحادثة)
ويكتب eval/results/comparison.md و comparison.json
"""
import json, os, sys
from math import comb
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from eval.run_eval import summarize

RES = os.path.join(ROOT, "eval", "results")
TURN_SYSTEMS = [("A_baseline", "A: Qwen3-4B + prompt"), ("B_finetuned", "B: fine-tuned"),
                ("B_gguf_q4_k_m", "B (GGUF Q4_K_M)"), ("B_gguf_q5_k_m", "B (GGUF Q5_K_M)"), ("B_gguf_q8_0", "B (GGUF Q8_0)")]
METRICS = [("json_valid", "JSON صالح"), ("action_correct", "القرار"), ("tool_correct", "الأداة"),
           ("args_exact", "المعاملات (تام)"), ("args_f1", "المعاملات (F1)"), ("turn_correct", "الدور صحيح")]


def load(name):
    p = os.path.join(RES, f"{name}_rows.jsonl")
    return [json.loads(l) for l in open(p, encoding="utf-8")] if os.path.exists(p) else None


def mcnemar_exact(b, c):
    """b = صح←خطأ، c = خطأ←صح. p-value ثنائي الطرف."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def flips(rows_x, rows_y, key=("conv_id", "turn"), field="turn_correct"):
    x = {tuple(r[k] for k in key): bool(r[field]) for r in rows_x}
    y = {tuple(r[k] for k in key): bool(r[field]) for r in rows_y}
    common = x.keys() & y.keys()
    w2r = sum(1 for k in common if not x[k] and y[k])
    r2w = sum(1 for k in common if x[k] and not y[k])
    return {"n": len(common), "wrong_to_right": w2r, "right_to_wrong": r2w, "p_value": round(mcnemar_exact(r2w, w2r), 4)}


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows console defaults to cp1256, which has no "←"
    out, md = {"turn_level": {}, "conversation_level": None, "flips": {}}, []
    loaded = {k: load(k) for k, _ in TURN_SYSTEMS}
    groups = ["all", "dialect=saudi", "dialect=msa", "case=valid_call", "case=missing_args", "case=invalid_values",
              "case=transfer_confirm", "case=faq", "case=no_tool"]

    md.append("## مستوى الدور (كل نموذج يُعطى السجل الصحيح)\n")
    for g in groups:
        cols = [(lbl, summarize(rows)[g]) for (k, lbl), rows in zip(TURN_SYSTEMS, loaded.values()) if rows and g in summarize(rows)]
        if not cols:
            continue
        md.append(f"### {g} (n={cols[0][1]['n']})\n")
        md.append("| المقياس | " + " | ".join(l for l, _ in cols) + " |")
        md.append("|---|" + "---|" * len(cols))
        for m, ml in METRICS:
            md.append(f"| {ml} | " + " | ".join(str(s.get(m)) for _, s in cols) + " |")
        md.append("")
        out["turn_level"][g] = {l: s for l, s in cols}

    c_rows = load("C_system")
    if c_rows:
        s = summarize(c_rows, level="conversation")
        out["conversation_level"] = s
        md.append("## مستوى المحادثة (النظام الكامل C: النموذج المضبوط GGUF + الوكيل + البنك)\n")
        md.append("| المجموعة | n | نجاح المهمة % | تحويلات بلا تأكيد |\n|---|---|---|---|")
        for g in groups:
            if g in s:
                md.append(f"| {g} | {s[g]['n']} | {s[g]['task_success']} | {s[g]['unconfirmed_transfers']} |")
        md.append("")

    pairs = [("A_baseline", "B_finetuned")] + [("B_finetuned", k) for k, _ in TURN_SYSTEMS if k.startswith("B_gguf")]
    md.append("## التغيّرات بين الأنظمة (على نفس الأدوار)\n")
    md.append("| من ← إلى | الأدوار | خطأ←صح | صح←خطأ | McNemar p |\n|---|---|---|---|---|")
    for a, b in pairs:
        if loaded.get(a) and loaded.get(b):
            f = flips(loaded[a], loaded[b])
            out["flips"][f"{a}->{b}"] = f
            md.append(f"| {a} ← {b} | {f['n']} | {f['wrong_to_right']} | {f['right_to_wrong']} | {f['p_value']} |")

    os.makedirs(RES, exist_ok=True)
    open(os.path.join(RES, "comparison.md"), "w", encoding="utf-8").write("\n".join(md))
    json.dump(out, open(os.path.join(RES, "comparison.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n".join(md))


if __name__ == "__main__":
    main()
