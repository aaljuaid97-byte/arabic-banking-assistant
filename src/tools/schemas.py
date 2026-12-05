"""
تعريف الأدوات العشر (Tool Schemas) + قواعد التحقق من القيم.
هذا الملف هو "العقد" بين النموذج والنظام: النموذج يرى TOOLS في الـ prompt،
والنظام يستخدم validate_call() ليقرر هل الاستدعاء صالح أو ناقص أو فيه قيم غير صالحة.
"""
import re

# ---------- القيم المسموحة (Enums) ----------
ACCOUNT_TYPES = ["current", "savings"]                 # جاري، توفير
PERIODS = ["last_week", "last_month", "last_3_months"]
CURRENCIES = ["SAR", "USD", "EUR", "GBP", "AED", "KWD", "EGP"]
CARD_TYPES = ["mada", "credit"]                        # مدى، ائتمانية
BLOCK_REASONS = ["lost", "stolen", "suspicious", "temporary"]
BILLERS = ["electricity", "water", "stc", "mobily", "zain", "traffic_fines"]
LOCATION_TYPES = ["branch", "atm"]
TICKET_CATEGORIES = ["card", "transfer", "account", "app", "other"]
SAUDI_BANKS = ["alrajhi", "snb", "riyad", "sab", "alinma", "albilad", "aljazira", "anb", "bsf"]

MAX_TRANSFER = 50_000      # حد التحويل اليومي (ريال)
MAX_BILL = 20_000

# ---------- تعريف الأدوات (يُعرض للنموذج) ----------
TOOLS = [
    {
        "name": "check_balance",
        "description": "عرض رصيد حساب العميل",
        "parameters": {
            "type": "object",
            "properties": {"account_type": {"type": "string", "enum": ACCOUNT_TYPES}},
            "required": ["account_type"],
        },
    },
    {
        "name": "get_transactions",
        "description": "عرض آخر العمليات على الحساب خلال فترة",
        "parameters": {
            "type": "object",
            "properties": {
                "account_type": {"type": "string", "enum": ACCOUNT_TYPES},
                "period": {"type": "string", "enum": PERIODS},
            },
            "required": ["account_type", "period"],
        },
    },
    {
        "name": "transfer_money",
        "description": "تحويل مبلغ إلى مستفيد مسجّل. يتطلب تأكيد العميل قبل التنفيذ.",
        "parameters": {
            "type": "object",
            "properties": {
                "to_beneficiary": {"type": "string", "description": "اسم المستفيد المسجّل"},
                "amount": {"type": "number", "description": f"أكبر من 0 وحتى {MAX_TRANSFER}"},
                "currency": {"type": "string", "enum": CURRENCIES},
            },
            "required": ["to_beneficiary", "amount", "currency"],
        },
    },
    {
        "name": "add_beneficiary",
        "description": "إضافة مستفيد جديد بآيبان سعودي",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "iban": {"type": "string", "description": "SA متبوعة بـ 22 رقماً"},
                "bank_name": {"type": "string", "enum": SAUDI_BANKS},
            },
            "required": ["name", "iban", "bank_name"],
        },
    },
    {
        "name": "pay_bill",
        "description": "سداد فاتورة",
        "parameters": {
            "type": "object",
            "properties": {
                "biller": {"type": "string", "enum": BILLERS},
                "bill_number": {"type": "string", "description": "من 6 إلى 14 رقماً"},
                "amount": {"type": "number", "description": f"أكبر من 0 وحتى {MAX_BILL}"},
            },
            "required": ["biller", "bill_number", "amount"],
        },
    },
    {
        "name": "block_card",
        "description": "إيقاف بطاقة",
        "parameters": {
            "type": "object",
            "properties": {
                "card_type": {"type": "string", "enum": CARD_TYPES},
                "reason": {"type": "string", "enum": BLOCK_REASONS},
            },
            "required": ["card_type", "reason"],
        },
    },
    {
        "name": "get_exchange_rate",
        "description": "سعر صرف عملة مقابل أخرى",
        "parameters": {
            "type": "object",
            "properties": {
                "from_currency": {"type": "string", "enum": CURRENCIES},
                "to_currency": {"type": "string", "enum": CURRENCIES},
            },
            "required": ["from_currency", "to_currency"],
        },
    },
    {
        "name": "find_branch_atm",
        "description": "البحث عن فرع أو صراف آلي في مدينة",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {"type": "string"},
                "type": {"type": "string", "enum": LOCATION_TYPES},
            },
            "required": ["city", "type"],
        },
    },
    {
        "name": "open_support_ticket",
        "description": "فتح بلاغ أو شكوى",
        "parameters": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "enum": TICKET_CATEGORIES},
                "description": {"type": "string"},
            },
            "required": ["category", "description"],
        },
    },
    {
        "name": "search_faq",
        "description": "البحث في الأسئلة الشائعة للبنك (رسوم، شروط، إجراءات، مواعيد)",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
]

TOOLS_BY_NAME = {t["name"]: t for t in TOOLS}
CONFIRMATION_REQUIRED = {"transfer_money"}

IBAN_RE = re.compile(r"^SA\d{22}$")
BILL_RE = re.compile(r"^\d{6,14}$")


def validate_call(tool: str, args: dict) -> dict:
    """
    يرجع: {"status": "ok" | "unknown_tool" | "missing" | "invalid",
           "missing": [...], "invalid": {arg: reason}}
    الترتيب: الأداة غير معروفة ← معاملات ناقصة ← قيم غير صالحة.
    """
    if tool not in TOOLS_BY_NAME:
        return {"status": "unknown_tool", "missing": [], "invalid": {}}

    spec = TOOLS_BY_NAME[tool]["parameters"]
    props, required = spec["properties"], spec["required"]
    missing = [r for r in required if args.get(r) in (None, "")]
    invalid = {}

    for k, v in args.items():
        if k not in props:
            invalid[k] = "unknown_argument"          # معامل مُختلَق
            continue
        if v in (None, ""):
            continue
        p = props[k]
        if "enum" in p and v not in p["enum"]:
            invalid[k] = f"not_in_enum"
        if p["type"] == "number":
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                invalid[k] = "not_a_number"
            elif v <= 0:
                invalid[k] = "must_be_positive"

    # قواعد خاصة بكل أداة
    a = args
    if tool == "transfer_money" and isinstance(a.get("amount"), (int, float)) and a["amount"] > MAX_TRANSFER:
        invalid["amount"] = "exceeds_limit"
    if tool == "pay_bill":
        if isinstance(a.get("amount"), (int, float)) and a["amount"] > MAX_BILL:
            invalid["amount"] = "exceeds_limit"
        if a.get("bill_number") and not BILL_RE.match(str(a["bill_number"])):
            invalid["bill_number"] = "bad_format"
    if tool == "add_beneficiary" and a.get("iban"):
        if not IBAN_RE.match(str(a["iban"]).replace(" ", "").upper()):
            invalid["iban"] = "bad_format"
    if tool == "get_exchange_rate" and a.get("from_currency") and a.get("from_currency") == a.get("to_currency"):
        invalid["to_currency"] = "same_currency"

    if missing:
        return {"status": "missing", "missing": missing, "invalid": invalid}
    if invalid:
        return {"status": "invalid", "missing": [], "invalid": invalid}
    return {"status": "ok", "missing": [], "invalid": {}}
