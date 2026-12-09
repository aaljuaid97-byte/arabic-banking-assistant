"""
مصدر واحد لبناء الـ prompt — يُستخدم في التدريب والتقييم والتشغيل (Ollama raw) بنفس الشكل حرفياً.

صيغة إخراج النموذج (القرار فقط؛ نص الرد للعميل يكتبه النظام من قوالب):
  {"action":"tool_call","tool":"<name>","arguments":{...}}
  {"action":"clarify","missing":["<arg>", ...]}
  {"action":"reject","invalid":["<arg>", ...]}
  {"action":"no_tool"}
"""
import json
from src.tools.schemas import TOOLS

SYSTEM_TEMPLATE = """You are the decision module of an Arabic banking assistant. The customer writes in Modern Standard Arabic or Saudi dialect.
Read the conversation and output ONE JSON object and nothing else:
{{"action":"tool_call","tool":"<name>","arguments":{{...}}}}  - all required arguments are known and valid
{{"action":"clarify","missing":["<arg>"]}}  - a required argument is missing; list every missing one
{{"action":"reject","invalid":["<arg>"]}}  - a given value breaks a tool rule (wrong enum, out of range, bad format)
{{"action":"no_tool"}}  - greeting, thanks, chit-chat, out-of-scope, or a request you must refuse

Rules:
- Use only the tools and arguments listed below. Never invent arguments.
- If the transfer currency is not stated, currency is "SAR".
- "price of X" / "how much is X" means from_currency=X, to_currency="SAR" unless another target is stated.
- Never assume account_type or period; ask for them.
- Questions about fees, limits, procedures, cards, the app or ATMs go to search_faq with a self-contained query.
- A problem with a published fix (ATM debited without cash, captured card, forgotten password) goes to search_faq; a problem that needs staff follow-up (double charge, transfer not received, unknown transaction) goes to open_support_ticket; a card at risk goes to block_card.
- Use earlier turns: a follow-up may complete or change an earlier request.

Tools:
{tools}"""


def render_tool(t: dict) -> str:
    props, req = t["parameters"]["properties"], set(t["parameters"].get("required", []))
    parts = []
    for k, p in props.items():
        s = f"{k}{'' if k in req else '?'}:{p.get('type', 'string')}"
        if "enum" in p:
            s += "=" + "|".join(map(str, p["enum"]))
        if "description" in p:
            s += f" ({p['description']})"
        parts.append(s)
    return f"- {t['name']}({', '.join(parts)}): {t['description']}"


FEWSHOT = [
    ("طمني على رصيد التوفير", {"action": "tool_call", "tool": "check_balance", "arguments": {"account_type": "savings"}}),
    ("حول لصالح", {"action": "clarify", "missing": ["amount"]}),
    ("سدد فاتورة الكهربا رقم 55 بمية", {"action": "reject", "invalid": ["bill_number"]}),
    ("وش رسوم البطاقة الائتمانية السنوية؟", {"action": "tool_call", "tool": "search_faq", "arguments": {"query": "رسوم البطاقة الائتمانية السنوية"}}),
    ("وش رايك في مباراة الهلال؟", {"action": "no_tool"}),
]


def system_prompt(tools=None, fewshot: bool = False) -> str:
    """fewshot=True لخط الأساس فقط (النموذج الأصلي + prompt قوي). النموذج المضبوط يتدرب ويُشغَّل بدونها."""
    s = SYSTEM_TEMPLATE.format(tools="\n".join(render_tool(t) for t in (tools or TOOLS)))
    if fewshot:
        s += "\n\nExamples (customer message -> output):\n" + "\n".join(
            f"{u} -> {json.dumps(o, ensure_ascii=False)}" for u, o in FEWSHOT)
    return s


def target_json(expected: dict) -> str:
    """القرار كما يجب أن يكتبه النموذج (بدون الحقول المساعدة للتحقق)."""
    a = expected["action"]
    if a == "tool_call":
        out = {"action": a, "tool": expected["tool"], "arguments": expected["arguments"]}
    elif a == "clarify":
        out = {"action": a, "missing": expected["missing"]}
    elif a == "reject":
        out = {"action": a, "invalid": expected["invalid"]}
    else:
        out = {"action": "no_tool"}
    return json.dumps(out, ensure_ascii=False)


def history_messages(turns: list, upto: int, tools=None, filled_args: dict | None = None, fewshot: bool = False) -> list:
    """رسائل المحادثة حتى الدور upto (غير شامل ردّه). أدوار النظام تظهر كرسالة مساعد ثابتة."""
    msgs = [{"role": "system", "content": system_prompt(tools, fewshot)}]
    for i, t in enumerate(turns[: upto + 1]):
        msgs.append({"role": "user", "content": t["user"]})
        if i == upto:
            break
        e = t["expected"]
        if "system" in e:
            msgs.append({"role": "assistant", "content": json.dumps({"system": "executed" if e["system"] == "confirm" else "cancelled"})})
        else:
            msgs.append({"role": "assistant", "content": target_json(fill_wildcards(e, {"query": t["user"], "description": t["user"]}))})
    return msgs


def fill_wildcards(e: dict, filled: dict | None = None) -> dict:
    """في السجل لا نضع "*" — نضع نصاً حقيقياً (نص العميل نفسه للحقول الحرة)."""
    if e.get("action") != "tool_call":
        return e
    args = {k: ((filled or {}).get(k, "طلب العميل") if v == "*" else v) for k, v in e["arguments"].items()}
    return {**e, "arguments": args}


def to_chatml(messages: list, add_generation_prompt: bool = True) -> str:
    """قالب ChatML الذي يستخدمه Qwen3 — نبنيه بأنفسنا ليتطابق التدريب والتشغيل حرفياً."""
    s = "".join(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in messages)
    return s + ("<|im_start|>assistant\n" if add_generation_prompt else "")


def model_turn_examples(conv: dict, tools=None):
    """يحوّل محادثة إلى أمثلة (prompt, completion) — مثال لكل دور يقرر فيه النموذج."""
    out = []
    for i, t in enumerate(conv["turns"]):
        e = t["expected"]
        if "system" in e:
            continue
        msgs = history_messages(conv["turns"], i, tools, filled_args={"query": t["user"], "description": t["user"]})
        target = fill_wildcards(e, {"query": t["user"], "description": t["user"]})
        out.append({"prompt": to_chatml(msgs), "completion": target_json(target) + "<|im_end|>"})
    return out
