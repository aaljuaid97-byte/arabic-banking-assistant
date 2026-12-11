"""
نصوص الردود للعميل — قوالب ثابتة يكتبها النظام، والنموذج لا يكتب نص الرد.
فايدتها: ما فيه معلومة مخترعة، والرد ثابت ومفهوم.
"""
from src.text_utils import normalize_ar
from src.tools.schemas import MAX_TRANSFER, MAX_BILL

ACC = {"current": "الحساب الجاري", "savings": "حساب التوفير"}
CUR = {"SAR": "ريال", "USD": "دولار", "EUR": "يورو", "GBP": "جنيه إسترليني", "AED": "درهم إماراتي", "KWD": "دينار كويتي", "EGP": "جنيه مصري"}
CARD = {"mada": "بطاقة مدى", "credit": "البطاقة الائتمانية"}
BILL = {"electricity": "الكهرباء", "water": "المياه", "stc": "stc", "mobily": "موبايلي", "zain": "زين", "traffic_fines": "المخالفات المرورية"}

ASK = {"amount": "كم المبلغ؟", "to_beneficiary": "لمين تبي التحويل؟", "currency": "بأي عملة؟",
       "account_type": "أي حساب تقصد: الجاري أو التوفير؟", "period": "أي فترة: آخر أسبوع، آخر شهر، أو آخر 3 شهور؟",
       "card_type": "أي بطاقة: مدى أو الائتمانية؟", "reason": "وش سبب الإيقاف: فقدان، سرقة، عمليات مشبوهة، أو إيقاف مؤقت؟",
       "biller": "فاتورة أي جهة؟", "bill_number": "كم رقم الفاتورة؟", "city": "في أي مدينة؟", "type": "تبي فرع أو صراف؟",
       "name": "وش اسم المستفيد؟", "iban": "كم رقم الآيبان؟ (يبدأ بـ SA ومكون من 24 خانة)", "bank_name": "في أي بنك؟",
       "from_currency": "أي عملة تبي سعرها؟", "to_currency": "مقابل أي عملة؟",
       "category": "المشكلة في وش: البطاقة، التحويل، الحساب، التطبيق، أو غيرها؟", "description": "وضّح لي المشكلة باختصار.",
       "query": "وش سؤالك؟"}

WHY = {
    ("transfer_money", "amount"): f"المبلغ لازم يكون أكبر من صفر وما يزيد عن {MAX_TRANSFER:,} ريال.",
    ("pay_bill", "amount"): f"مبلغ الفاتورة لازم يكون أكبر من صفر وما يزيد عن {MAX_BILL:,} ريال.",
    ("transfer_money", "currency"): "العملة غير مدعومة. العملات المتاحة: ريال، دولار، يورو، إسترليني، درهم، دينار كويتي، جنيه مصري.",
    ("get_exchange_rate", "from_currency"): "هذي العملة غير مدعومة. العملات المتاحة: ريال، دولار، يورو، إسترليني، درهم، دينار كويتي، جنيه مصري.",
    ("get_exchange_rate", "to_currency"): "عملة الهدف غير مدعومة أو نفس عملة المصدر.",
    ("add_beneficiary", "iban"): "رقم الآيبان غير صحيح: لازم يبدأ بـ SA وبعده 22 رقم.",
    ("add_beneficiary", "bank_name"): "البنك غير موجود في قائمة البنوك السعودية المدعومة.",
    ("pay_bill", "bill_number"): "رقم الفاتورة غير صحيح: لازم يكون من 6 إلى 14 رقم.",
    ("pay_bill", "biller"): "هذي الجهة غير متاحة للسداد. المتاح: الكهرباء، المياه، stc، موبايلي، زين، المخالفات المرورية.",
}

CANCELLED = "تم إلغاء التحويل، وما انخصم شي من حسابك."
PARSE_FAILURE = "عذراً، ما قدرت أفهم طلبك. ممكن تعيد صياغته؟"
GREETING = "هلا وسهلا! أقدر أساعدك في الرصيد، والعمليات، والتحويل، والفواتير، والبطاقات، وأسئلة البنك. وش تحتاج؟"
THANKS = "العفو، بالخدمة دائماً."
OUT_OF_SCOPE = "أقدر أساعدك في خدمات حسابك البنكي فقط: الرصيد، والعمليات، والتحويل، والفواتير، والبطاقات، والأسئلة الشائعة."


def clarify_reply(missing):
    return " ".join(ASK.get(m, f"ممكن توضح {m}؟") for m in missing)


ARG_AR = {"amount": "المبلغ", "currency": "العملة", "iban": "رقم الآيبان", "bank_name": "اسم البنك", "bill_number": "رقم الفاتورة",
          "biller": "جهة الفاتورة", "from_currency": "العملة", "to_currency": "العملة", "account_type": "نوع الحساب",
          "period": "الفترة", "card_type": "نوع البطاقة", "reason": "سبب الإيقاف", "type": "النوع", "category": "نوع البلاغ"}


def reject_reply(tool, invalid, reasons=None):
    """النموذج يرجع {"action":"reject","invalid":[...]} بدون اسم الأداة، فنبحث بالمعامل وحده لو كان له سبب واحد معروف."""
    out = []
    for k in invalid:
        msg = WHY.get((tool, k))
        if msg is None:
            same_arg = [v for (t, a), v in WHY.items() if a == k]
            if len(same_arg) == 1:
                msg = same_arg[0]
            elif k == "amount":
                msg = f"المبلغ غير صالح: التحويل من أكثر من صفر حتى {MAX_TRANSFER:,} ريال، وسداد الفاتورة حتى {MAX_BILL:,} ريال."
            else:
                msg = f"{ARG_AR.get(k, k)} غير صالح."
        out.append(msg)
    return " ".join(out)


def no_tool_reply(text):
    t = normalize_ar(text)
    if any(w in t for w in ["السلام", "هلا", "مرحبا", "صباح", "مساء", "اهلا"]):
        return GREETING
    if any(w in t for w in ["شكرا", "مشكور", "يعطيك العافيه", "ما قصرت", "يجزاك", "تسلم"]):
        return THANKS
    return OUT_OF_SCOPE


def confirm_transfer(a):
    return (f"راح أحوّل {a['amount']:,} {CUR.get(a['currency'], a['currency'])} إلى {a['to_beneficiary']}. "
            "تأكد العملية؟ (ايه / لا)")


def result_reply(tool, a, res):
    if not res.get("ok"):
        st = res.get("error", {}).get("status")
        if st == "unknown_beneficiary":
            return f"{a.get('to_beneficiary')} مو مسجّل في قائمة المستفيدين. تقدر تضيفه أول ثم تحوّل له."
        if st == "insufficient_funds":
            return "الرصيد في الحساب الجاري ما يكفي لهذي العملية."
        if st == "confirmation_required":
            return "التحويل يحتاج تأكيدك أولاً."
        return "صار خطأ في تنفيذ العملية، حاول مرة ثانية."
    if tool == "check_balance":
        return f"رصيد {ACC[a['account_type']]}: {res['balance']:,.2f} ريال."
    if tool == "get_transactions":
        lines = [f"- {t['date']}: {t['desc']} ({t['amount']:+,.2f})" for t in res["transactions"]]
        return f"آخر العمليات على {ACC[a['account_type']]}:\n" + "\n".join(lines)
    if tool == "transfer_money":
        return f"تم التحويل ✅ رقم العملية {res['reference']}، ورصيد الحساب الجاري الحين {res['new_balance']:,.2f} ريال."
    if tool == "add_beneficiary":
        return f"تمت إضافة {a['name']} كمستفيد."
    if tool == "pay_bill":
        return f"تم سداد فاتورة {BILL.get(a['biller'], a['biller'])} بمبلغ {a['amount']:,} ريال. المرجع {res['reference']}."
    if tool == "block_card":
        return f"تم إيقاف {CARD[a['card_type']]}. إذا تحتاج بطاقة بديلة تواصل مع خدمة العملاء 8001248888."
    if tool == "get_exchange_rate":
        return f"1 {CUR[a['from_currency']]} = {res['rate']} {CUR[a['to_currency']]} (سعر تقريبي)."
    if tool == "find_branch_atm":
        kind = "فروع" if a["type"] == "branch" else "صرافات"
        return f"{kind} في {a['city']}: " + "، ".join(res["results"]) if res["results"] else f"ما لقيت {kind} مسجلة في {a['city']}."
    if tool == "open_support_ticket":
        return f"تم فتح بلاغ رقم {res['ticket_id']}، وبيتواصل معك فريق الدعم."
    if tool == "search_faq":
        if not res["results"]:
            return "ما لقيت جواب لسؤالك في الأسئلة الشائعة. تقدر تتواصل مع خدمة العملاء على 8001248888."
        h = res["results"][0]
        return (f"أقرب سؤال لقيته في الأسئلة الشائعة: «{h['question']}»\n\n{h['answer']}\n\n"
                f"(المصدر: الأسئلة الشائعة لبنك ساب — {h['source_url']})\n"
                "لو ما هو اللي تقصده، تقدر تتواصل مع خدمة العملاء على 8001248888.")
    return "تم."
