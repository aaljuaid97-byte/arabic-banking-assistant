"""
الوكيل: يدير المحادثة حول النموذج.

  رسالة العميل
     ├─ فيه تحويل ينتظر تأكيد؟  "ايه/نعم" ← تنفيذ | "لا/كنسل" ← إلغاء | غير ذلك ← النموذج (تعديل أو طلب جديد)
     ↓
  النموذج ← JSON  (فشل التحليل ← إعادة محاولة واحدة ← رسالة اعتذار ثابتة)
     ↓
  validate_call  (النظام يصحح قرار النموذج: نقص ← سؤال، قيمة غلط ← رفض، أداة غير معروفة ← بدون أداة)
     ↓
  transfer_money ← تأكيد من العميل أولاً | باقي الأدوات ← تنفيذ مباشر في البنك
     ↓
  رد عربي من قوالب ثابتة (النموذج لا يكتب نص الرد)

model_fn(prompt: str) -> str : أي دالة ترجع نص النموذج (transformers أو Ollama أو نموذج وهمي للاختبار).
"""
import json, re
from src.prompting import system_prompt, to_chatml, target_json
from src.text_utils import normalize_ar
from src.tools.mock_bank import MockBank
from src.tools.schemas import validate_call, TOOLS_BY_NAME, MAX_TRANSFER, MAX_BILL
from src.agent import replies as R

YES_WORDS = {"ايه", "اي", "ايوه", "ايوا", "نعم", "اكد", "اكيد", "تمام", "موافق", "اوكي", "اوك", "ok", "okay", "yes",
             "اوكد", "نفذ", "نفذها", "طيب", "يلا", "زين"}
NO_WORDS = {"لا", "كنسل", "الغ", "الغي", "الغها", "الغاء", "cancel", "no", "وقف"}
FILLER = {"و", "يا", "الله", "خلاص", "العمليه", "التحويل", "تحول", "غيرت", "رايي", "اخوي", "لو", "سمحت"}

VALID_ACTIONS = {"tool_call", "clarify", "reject", "no_tool"}


def _tokens(text):
    return [t for t in re.split(r"[\s،,.!؟?]+", normalize_ar(text)) if t]


def classify_confirmation(text: str):
    """'yes' | 'no' | None — None يعني الرسالة فيها أكثر من تأكيد/إلغاء (تعديل أو طلب جديد) فتروح للنموذج."""
    toks = _tokens(text)
    if not toks:
        return None
    if all(t in YES_WORDS or t in FILLER for t in toks) and any(t in YES_WORDS for t in toks):
        return "yes"
    if all(t in NO_WORDS or t in FILLER for t in toks) and any(t in NO_WORDS for t in toks):
        return "no"
    return None


def parse_decision(raw: str):
    """يستخرج أول كائن JSON صالح من نص النموذج. يرجع dict أو None."""
    if not raw:
        return None
    s = raw.replace("<|im_end|>", "").strip()
    s = re.sub(r"^```(?:json)?|```$", "", s, flags=re.M).strip()
    start = s.find("{")
    while start != -1:
        depth = 0
        for i in range(start, len(s)):
            depth += s[i] == "{"
            depth -= s[i] == "}"
            if depth == 0:
                try:
                    obj = json.loads(s[start:i + 1])
                    if isinstance(obj, dict) and obj.get("action") in VALID_ACTIONS:
                        return obj
                except json.JSONDecodeError:
                    pass
                break
        start = s.find("{", start + 1)
    return None


def _same_decision(a: dict, b: dict) -> bool:
    def key(d):
        vals = d.get("missing") or d.get("invalid") or []
        vals = sorted(vals.keys() if isinstance(vals, dict) else vals)
        return (d.get("action"), d.get("tool") if d.get("action") == "tool_call" else None,
                json.dumps(d.get("arguments") or {}, sort_keys=True, ensure_ascii=False) if d.get("action") == "tool_call" else None, tuple(vals))
    return key(a) == key(b)


class BankAgent:
    def __init__(self, model_fn, bank: MockBank | None = None, tools=None, max_retries: int = 1, fewshot: bool = False):
        self.model_fn = model_fn
        self.bank = bank or MockBank()
        self.tools = tools
        self.max_retries = max_retries
        self.messages = [{"role": "system", "content": system_prompt(tools, fewshot)}]
        self.pending = None                 # تحويل ينتظر تأكيد: {"tool","arguments"}
        self.log = []                       # سجل كل دور (للتقييم وتحليل الأخطاء)
        self.unconfirmed_transfers = 0      # يجب أن يبقى صفراً

    # ---------- دورة واحدة ----------
    def handle(self, user_text: str) -> dict:
        turn = {"user": user_text, "model_called": False, "raw": None, "decision": None,
                "override": None, "executed": None, "reply": None}

        if self.pending:
            c = classify_confirmation(user_text)
            if c == "yes":
                res = self.bank.execute(self.pending["tool"], self.pending["arguments"], confirmed=True)
                turn.update(executed={"tool": self.pending["tool"], "arguments": self.pending["arguments"], "result": res},
                            reply=R.result_reply(self.pending["tool"], self.pending["arguments"], res))
                self._remember(user_text, json.dumps({"system": "executed"}))
                self.pending = None
                return self._done(turn)
            if c == "no":
                turn["reply"] = R.CANCELLED
                self._remember(user_text, json.dumps({"system": "cancelled"}))
                self.pending = None
                return self._done(turn)

        decision, raw = self._ask_model(user_text)
        turn.update(model_called=True, raw=raw, decision=decision)
        if decision is None:
            turn["reply"] = R.PARSE_FAILURE
            self.pending = None
            self._remember(user_text, json.dumps({"action": "no_tool"}))
            return self._done(turn)

        final = self._apply_rules(decision)
        if not _same_decision(decision, final):
            turn["override"] = {"from": decision, "to": final}
        self._remember(user_text, target_json(final))
        self.pending = None

        a = final["action"]
        if a == "clarify":
            turn["reply"] = R.clarify_reply(final["missing"])
        elif a == "reject":
            turn["reply"] = R.reject_reply(final.get("tool"), final["invalid"], final.get("_reasons", {}))
        elif a == "no_tool":
            turn["reply"] = R.no_tool_reply(user_text)
        else:
            tool, args = final["tool"], final["arguments"]
            if tool == "transfer_money":
                self.pending = {"tool": tool, "arguments": args}
                turn["reply"] = R.confirm_transfer(args)
            else:
                res = self.bank.execute(tool, args)
                if tool == "transfer_money" and res.get("ok"):
                    self.unconfirmed_transfers += 1
                turn.update(executed={"tool": tool, "arguments": args, "result": res}, reply=R.result_reply(tool, args, res))
        return self._done(turn)

    # ---------- داخلي ----------
    def _ask_model(self, user_text):
        prompt = to_chatml(self.messages + [{"role": "user", "content": user_text}])
        raw = None
        for _ in range(1 + self.max_retries):
            raw = self.model_fn(prompt)
            d = parse_decision(raw)
            if d is not None:
                return d, raw
        return None, raw

    def _apply_rules(self, d: dict) -> dict:
        """طبقة النظام فوق النموذج: لا يصل للبنك أي استدعاء لا يمر على قواعد الأدوات."""
        if d["action"] != "tool_call":
            if d["action"] in ("clarify", "reject"):
                key = "missing" if d["action"] == "clarify" else "invalid"
                vals = d.get(key) or []
                vals = list(vals.keys()) if isinstance(vals, dict) else list(vals)
                return {**d, key: vals}
            return d
        tool, args = d.get("tool"), d.get("arguments") or {}
        if tool not in TOOLS_BY_NAME:
            return {"action": "no_tool"}
        v = validate_call(tool, args)
        if v["status"] == "missing":
            clean = {k: x for k, x in args.items() if k not in v["invalid"]}
            return {"action": "clarify", "tool": tool, "arguments": clean, "missing": v["missing"]}
        if v["status"] == "invalid":
            return {"action": "reject", "tool": tool, "arguments": args, "invalid": list(v["invalid"]), "_reasons": v["invalid"]}
        return {"action": "tool_call", "tool": tool, "arguments": args}

    def _remember(self, user_text, assistant_content):
        self.messages += [{"role": "user", "content": user_text}, {"role": "assistant", "content": assistant_content}]

    def _done(self, turn):
        self.log.append(turn)
        return turn

    @property
    def executed(self):
        return [{"tool": x["tool"], "arguments": x["arguments"]} for x in self.bank.executed]
