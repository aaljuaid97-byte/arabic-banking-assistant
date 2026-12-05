"""تشغيل: python -m pytest tests/ -q   (أو python tests/test_tools.py)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.tools.schemas import validate_call, TOOLS
from src.tools.mock_bank import MockBank


def test_ten_tools():
    assert len(TOOLS) == 10

def test_valid():
    assert validate_call("check_balance", {"account_type": "current"})["status"] == "ok"

def test_missing():
    r = validate_call("transfer_money", {"to_beneficiary": "فهد"})
    assert r["status"] == "missing" and set(r["missing"]) == {"amount", "currency"}

def test_invalid_values():
    assert validate_call("transfer_money", {"to_beneficiary": "فهد", "amount": -5, "currency": "SAR"})["status"] == "invalid"
    assert validate_call("transfer_money", {"to_beneficiary": "فهد", "amount": 99999, "currency": "SAR"})["invalid"]["amount"] == "exceeds_limit"
    assert validate_call("add_beneficiary", {"name": "سعد", "iban": "SA12", "bank_name": "snb"})["invalid"]["iban"] == "bad_format"
    assert validate_call("get_exchange_rate", {"from_currency": "SAR", "to_currency": "SAR"})["status"] == "invalid"
    assert validate_call("block_card", {"card_type": "visa", "reason": "lost"})["status"] == "invalid"

def test_hallucinated_arg():
    assert validate_call("check_balance", {"account_type": "current", "pin": "1234"})["invalid"]["pin"] == "unknown_argument"

def test_transfer_needs_confirmation():
    bank = MockBank()
    args = {"to_beneficiary": "فهد", "amount": 500, "currency": "SAR"}
    assert bank.execute("transfer_money", args)["error"]["status"] == "confirmation_required"
    assert bank.executed == []
    r = bank.execute("transfer_money", args, confirmed=True)
    assert r["ok"] and r["new_balance"] == 11950.75
    assert bank.executed[0]["tool"] == "transfer_money"

def test_unknown_beneficiary():
    bank = MockBank()
    r = bank.execute("transfer_money", {"to_beneficiary": "زياد", "amount": 10, "currency": "SAR"}, confirmed=True)
    assert r["error"]["status"] == "unknown_beneficiary"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("✓", name)
