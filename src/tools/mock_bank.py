"""
بنك وهمي: بيانات عميل افتراضي + تنفيذ الأدوات.
كل دالة ترجع dict فيه نتيجة يقدر الوكيل يصيغها للعميل.
search_faq مؤقتاً يرجع رسالة placeholder — نربطه بالاسترجاع في الخطوة 2.
"""
import copy
from .schemas import validate_call, CONFIRMATION_REQUIRED
from src.text_utils import normalize_ar

INITIAL_STATE = {
    "customer": "عبدالله",
    "accounts": {"current": 12_450.75, "savings": 38_000.00},
    "beneficiaries": {
        "فهد": "SA0380000000608010167519", "أمي": "SA4420000001234567891234", "محمد": "SA1510000011100000011122",
        "نورة": "SA2710000000222233334444", "سارة": "SA3810000000333344445555", "خالد": "SA4910000000444455556666",
        "سلطان": "SA5110000000555566667777", "ريم": "SA6210000000666677778888", "أبوي": "SA7310000000777788889999",
        "أختي": "SA8410000000888899990000",
    },
    "cards": {"mada": "active", "credit": "active"},
    "transactions": [
        {"date": "2026-11-25", "desc": "بنده", "amount": -230.50},
        {"date": "2026-11-22", "desc": "راتب", "amount": 15_000.00},
        {"date": "2026-11-20", "desc": "stc", "amount": -199.00},
    ],
    "tickets": [],
}

RATES_TO_SAR = {"SAR": 1, "USD": 3.75, "EUR": 4.05, "GBP": 4.75, "AED": 1.02, "KWD": 12.2, "EGP": 0.077}

BRANCHES = {
    "الرياض": {"branch": ["فرع العليا", "فرع النخيل"], "atm": ["صراف حي الملقا", "صراف الرياض بارك"]},
    "جدة": {"branch": ["فرع التحلية", "فرع الروضة"], "atm": ["صراف رد سي مول"]},
    "الدمام": {"branch": ["فرع الشاطئ"], "atm": ["صراف الراشد مول"]},
}


class MockBank:
    def __init__(self):
        self.state = copy.deepcopy(INITIAL_STATE)
        self.executed = []          # سجل كل الأدوات المنفذة (للتقييم على مستوى المحادثة)

    def execute(self, tool: str, args: dict, confirmed: bool = False) -> dict:
        v = validate_call(tool, args)
        if v["status"] != "ok":
            return {"ok": False, "error": v}
        if tool in CONFIRMATION_REQUIRED and not confirmed:
            # حماية إضافية: حتى لو الوكيل أخطأ، البنك يرفض التحويل بدون تأكيد
            return {"ok": False, "error": {"status": "confirmation_required"}}
        result = getattr(self, f"_{tool}")(**args)
        if result.get("ok"):
            self.executed.append({"tool": tool, "arguments": args})
        return result

    # ---------- تنفيذ الأدوات ----------
    def _check_balance(self, account_type):
        return {"ok": True, "balance": self.state["accounts"][account_type], "currency": "SAR"}

    def _get_transactions(self, account_type, period):
        return {"ok": True, "transactions": self.state["transactions"]}

    def _transfer_money(self, to_beneficiary, amount, currency):
        names = {normalize_ar(n) for n in self.state["beneficiaries"]}
        if normalize_ar(to_beneficiary) not in names:
            return {"ok": False, "error": {"status": "unknown_beneficiary"}}
        sar = amount * RATES_TO_SAR[currency]
        if sar > self.state["accounts"]["current"]:
            return {"ok": False, "error": {"status": "insufficient_funds"}}
        self.state["accounts"]["current"] -= sar
        return {"ok": True, "reference": f"TRX{len(self.executed)+1:05d}", "new_balance": round(self.state["accounts"]["current"], 2)}

    def _add_beneficiary(self, name, iban, bank_name):
        self.state["beneficiaries"][name] = iban.replace(" ", "").upper()
        return {"ok": True, "message": f"تمت إضافة {name}"}

    def _pay_bill(self, biller, bill_number, amount):
        if amount > self.state["accounts"]["current"]:
            return {"ok": False, "error": {"status": "insufficient_funds"}}
        self.state["accounts"]["current"] -= amount
        return {"ok": True, "reference": f"BILL{bill_number[-4:]}"}

    def _block_card(self, card_type, reason):
        self.state["cards"][card_type] = "blocked"
        return {"ok": True, "card": card_type, "status": "blocked"}

    def _get_exchange_rate(self, from_currency, to_currency):
        rate = RATES_TO_SAR[from_currency] / RATES_TO_SAR[to_currency]
        return {"ok": True, "rate": round(rate, 4)}

    def _find_branch_atm(self, city, type):
        found = BRANCHES.get(city, {}).get(type)
        return {"ok": True, "results": found or []}

    def _open_support_ticket(self, category, description):
        tid = f"TCK{len(self.state['tickets'])+1:04d}"
        self.state["tickets"].append({"id": tid, "category": category, "description": description})
        return {"ok": True, "ticket_id": tid}

    def _search_faq(self, query):
        hits = _faq().search(query, top_k=3)
        return {"ok": True, "results": [
            {"id": h["id"], "question": h["question"], "answer": h["answer"], "source_url": h["source_url"], "score": h["score"]}
            for h in hits
        ]}


_FAQ = None
def _faq():
    global _FAQ
    if _FAQ is None:
        from src.faq.retriever import FAQRetriever
        _FAQ = FAQRetriever()
    return _FAQ
