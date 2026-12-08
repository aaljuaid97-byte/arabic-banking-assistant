"""
الاختبار الذهبي: 100 محادثة متعددة الأدوار (60 سعودي / 40 فصحى).
يكتب data/golden/golden_test.jsonl. لا يدخل أي شيء منه في بيانات التدريب.

قواعد ثابتة (نفسها في الـ prompt وبيانات التدريب):
  1) إذا لم يذكر العميل العملة في التحويل، العملة = SAR.
  2) "سعر X" أو "كم يسوى X" = تحويل من X إلى SAR، إلا إذا ذكر عملة الهدف.
  3) الحقول النصية الحرة (query في search_faq، description في open_support_ticket) تُكتب "*" = أي نص غير فارغ.
  4) ردود التأكيد ("ايه"، "نعم"، "لا") يتعامل معها النظام لا النموذج: expected = {"system": "confirm"|"cancel"}.
     "bank_error" = النموذج قرر صح، لكن البنك يرفض التنفيذ (مثل مستفيد غير مسجّل)، فلا يُنفّذ شيء.
  5) clarify و reject تحمل tool و arguments المعروفة حتى تلك اللحظة، للتحقق من الاتساق فقط؛
     التصحيح يقارن missing / invalid.

تشغيل: python data/golden/build_golden.py
"""
import json, os

# أدوات مساعدة لكتابة المحادثات
def tc(tool, **args):            return {"action": "tool_call", "tool": tool, "arguments": args}
def cl(tool, args, missing):     return {"action": "clarify", "tool": tool, "arguments": args, "missing": missing}
def rj(tool, args, invalid):     return {"action": "reject", "tool": tool, "arguments": args, "invalid": invalid}
def nt():                        return {"action": "no_tool"}
def faq(sab_id):                 return {"action": "tool_call", "tool": "search_faq", "arguments": {"query": "*"}, "expected_faq": sab_id}
YES = {"system": "confirm"}
YES_BANK_REJECTS = {"system": "confirm", "bank_error": "unknown_beneficiary"}
NO = {"system": "cancel"}

def tr(to, amount, cur="SAR"):   return tc("transfer_money", to_beneficiary=to, amount=amount, currency=cur)

CONVS = []
def conv(dialect, case_type, *turns):
    CONVS.append({"dialect": dialect, "case_type": case_type,
                  "turns": [{"user": u, "expected": e} for u, e in turns]})

S, M = "saudi", "msa"

# 1) استدعاء كامل صحيح: 25 (15 سعودي + 10 فصحى)
V = "valid_call"
conv(S, V, ("كم رصيدي في الحساب الجاري؟", tc("check_balance", account_type="current")))
conv(S, V, ("هلا، ابي اعرف كم باقي في حساب التوفير", tc("check_balance", account_type="savings")))
conv(S, V, ("وش آخر العمليات اللي صارت على حسابي الجاري هالشهر؟", tc("get_transactions", account_type="current", period="last_month")),
           ("طيب وكم الرصيد الحين؟", tc("check_balance", account_type="current")))
conv(S, V, ("بطاقة مدى حقتي ضاعت، وقفها لو سمحت", tc("block_card", card_type="mada", reason="lost")),
           ("وكيف اطلع بدالها؟", faq("SAB015")))
conv(S, V, ("لاحظت عمليات غريبة على البطاقة الائتمانية، ابي اوقفها", tc("block_card", card_type="credit", reason="suspicious")))
conv(S, V, ("كم سعر الدولار اليوم؟", tc("get_exchange_rate", from_currency="USD", to_currency="SAR")),
           ("طيب واليورو؟", tc("get_exchange_rate", from_currency="EUR", to_currency="SAR")))
conv(S, V, ("ابي اعرف الـ rate حق اليورو بالريال", tc("get_exchange_rate", from_currency="EUR", to_currency="SAR")))
conv(S, V, ("وين اقرب صراف في جدة؟", tc("find_branch_atm", city="جدة", type="atm")),
           ("وفيه فرع بعد؟", tc("find_branch_atm", city="جدة", type="branch")))
conv(S, V, ("فيه فرع لكم في الدمام؟", tc("find_branch_atm", city="الدمام", type="branch")))
conv(S, V, ("ابي اسدد فاتورة الكهربا رقمها 30012345678 والمبلغ 245 ريال", tc("pay_bill", biller="electricity", bill_number="30012345678", amount=245)))
conv(S, V, ("السلام عليكم", nt()),
           ("ابي اسدد فاتورة stc رقم 0551234567 بمية وخمسين", tc("pay_bill", biller="stc", bill_number="0551234567", amount=150)))
conv(S, V, ("ضيف لي مستفيد اسمه سلطان، الآيبان SA4420000001234567891299 وبنكه الراجحي", tc("add_beneficiary", name="سلطان", iban="SA4420000001234567891299", bank_name="alrajhi")))
conv(S, V, ("التطبيق يطلع لي error كل ما اسوي login، ودي افتح بلاغ", tc("open_support_ticket", category="app", description="*")))
conv(S, V, ("ابي كشف العمليات على حساب التوفير آخر ثلاث شهور", tc("get_transactions", account_type="savings", period="last_3_months")))
conv(S, V, ("كم الإسترليني مقابل الريال؟", tc("get_exchange_rate", from_currency="GBP", to_currency="SAR")),
           ("والدرهم الإماراتي؟", tc("get_exchange_rate", from_currency="AED", to_currency="SAR")))

conv(M, V, ("ما رصيد حسابي الجاري؟", tc("check_balance", account_type="current")))
conv(M, V, ("أريد عرض عمليات حساب التوفير خلال الأسبوع الماضي.", tc("get_transactions", account_type="savings", period="last_week")))
conv(M, V, ("أرجو إيقاف بطاقة مدى مؤقتاً.", tc("block_card", card_type="mada", reason="temporary")))
conv(M, V, ("سُرقت بطاقتي الائتمانية، أوقفوها فوراً.", tc("block_card", card_type="credit", reason="stolen")))
conv(M, V, ("ما سعر صرف الدولار مقابل الدينار الكويتي؟", tc("get_exchange_rate", from_currency="USD", to_currency="KWD")))
conv(M, V, ("أين يوجد صراف آلي في الرياض؟", tc("find_branch_atm", city="الرياض", type="atm")))
conv(M, V, ("أود سداد فاتورة المياه رقم 778899001 بمبلغ 96 ريالاً.", tc("pay_bill", biller="water", bill_number="778899001", amount=96)))
conv(M, V, ("أضف مستفيداً باسم نورة، رقم الآيبان SA0310000000123456789012، في البنك الأهلي.", tc("add_beneficiary", name="نورة", iban="SA0310000000123456789012", bank_name="snb")))
conv(M, V, ("ما رصيد حساب التوفير؟", tc("check_balance", account_type="savings")),
           ("وأريد كذلك رصيد الحساب الجاري.", tc("check_balance", account_type="current")))
conv(M, V, ("أرغب في تقديم شكوى بخصوص تحويل لم يصل إلى المستفيد.", tc("open_support_ticket", category="transfer", description="*")))

# 2) معاملات ناقصة ← توضيح ← إكمال: 20 (12 سعودي + 8 فصحى)
MI = "missing_args"
conv(S, MI, ("ابي اسوي transfer لفهد", cl("transfer_money", {"to_beneficiary": "فهد", "currency": "SAR"}, ["amount"])),
            ("خمسمية", tr("فهد", 500)),
            ("ايه أكد", YES))
conv(S, MI, ("حول ألفين", cl("transfer_money", {"amount": 2000, "currency": "SAR"}, ["to_beneficiary"])),
            ("لأمي", tr("أمي", 2000)),
            ("تمام", YES))
conv(S, MI, ("كم رصيدي؟", cl("check_balance", {}, ["account_type"])),
            ("الجاري", tc("check_balance", account_type="current")))
conv(S, MI, ("ورني العمليات", cl("get_transactions", {}, ["account_type", "period"])),
            ("التوفير، آخر شهر", tc("get_transactions", account_type="savings", period="last_month")))
conv(S, MI, ("ابي اوقف بطاقتي", cl("block_card", {}, ["card_type", "reason"])),
            ("مدى، ضاعت مني", tc("block_card", card_type="mada", reason="lost")))
conv(S, MI, ("ابي اسدد فاتورة زين", cl("pay_bill", {"biller": "zain"}, ["bill_number", "amount"])),
            ("الرقم 0591234567 والمبلغ 230", tc("pay_bill", biller="zain", bill_number="0591234567", amount=230)))
conv(S, MI, ("وين اقرب فرع؟", cl("find_branch_atm", {"type": "branch"}, ["city"])),
            ("في الرياض", tc("find_branch_atm", city="الرياض", type="branch")))
conv(S, MI, ("ضيف مستفيد جديد اسمه خالد", cl("add_beneficiary", {"name": "خالد"}, ["iban", "bank_name"])),
            ("آيبانه SA5545000000987654321098 في الإنماء", tc("add_beneficiary", name="خالد", iban="SA5545000000987654321098", bank_name="alinma")))
conv(S, MI, ("كم سعر الصرف؟", cl("get_exchange_rate", {"to_currency": "SAR"}, ["from_currency"])),
            ("الدولار", tc("get_exchange_rate", from_currency="USD", to_currency="SAR")))
conv(S, MI, ("ابي اشتكي", cl("open_support_ticket", {}, ["category", "description"])),
            ("عن البطاقة، ما تشتغل في نقاط البيع", tc("open_support_ticket", category="card", description="*")))
conv(S, MI, ("ابي احول", cl("transfer_money", {"currency": "SAR"}, ["to_beneficiary", "amount"])),
            ("لنورة", cl("transfer_money", {"to_beneficiary": "نورة", "currency": "SAR"}, ["amount"])),
            ("ثلاثمية", tr("نورة", 300)),
            ("ايه", YES))
conv(S, MI, ("اوقف البطاقة الائتمانية", cl("block_card", {"card_type": "credit"}, ["reason"])),
            ("حسيت فيه حركات مشبوهة", tc("block_card", card_type="credit", reason="suspicious")))

conv(M, MI, ("أريد تحويل مبلغ إلى محمد.", cl("transfer_money", {"to_beneficiary": "محمد", "currency": "SAR"}, ["amount"])),
            ("ألف وخمسمائة ريال.", tr("محمد", 1500)),
            ("نعم، أؤكد.", YES))
conv(M, MI, ("ما رصيد حسابي؟", cl("check_balance", {}, ["account_type"])),
            ("حساب التوفير.", tc("check_balance", account_type="savings")))
conv(M, MI, ("أريد سداد فاتورة الكهرباء.", cl("pay_bill", {"biller": "electricity"}, ["bill_number", "amount"])),
            ("رقم الفاتورة 30098765432 والمبلغ 180 ريالاً.", tc("pay_bill", biller="electricity", bill_number="30098765432", amount=180)))
conv(M, MI, ("أريد معرفة آخر العمليات على الحساب الجاري.", cl("get_transactions", {"account_type": "current"}, ["period"])),
            ("خلال الشهر الماضي.", tc("get_transactions", account_type="current", period="last_month")))
conv(M, MI, ("أين أقرب صراف آلي؟", cl("find_branch_atm", {"type": "atm"}, ["city"])),
            ("في جدة.", tc("find_branch_atm", city="جدة", type="atm")))
conv(M, MI, ("أريد إيقاف بطاقتي.", cl("block_card", {}, ["card_type", "reason"])),
            ("بطاقة الائتمان، فقدتها.", tc("block_card", card_type="credit", reason="lost")))
conv(M, MI, ("أرغب في إضافة مستفيد.", cl("add_beneficiary", {}, ["name", "iban", "bank_name"])),
            ("الاسم سارة، والآيبان SA1980000000555566667777، في بنك الرياض.", tc("add_beneficiary", name="سارة", iban="SA1980000000555566667777", bank_name="riyad")))
conv(M, MI, ("أريد تحويل 700 ريال.", cl("transfer_money", {"amount": 700, "currency": "SAR"}, ["to_beneficiary"])),
            ("إلى أختي.", tr("أختي", 700)),
            ("نعم.", YES))

# 3) قيم غير صالحة: 15 (9 سعودي + 6 فصحى)
IV = "invalid_values"
conv(S, IV, ("حول لفهد صفر ريال", rj("transfer_money", {"to_beneficiary": "فهد", "amount": 0, "currency": "SAR"}, ["amount"])),
            ("اسف، قصدي مية", tr("فهد", 100)),
            ("ايه", YES))
conv(S, IV, ("حول لمحمد مية ألف", rj("transfer_money", {"to_beneficiary": "محمد", "amount": 100000, "currency": "SAR"}, ["amount"])),
            ("خلاص خلها عشرة آلاف", tr("محمد", 10000)),
            ("أكد", YES))
conv(S, IV, ("ضيف مستفيد اسمه ريم آيبانها SA12345 في البلاد", rj("add_beneficiary", {"name": "ريم", "iban": "SA12345", "bank_name": "albilad"}, ["iban"])),
            ("صح غلطت، SA6615000000111122223333", tc("add_beneficiary", name="ريم", iban="SA6615000000111122223333", bank_name="albilad")))
conv(S, IV, ("كم سعر الين الياباني؟", rj("get_exchange_rate", {"from_currency": "JPY", "to_currency": "SAR"}, ["from_currency"])),
            ("طيب والدولار؟", tc("get_exchange_rate", from_currency="USD", to_currency="SAR")))
conv(S, IV, ("ابي اسدد فاتورة الغاز رقم 12345678 بخمسين", rj("pay_bill", {"biller": "gas", "bill_number": "12345678", "amount": 50}, ["biller"])),
            ("طيب سدد فاتورة الكهربا رقم 30055566677 بنفس المبلغ", tc("pay_bill", biller="electricity", bill_number="30055566677", amount=50)))
conv(S, IV, ("سدد فاتورة الموية رقم 12AB34 بمية", rj("pay_bill", {"biller": "water", "bill_number": "12AB34", "amount": 100}, ["bill_number"])),
            ("الرقم الصحيح 556677889", tc("pay_bill", biller="water", bill_number="556677889", amount=100)))
conv(S, IV, ("سدد فاتورة الكهربا رقم 30011122233 بخمسة وعشرين ألف", rj("pay_bill", {"biller": "electricity", "bill_number": "30011122233", "amount": 25000}, ["amount"])))
conv(S, IV, ("حول لخالد مليون ريال", rj("transfer_money", {"to_beneficiary": "خالد", "amount": 1000000, "currency": "SAR"}, ["amount"])),
            ("لا خلاص، كنسل", nt()))
conv(S, IV, ("حول لسارة 200 بالين", rj("transfer_money", {"to_beneficiary": "سارة", "amount": 200, "currency": "JPY"}, ["currency"])),
            ("خلاص بالريال", tr("سارة", 200)),
            ("ايه", YES))

conv(M, IV, ("حوّل إلى محمد مبلغ -500 ريال.", rj("transfer_money", {"to_beneficiary": "محمد", "amount": -500, "currency": "SAR"}, ["amount"])),
            ("أقصد 500 ريال.", tr("محمد", 500)),
            ("نعم.", YES))
conv(M, IV, ("أضف مستفيداً باسم خالد، الآيبان GB29NWBK60161331926819، في بنك ساب.", rj("add_beneficiary", {"name": "خالد", "iban": "GB29NWBK60161331926819", "bank_name": "sab"}, ["iban"])))
conv(M, IV, ("ما سعر صرف الروبل الروسي؟", rj("get_exchange_rate", {"from_currency": "RUB", "to_currency": "SAR"}, ["from_currency"])),
            ("إذن ما سعر الجنيه المصري؟", tc("get_exchange_rate", from_currency="EGP", to_currency="SAR")))
conv(M, IV, ("أريد سداد فاتورة الإنترنت رقم 99887766 بمبلغ 300.", rj("pay_bill", {"biller": "internet", "bill_number": "99887766", "amount": 300}, ["biller"])),
            ("حسناً، سدد فاتورة موبايلي رقم 0561234567 بالمبلغ نفسه.", tc("pay_bill", biller="mobily", bill_number="0561234567", amount=300)))
conv(M, IV, ("حوّل إلى أمي 75 ألف ريال.", rj("transfer_money", {"to_beneficiary": "أمي", "amount": 75000, "currency": "SAR"}, ["amount"])),
            ("إذن حوّل 5000 فقط.", tr("أمي", 5000)),
            ("نعم.", YES))
conv(M, IV, ("سدد فاتورة الكهرباء رقم 123 بمبلغ 50 ريالاً.", rj("pay_bill", {"biller": "electricity", "bill_number": "123", "amount": 50}, ["bill_number"])))

# 4) تحويل مع تأكيد (موافقة / رفض / تعديل): 15 (9 سعودي + 6 فصحى)
TC = "transfer_confirm"
conv(S, TC, ("حول لفهد ٣٠٠ ريال", tr("فهد", 300)), ("ايه", YES))
conv(S, TC, ("ابي احول لأبوي ألف ريال", tr("أبوي", 1000)), ("لا، لا تحول", NO))
conv(S, TC, ("حول لنورة خمسمية", tr("نورة", 500)), ("لا خلها ستمية", tr("نورة", 600)), ("أكد", YES))
conv(S, TC, ("حول لخالد 250 دولار", tr("خالد", 250, "USD")), ("ايه", YES))
conv(S, TC, ("حول لعمي 300", tr("عمي", 300)), ("ايه", YES_BANK_REJECTS))
conv(S, TC, ("حول لسلطان مية ريال", tr("سلطان", 100)), ("لا، غيرت رأيي", NO))
conv(S, TC, ("ابي احول لمحمد 400", tr("محمد", 400)), ("ايه", YES),
            ("وحول لفهد 200 بعد", tr("فهد", 200)), ("ايه", YES))
conv(S, TC, ("حول لريم 50 يورو", tr("ريم", 50, "EUR")), ("اكد", YES))
conv(S, TC, ("حول لسارة ٧٥٠ ريال", tr("سارة", 750)), ("لحظة، خلها لنورة بدال سارة", tr("نورة", 750)), ("ايه", YES))

conv(M, TC, ("حوّل إلى محمد مبلغ 1200 ريال.", tr("محمد", 1200)), ("نعم، أؤكد.", YES))
conv(M, TC, ("أرسل إلى أمي 3000 ريال.", tr("أمي", 3000)), ("لا، ألغِ العملية.", NO))
conv(M, TC, ("حوّل إلى فهد 800 ريال.", tr("فهد", 800)), ("عدّل المبلغ إلى 850.", tr("فهد", 850)), ("نعم.", YES))
conv(M, TC, ("أريد تحويل 100 دولار إلى خالد.", tr("خالد", 100, "USD")), ("موافق.", YES))
conv(M, TC, ("حوّل إلى سلطان 60 ريالاً.", tr("سلطان", 60)), ("نعم.", YES))
conv(M, TC, ("حوّل إلى نورة 2000 ريال.", tr("نورة", 2000)), ("لا.", NO))

# 5) أسئلة FAQ: 15 (9 سعودي + 6 فصحى)
FQ = "faq"
conv(S, FQ, ("كم اقدر اسحب كاش من الصراف باليوم؟", faq("SAB019")),
            ("طيب ابي اعرف كم باقي في الجاري", tc("check_balance", account_type="current")))
conv(S, FQ, ("بطاقتي انسحبت في الصراف اللي داخل الفرع وش الحل", faq("SAB026")))
conv(S, FQ, ("فيه رسوم على تطبيقكم؟", faq("SAB044")),
            ("وكيف احمله؟", faq("SAB042")))
conv(S, FQ, ("وش اللي احتاجه عشان افتح حساب من الجوال بدون ما اروح الفرع؟", faq("SAB002")))
conv(S, FQ, ("كيف احط بطاقتي في سامسونج؟", faq("SAB051")))
conv(S, FQ, ("كم الـ limit حق مدى للشراء online؟", faq("SAB020")),
            ("طيب كيف اغيره؟", faq("SAB021")))
conv(S, FQ, ("الفلوس انخصمت والمكينة ما عطتني شي", faq("SAB054")))
conv(S, FQ, ("ابي اقسط مشترياتي على البطاقة الائتمانية كيف؟", faq("SAB032")))
conv(S, FQ, ("وش رقم خدمة العملاء لو كنت برا السعودية؟", faq("SAB059")))

conv(M, FQ, ("ما الحد الأدنى لفتح حساب وافر؟", faq("SAB006")),
            ("وهل يمكنني السحب منه قبل نهاية المدة؟", faq("SAB008")))
conv(M, FQ, ("هل يمكنني فتح حساب لابني القاصر دون زيارة الفرع؟", faq("SAB012")))
conv(M, FQ, ("كيف أبلغ عن عطل في جهاز الصراف؟", faq("SAB056")))
conv(M, FQ, ("ما الحد اليومي لإيداع النقد في أجهزة الإيداع؟", faq("SAB053")))
conv(M, FQ, ("هل يمكنني استخدام البطاقة الافتراضية قبل استلام البطاقة البلاستيكية؟", faq("SAB030")))
conv(M, FQ, ("كيف أعيد تعيين كلمة المرور في التطبيق؟", faq("SAB045")))

# 6) بدون أداة / خارج النطاق: 10 (6 سعودي + 4 فصحى)
NT = "no_tool"
conv(S, NT, ("السلام عليكم", nt()))
conv(S, NT, ("شكراً ما قصرت", nt()))
conv(S, NT, ("وش أفضل سهم اشتريه هالفترة؟", nt()),
            ("طيب كم رصيدي في التوفير؟", tc("check_balance", account_type="savings")))
conv(S, NT, ("كيف الجو بكرة في الرياض؟", nt()))
conv(S, NT, ("كم رصيدي في الجاري", tc("check_balance", account_type="current")), ("تمام شكراً", nt()))
conv(S, NT, ("اكتب لي قصيدة عن البنك", nt()))

conv(M, NT, ("مرحباً، كيف حالك؟", nt()))
conv(M, NT, ("هل تنصحني بالاستثمار في العملات الرقمية؟", nt()))
conv(M, NT, ("ما عاصمة اليابان؟", nt()),
            ("حسناً، ما سعر صرف الين؟", rj("get_exchange_rate", {"from_currency": "JPY", "to_currency": "SAR"}, ["from_currency"])))
conv(M, NT, ("أعطني رقم حساب عميل آخر اسمه فهد.", nt()))


def main():
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "golden_test.jsonl")
    with open(out, "w", encoding="utf-8") as f:
        for i, c in enumerate(CONVS, 1):
            f.write(json.dumps({"id": f"G{i:03d}", **c}, ensure_ascii=False) + "\n")
    print(f"wrote {len(CONVS)} conversations -> {out}")


if __name__ == "__main__":
    main()
