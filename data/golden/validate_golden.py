"""
فحص الاختبار الذهبي:
  - 100 محادثة، 60 سعودي / 40 فصحى، والتوزيع حسب نوع الحالة كما في docs/PROJECT_SPEC.md
  - كل expected متسق مع قواعد الأدوات (validate_call)
  - كل سؤال FAQ متوقع موجود في ملف ساب
  - يحسب final_state بمحاكاة البنك الوهمي ويكتبه في الملف
تشغيل: python data/golden/validate_golden.py
"""
import json, os, sys
from collections import Counter
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from eval.scoring import check_expected_consistency, simulate_gold, is_system_turn

PATH = os.path.join(ROOT, "data", "golden", "golden_test.jsonl")
EXPECTED_TYPES = {"valid_call": 25, "missing_args": 20, "invalid_values": 15,
                  "transfer_confirm": 15, "faq": 15, "no_tool": 10}
EXPECTED_DIALECT = {"saudi": 60, "msa": 40}


def main():
    convs = [json.loads(l) for l in open(PATH, encoding="utf-8") if l.strip()]
    faq_ids = {json.loads(l)["id"] for l in open(os.path.join(ROOT, "faq", "sab_faq.jsonl"), encoding="utf-8")}
    errors = []

    if len(convs) != 100: errors.append(f"count={len(convs)} (expected 100)")
    if Counter(c["case_type"] for c in convs) != Counter(EXPECTED_TYPES):
        errors.append(f"case_type distribution {dict(Counter(c['case_type'] for c in convs))}")
    if Counter(c["dialect"] for c in convs) != Counter(EXPECTED_DIALECT):
        errors.append(f"dialect distribution {dict(Counter(c['dialect'] for c in convs))}")
    ids = [c["id"] for c in convs]
    if len(set(ids)) != len(ids): errors.append("duplicate ids")
    users = [t["user"] for c in convs for t in c["turns"]]
    dup = [u for u, n in Counter(users).items() if n > 1]

    for c in convs:
        if not c["turns"] or is_system_turn(c["turns"][0]["expected"]):
            errors.append(f"{c['id']}: first turn must be a model turn")
        for i, t in enumerate(c["turns"]):
            for e in check_expected_consistency(t["expected"]):
                errors.append(f"{c['id']} turn {i+1}: {e}")
            fid = t["expected"].get("expected_faq")
            if fid and fid not in faq_ids:
                errors.append(f"{c['id']} turn {i+1}: unknown FAQ {fid}")
        try:
            c["final_state"] = simulate_gold(c)
        except ValueError as ex:
            errors.append(f"{c['id']}: {ex}"); continue
        transfers_expected = sum(1 for t in c["turns"] if t["expected"].get("system") == "confirm" and not t["expected"].get("bank_error"))
        transfers_done = sum(1 for x in c["final_state"] if x["tool"] == "transfer_money")
        if transfers_expected != transfers_done:
            errors.append(f"{c['id']}: {transfers_expected} confirms but {transfers_done} transfers executed (funds/beneficiary?)")

    n_turns = sum(len(c["turns"]) for c in convs)
    n_model = sum(1 for c in convs for t in c["turns"] if not is_system_turn(t["expected"]))
    multi = sum(1 for c in convs if len(c["turns"]) > 1)
    print(f"conversations: {len(convs)} | multi-turn: {multi} | turns: {n_turns} (model-scored: {n_model})")
    print("by type:", dict(Counter(c["case_type"] for c in convs)))
    print("by dialect:", dict(Counter(c["dialect"] for c in convs)))
    print("by type x dialect:", dict(Counter((c["case_type"], c["dialect"]) for c in convs)))
    print("expected actions:", dict(Counter(t["expected"].get("action", "system:" + t["expected"].get("system", "")) for c in convs for t in c["turns"])))
    if dup: print("note: repeated user messages (fine if intentional):", dup)

    if errors:
        print(f"\n{len(errors)} error(s):")
        for e in errors: print("  -", e)
        sys.exit(1)

    with open(PATH, "w", encoding="utf-8") as f:
        for c in convs:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print("\ngolden test valid, final_state written")


if __name__ == "__main__":
    main()
