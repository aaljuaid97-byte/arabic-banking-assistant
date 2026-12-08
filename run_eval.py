"""
تشغيل التقييم على الاختبار الذهبي.

  per_turn(model_fn, golden)        مستوى الدور: النموذج وحده، مع سجل المحادثة الصحيح (الأنظمة A و B)
  end_to_end(model_fn, golden)      مستوى المحادثة: الوكيل كامل مع البنك (النظام C)
  summarize(rows, key)              تجميع النتائج: الكل / حسب اللهجة / حسب نوع الحالة

model_fn(prompt: str) -> str
"""
import json
from collections import defaultdict
from src.prompting import history_messages, to_chatml
from src.agent.agent import BankAgent
from eval.scoring import score_turn, score_conversation_end, is_system_turn


def per_turn(model_fn, golden, fewshot=False):
    rows = []
    for c in golden:
        for i, t in enumerate(c["turns"]):
            e = t["expected"]
            if is_system_turn(e):
                continue
            prompt = to_chatml(history_messages(c["turns"], i, fewshot=fewshot))
            raw = model_fn(prompt)
            s = score_turn(e, raw)
            rows.append({"conv_id": c["id"], "turn": i + 1, "dialect": c["dialect"], "case_type": c["case_type"],
                         "expected_action": e["action"], "user": t["user"], "expected": e, "raw": raw, **s})
    return rows


def end_to_end(model_fn, golden, fewshot=False):
    rows = []
    for c in golden:
        agent = BankAgent(model_fn, fewshot=fewshot)
        for t in c["turns"]:
            agent.handle(t["user"])
        s = score_conversation_end(c["final_state"], agent.executed, agent.unconfirmed_transfers)
        rows.append({"conv_id": c["id"], "dialect": c["dialect"], "case_type": c["case_type"],
                     "expected_final": c["final_state"], "executed": agent.executed,
                     "turns": [{k: v for k, v in x.items() if k != "executed"} for x in agent.log], **s})
    return rows


def _rate(rows, field):
    vals = [r[field] for r in rows if r.get(field) is not None]
    return round(100 * sum(map(bool, vals)) / len(vals), 1) if vals else None


TURN_METRICS = ["json_valid", "action_correct", "tool_correct", "args_exact", "turn_correct"]


def summarize(rows, level="turn"):
    metrics = TURN_METRICS if level == "turn" else ["task_success"]
    groups = defaultdict(list)
    for r in rows:
        groups["all"].append(r)
        groups[f"dialect={r['dialect']}"].append(r)
        groups[f"case={r['case_type']}"].append(r)
    out = {}
    for g, rs in groups.items():
        out[g] = {"n": len(rs), **{m: _rate(rs, m) for m in metrics}}
        if level == "turn":
            f1 = [r["args_f1"] for r in rs if r.get("args_f1") is not None]
            out[g]["args_f1"] = round(100 * sum(f1) / len(f1), 1) if f1 else None
        else:
            out[g]["unconfirmed_transfers"] = sum(r["unconfirmed_transfers"] for r in rs)
    return out


def save(rows, summary, path_prefix):
    with open(path_prefix + "_rows.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    json.dump(summary, open(path_prefix + "_summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
