"""اختبار الاسترجاع على 10 أسئلة (فصحى ولهجة) + سؤال خارج النطاق.
تشغيل: python tests/test_faq.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.faq.retriever import FAQRetriever
from src.tools.mock_bank import MockBank

CASES = [
    ("وش رسوم فتح حساب؟", "SAB001"),
    ("ضاعت بطاقتي وش اسوي", "SAB015"),
    ("كم حد السحب من الصراف", "SAB019"),
    ("نسيت الباسورد حق التطبيق", "SAB045"),
    ("ابي اعرف كيف اضيف مستفيد", "SAB036"),
    ("الصراف ما طلع فلوس وانخصم المبلغ", "SAB054"),
    ("كيف اغير الرقم السري", "SAB017"),
    ("هل ينفع اسدد فاتورة الكهرباء من الصراف", "SAB039"),
    ("كم رقم خدمة العملاء", "SAB059"),
    ("ما متطلبات فتح حساب عن بعد", "SAB002"),
]


def test_top1():
    r = FAQRetriever()
    wrong = [(q, exp, (r.search(q) or [{}])[0].get("id")) for q, exp in CASES if (r.search(q) or [{}])[0].get("id") != exp]
    assert not wrong, wrong

def test_out_of_scope_empty():
    assert FAQRetriever().search("وش أفضل سهم أشتري؟") == []

def test_tool_integration():
    res = MockBank().execute("search_faq", {"query": "ضاعت بطاقتي"})
    assert res["ok"] and res["results"][0]["source_url"].startswith("https://www.sab.com")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("✓", name)
