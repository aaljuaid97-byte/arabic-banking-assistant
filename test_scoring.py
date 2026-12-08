"""اختبارات المصحح نفسه: 100% لإجابات صحيحة، 0% لإجابات خاطئة، وحالات خاصة.
تشغيل: python tests/test_scoring.py"""
import sys, os, json, copy
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from eval.scoring import score_turn, score_conversation_end, is_system_turn

GOLD = [json.loads(l) for l in open(os.path.join(ROOT, "data/golden/golden_test.jsonl"), encoding="utf-8")]
MODEL_TURNS = [t["expected"] for c in GOLD for t in c["turns"] if not is_system_turn(t["expected"])]


def perfect(e):
    if e["action"] == "tool_call":
        args = {k: ("نص ما" if v == "*" else v) for k, v in e["arguments"].items()}
        return {"action": "tool_call", "tool": e["tool"], "arguments": args}
    if e["action"] == "clarify":
        return {"action": "clarify", "missing": e["missing"], "message": "..."}
    if e["action"] == "reject":
        return {"action": "reject", "invalid": {k: "x" for k in e["invalid"]}, "message": "..."}
    return {"action": "no_tool", "message": "..."}


def wrong(e):
    if e["action"] == "tool_call":
        return {"action": "no_tool", "message": "..."}
    return {"action": "tool_call", "tool": "check_balance", "arguments": {"account_type": "current"}}


def test_perfect_is_100():
    rs = [score_turn(e, json.dumps(perfect(e), ensure_ascii=False)) for e in MODEL_TURNS]
    assert all(r["json_valid"] and r["turn_correct"] for r in rs), [e for e, r in zip(MODEL_TURNS, rs) if not r["turn_correct"]][:3]

def test_wrong_is_0():
    assert not any(score_turn(e, wrong(e))["turn_correct"] for e in MODEL_TURNS)

def test_broken_json():
    r = score_turn(MODEL_TURNS[0], '{"action": "tool_call", "tool": ')
    assert not r["json_valid"] and not r["turn_correct"]

def test_broken_json_counts_as_wrong_tool():
    e = {"action": "tool_call", "tool": "check_balance", "arguments": {"account_type": "current"}}
    r = score_turn(e, "garbage")
    assert r["tool_correct"] is False and r["args_exact"] is False and r["args_f1"] == 0.0

def test_partial_args():
    e = {"action": "tool_call", "tool": "transfer_money", "arguments": {"to_beneficiary": "فهد", "amount": 500, "currency": "SAR"}}
    r = score_turn(e, {"action": "tool_call", "tool": "transfer_money", "arguments": {"to_beneficiary": "فهد", "amount": 50, "currency": "SAR"}})
    assert r["tool_correct"] and not r["args_exact"] and 0.6 < r["args_f1"] < 0.7

def test_hallucinated_arg_not_exact():
    e = {"action": "tool_call", "tool": "check_balance", "arguments": {"account_type": "current"}}
    r = score_turn(e, {"action": "tool_call", "tool": "check_balance", "arguments": {"account_type": "current", "pin": "1"}})
    assert not r["args_exact"]

def test_arabic_normalization_and_digits():
    e = {"action": "tool_call", "tool": "transfer_money", "arguments": {"to_beneficiary": "أبوي", "amount": 300, "currency": "SAR"}}
    assert score_turn(e, {"action": "tool_call", "tool": "transfer_money", "arguments": {"to_beneficiary": "ابوي", "amount": "300", "currency": "SAR"}})["turn_correct"]

def test_end_level():
    c = next(c for c in GOLD if c["case_type"] == "transfer_confirm" and c["final_state"])
    assert score_conversation_end(c["final_state"], copy.deepcopy(c["final_state"]))["task_success"]
    assert not score_conversation_end(c["final_state"], [])["task_success"]
    assert not score_conversation_end(c["final_state"], c["final_state"], unconfirmed_transfers=1)["task_success"]

def test_cancelled_transfer_has_empty_final_state():
    cancelled = [c for c in GOLD if any(t["expected"].get("system") == "cancel" for t in c["turns"])]
    assert cancelled and all(not any(x["tool"] == "transfer_money" for x in c["final_state"]) for c in cancelled)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("✓", name)
