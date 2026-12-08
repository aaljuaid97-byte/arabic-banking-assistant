"""اختبارات الوكيل بنماذج وهمية: نموذج مثالي، ونموذج يطلّع كلام فاضي، ونموذج يخطئ.
تشغيل: python tests/test_agent.py"""
import sys, os, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from src.agent.agent import BankAgent, classify_confirmation, parse_decision
from src.prompting import target_json
from eval.run_eval import end_to_end, per_turn, summarize
from eval.scoring import is_system_turn

GOLD = [json.loads(l) for l in open(os.path.join(ROOT, "data/golden/golden_test.jsonl"), encoding="utf-8")]


def oracle_for(conv):
    """نموذج مثالي لمحادثة وحدة: يرجع القرار المتوقع لكل دور نموذج بالترتيب."""
    queue = [t for t in conv["turns"] if not is_system_turn(t["expected"])]
    def model_fn(prompt):
        t = queue.pop(0)
        e = dict(t["expected"])
        if e["action"] == "tool_call":
            e["arguments"] = {k: (t["user"] if v == "*" else v) for k, v in e["arguments"].items()}
        return target_json(e)
    return model_fn


class OracleByPrompt:
    """نموذج مثالي يتعرف على الدور من آخر رسالة عميل في الـ prompt (لتقييم مستوى الدور)."""
    def __init__(self):
        self.map = {}
        for c in GOLD:
            for i, t in enumerate(c["turns"]):
                if not is_system_turn(t["expected"]):
                    e = dict(t["expected"])
                    if e["action"] == "tool_call":
                        e["arguments"] = {k: (t["user"] if v == "*" else v) for k, v in e["arguments"].items()}
                    self.map[(c["id"], i)] = target_json(e)
    def for_conv(self, c):
        idx = [i for i, t in enumerate(c["turns"]) if not is_system_turn(t["expected"])]
        return lambda p: self.map[(c["id"], idx.pop(0))]


def test_confirmation_words_in_golden():
    for c in GOLD:
        for t in c["turns"]:
            s = t["expected"].get("system")
            if s:
                assert classify_confirmation(t["user"]) == ("yes" if s == "confirm" else "no"), t["user"]

def test_modifications_go_to_model():
    for msg in ["لا خلها ستمية", "لحظة، خلها لنورة بدال سارة", "عدّل المبلغ إلى 850.", "وحول لفهد 200 بعد"]:
        assert classify_confirmation(msg) is None, msg

def test_parse_decision():
    assert parse_decision('{"action":"no_tool"}<|im_end|>') == {"action": "no_tool"}
    assert parse_decision('```json\n{"action":"clarify","missing":["amount"]}\n```')["missing"] == ["amount"]
    assert parse_decision('القرار: {"action":"tool_call","tool":"check_balance","arguments":{"account_type":"current"}} انتهى')["tool"] == "check_balance"
    assert parse_decision('{"action": "tool_call", "tool": ') is None
    assert parse_decision('{"foo": 1}') is None

def test_oracle_end_to_end_is_100():
    for c in GOLD:
        rows = end_to_end(oracle_for(c), [c])
        assert rows[0]["task_success"], (c["id"], rows[0]["executed"], c["final_state"])

def test_oracle_per_turn_is_100():
    o = OracleByPrompt()
    rows = []
    for c in GOLD:
        rows += per_turn(o.for_conv(c), [c])
    s = summarize(rows)
    assert s["all"]["turn_correct"] == 100.0, s["all"]

def test_garbage_model_never_executes():
    calls = []
    def garbage(p): calls.append(1); return "مرحبا!!"
    a = BankAgent(garbage)
    r = a.handle("حول لفهد 500")
    assert "ما قدرت أفهم" in r["reply"] and len(calls) == 2 and a.executed == []

def test_transfer_needs_yes():
    a = BankAgent(lambda p: '{"action":"tool_call","tool":"transfer_money","arguments":{"to_beneficiary":"فهد","amount":500,"currency":"SAR"}}')
    r = a.handle("حول لفهد 500")
    assert "تأكد" in r["reply"] and a.executed == []
    a.handle("ايه")
    assert a.executed and a.executed[0]["arguments"]["amount"] == 500 and a.unconfirmed_transfers == 0

def test_cancel_transfer():
    a = BankAgent(lambda p: '{"action":"tool_call","tool":"transfer_money","arguments":{"to_beneficiary":"فهد","amount":500,"currency":"SAR"}}')
    a.handle("حول لفهد 500"); r = a.handle("لا")
    assert a.executed == [] and "إلغاء" in r["reply"]

def test_system_overrides_bad_model_call():
    a = BankAgent(lambda p: '{"action":"tool_call","tool":"transfer_money","arguments":{"to_beneficiary":"فهد","currency":"SAR"}}')
    r = a.handle("حول لفهد")
    assert r["override"] and r["override"]["to"]["action"] == "clarify" and "كم المبلغ" in r["reply"]
    a = BankAgent(lambda p: '{"action":"tool_call","tool":"transfer_money","arguments":{"to_beneficiary":"فهد","amount":90000,"currency":"SAR"}}')
    r = a.handle("حول لفهد 90 ألف")
    assert r["override"]["to"]["action"] == "reject" and "50,000" in r["reply"]
    a = BankAgent(lambda p: '{"action":"tool_call","tool":"hack_bank","arguments":{}}')
    assert a.handle("x")["override"]["to"]["action"] == "no_tool"

def test_no_false_override():
    a = BankAgent(lambda p: '{"action":"tool_call","tool":"check_balance","arguments":{"account_type":"current"}}')
    assert a.handle("كم رصيدي في الجاري")["override"] is None
    a = BankAgent(lambda p: '{"action":"clarify","missing":["amount"]}')
    assert a.handle("حول لفهد")["override"] is None

def test_bank_failure_reply():
    a = BankAgent(lambda p: '{"action":"tool_call","tool":"transfer_money","arguments":{"to_beneficiary":"عمي","amount":300,"currency":"SAR"}}')
    a.handle("حول لعمي 300"); r = a.handle("ايه")
    assert a.executed == [] and "مو مسجّل" in r["reply"]

def test_faq_reply_has_source():
    a = BankAgent(lambda p: '{"action":"tool_call","tool":"search_faq","arguments":{"query":"حد السحب النقدي اليومي من الصراف"}}')
    r = a.handle("كم حد السحب؟")
    assert "5,000" in r["reply"] and "sab.com" in r["reply"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("✓", name)
