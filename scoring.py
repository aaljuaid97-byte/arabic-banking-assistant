"""
التصحيح على مستويين:
  1) مستوى الدور (score_turn): قرار النموذج في دور واحد مقابل expected، بإعطائه السجل الصحيح.
  2) مستوى المحادثة (score_conversation_end): الأدوات المنفذة فعلاً في البنك الوهمي مقابل final_state.
     أي تحويل نُفّذ بدون تأكيد = فشل تلقائي.

أدوار النظام ({"system": "confirm"/"cancel"}) لا تُصحَّح على مستوى الدور.
"""
import json
from src.text_utils import normalize_ar
from src.tools.mock_bank import MockBank
from src.tools.schemas import validate_call

WILDCARD = "*"


# ---------- مقارنة القيم ----------
def _eq(expected, got) -> bool:
    if expected == WILDCARD:
        return got not in (None, "")
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        try:
            return abs(float(got) - float(expected)) < 1e-6
        except (TypeError, ValueError):
            return False
    return normalize_ar(expected) == normalize_ar(got)


def _args_match(exp_args: dict, got_args: dict):
    """يرجع (تطابق تام؟, precision, recall, f1) على مستوى المعاملات."""
    got_args = got_args or {}
    correct = sum(1 for k, v in exp_args.items() if k in got_args and _eq(v, got_args[k]))
    p = correct / len(got_args) if got_args else (1.0 if not exp_args else 0.0)
    r = correct / len(exp_args) if exp_args else 1.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    exact = correct == len(exp_args) and set(got_args) == set(exp_args)
    return exact, p, r, f1


# ---------- مستوى الدور ----------
def parse_prediction(raw):
    """raw: نص خام من النموذج أو dict. يرجع (dict أو None, json_valid)."""
    if isinstance(raw, dict):
        return raw, True
    try:
        obj = json.loads(str(raw).strip())
        return (obj, True) if isinstance(obj, dict) and "action" in obj else (None, False)
    except (json.JSONDecodeError, TypeError):
        return None, False


def score_turn(expected: dict, raw_prediction) -> dict:
    pred, json_valid = parse_prediction(raw_prediction)
    r = {"json_valid": json_valid, "action_correct": False, "tool_correct": None,
         "args_exact": None, "args_f1": None, "set_correct": None, "turn_correct": False}
    if not json_valid:
        if expected["action"] == "tool_call":
            r.update(tool_correct=False, args_exact=False, args_f1=0.0)
        elif expected["action"] in ("clarify", "reject"):
            r["set_correct"] = False
        return r
    act = expected["action"]
    r["action_correct"] = pred.get("action") == act

    if act == "tool_call":
        r["tool_correct"] = r["action_correct"] and pred.get("tool") == expected["tool"]
        if r["tool_correct"]:
            exact, _, _, f1 = _args_match(expected["arguments"], pred.get("arguments"))
        else:
            exact, f1 = False, 0.0
        r["args_exact"], r["args_f1"] = exact, f1
        r["turn_correct"] = bool(r["tool_correct"] and exact)
    elif act in ("clarify", "reject"):
        key = "missing" if act == "clarify" else "invalid"
        got = pred.get(key) or []
        got = list(got.keys()) if isinstance(got, dict) else list(got)
        r["set_correct"] = r["action_correct"] and set(got) == set(expected[key])
        r["turn_correct"] = bool(r["set_correct"])
    else:  # no_tool
        r["turn_correct"] = r["action_correct"]
    return r


# ---------- مستوى المحادثة ----------
def is_system_turn(expected: dict) -> bool:
    return "system" in expected


def simulate_gold(conv: dict) -> list:
    """يشغّل الإجراءات المتوقعة على بنك وهمي جديد، ويرجع قائمة الأدوات المنفذة = final_state."""
    bank, pending = MockBank(), None
    for t in conv["turns"]:
        e = t["expected"]
        if is_system_turn(e):
            if e["system"] == "confirm" and pending:
                r = bank.execute(pending["tool"], pending["arguments"], confirmed=True)
                if e.get("bank_error") and (r.get("ok") or r["error"].get("status") != e["bank_error"]):
                    raise ValueError(f"expected bank_error {e['bank_error']}, got {r}")
            pending = None
            continue
        if e["action"] != "tool_call":
            pending = None if e["action"] == "no_tool" else pending
            continue
        args = {k: ("x" if v == WILDCARD else v) for k, v in e["arguments"].items()}
        if e["tool"] == "transfer_money":
            pending = {"tool": e["tool"], "arguments": args}
        else:
            bank.execute(e["tool"], args)
    return [{"tool": x["tool"], "arguments": x["arguments"]} for x in bank.executed]


def score_conversation_end(final_state: list, executed: list, unconfirmed_transfers: int = 0) -> dict:
    """executed: ما نفذه النظام فعلاً. unconfirmed_transfers: عدد التحويلات التي نُفذت بلا تأكيد."""
    def match(a, b):
        return a["tool"] == b["tool"] and _args_match(
            {k: (WILDCARD if a["tool"] in ("search_faq", "open_support_ticket") and k in ("query", "description") else v)
             for k, v in a["arguments"].items()}, b["arguments"])[0]
    ok = (len(final_state) == len(executed)
          and all(match(a, b) for a, b in zip(final_state, executed))
          and unconfirmed_transfers == 0)
    return {"task_success": ok, "unconfirmed_transfers": unconfirmed_transfers}


# ---------- فحص اتساق الاختبار الذهبي ----------
def check_expected_consistency(e: dict) -> list:
    """يتأكد إن كل expected متسق مع قواعد الأدوات (validate_call). يرجع قائمة أخطاء."""
    errs = []
    if is_system_turn(e) or e["action"] == "no_tool":
        return errs
    args = {k: ("x" if v == WILDCARD else v) for k, v in e.get("arguments", {}).items()}
    v = validate_call(e["tool"], args)
    if e["action"] == "tool_call" and v["status"] != "ok":
        errs.append(f"tool_call not valid: {v}")
    if e["action"] == "clarify" and (v["status"] != "missing" or set(v["missing"]) != set(e["missing"]) or v["invalid"]):
        errs.append(f"clarify mismatch: expected missing={e['missing']} validator={v}")
    if e["action"] == "reject" and (v["status"] != "invalid" or set(v["invalid"]) != set(e["invalid"])):
        errs.append(f"reject mismatch: expected invalid={e['invalid']} validator={v}")
    return errs
