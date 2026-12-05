"""
تجهيز البيانات الخارجية (يشتغل على Colab لأنه يحتاج إنترنت + مكتبة datasets).

  python data/prepare/prepare_external.py inspect   # فحص البيانات + تصدير جدول ربط تصنيفات ArBanking77
  python data/prepare/prepare_external.py build     # كتابة الأمثلة بصيغة المشروع

المخرجات في data/processed/:
  afc_report.json            تقرير Arabic_Function_Calling (تكرار، تداخل train/test، اللهجات)
  afc.jsonl                  ~1500 مثال بصيغتنا مع قائمة أدوات لكل مثال
  arbanking_label_map.csv    الربط الآلي لكل تصنيف (المعتمد: data/prepare/arbanking_label_map_reviewed.csv)
  arbanking.jsonl            ~1000 مثال بصيغتنا
"""
import csv, json, os, random, re, sys
from collections import Counter, defaultdict
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from src.text_utils import normalize_ar
from src.tools.schemas import TOOLS

OUT = os.path.join(ROOT, "data", "processed")
os.makedirs(OUT, exist_ok=True)
R = random.Random(13)


# =====================================================================
# Arabic_Function_Calling
# =====================================================================
def load_afc():
    from datasets import load_dataset
    return load_dataset("HeshamHaroon/Arabic_Function_Calling")


MIN_FN_ROWS = 50                                       # دوال بأقل من 50 سطر = أخطاء في البيانات
CONFLICTING_FNS = {"transfer_money", "convert_currency"}  # نفس مجال أدواتنا لكن بمعاملات مختلفة → تلخبط النموذج


def infer_schemas(rows):
    """الداتا ما فيها تعريف أدوات: نستنتجه من المعاملات المستخدمة مع كل دالة."""
    keys, types, counts, domains = defaultdict(Counter), defaultdict(dict), Counter(), {}
    for r in rows:
        if not r["requires_function"] or not r["function_name"]:
            continue
        try:
            args = json.loads(r["arguments"]) if isinstance(r["arguments"], str) else (r["arguments"] or {})
        except json.JSONDecodeError:
            continue
        f = r["function_name"]; counts[f] += 1; domains[f] = r.get("domain") or "general"
        for k, v in args.items():
            keys[f][k] += 1
            t = "number" if isinstance(v, (int, float)) and not isinstance(v, bool) else ("boolean" if isinstance(v, bool) else "string")
            types[f][k] = t if types[f].get(k, t) == t else "string"
    schemas = {}
    for f, n in counts.items():
        if n < MIN_FN_ROWS or f in CONFLICTING_FNS:
            continue
        props = {k: {"type": types[f][k]} for k in keys[f]}
        req = [k for k, c in keys[f].items() if c / n >= 0.9]
        schemas[f] = {"name": f, "description": f"{domains[f]}: {f.replace('_', ' ')}",
                      "parameters": {"type": "object", "properties": props, "required": req}}
    return schemas


def afc_inspect(ds):
    tr, te = ds["train"], ds["test"]
    norm_tr = [normalize_ar(q) for q in tr["query_ar"]]
    norm_te = set(normalize_ar(q) for q in te["query_ar"])
    dup = len(norm_tr) - len(set(norm_tr))
    overlap = sum(1 for q in set(norm_tr) if q in norm_te)
    rep = {"train_rows": len(tr), "test_rows": len(te), "train_exact_duplicates": dup,
           "train_test_exact_overlap": overlap, "dialects": dict(Counter(tr["dialect"])),
           "requires_function": dict(Counter(tr["requires_function"])), "functions": dict(Counter(tr["function_name"]))}
    json.dump(rep, open(os.path.join(OUT, "afc_report.json"), "w"), ensure_ascii=False, indent=1)
    print("AFC:", {k: v for k, v in rep.items() if k != "functions"})
    print("functions:", len(rep["functions"]))
    return rep


def afc_build(ds, n=1500, no_tool_share=0.15):
    rows = [r for r in ds["train"]]
    schemas = infer_schemas(rows)
    seen, by_d = set(), defaultdict(list)
    for r in rows:                                    # إزالة التكرار
        k = normalize_ar(r["query_ar"])
        if k in seen or not r["query_ar"].strip():
            continue
        seen.add(k)
        if r["requires_function"] and r["function_name"] not in schemas:
            continue
        by_d[(str(r["dialect"]).lower(), bool(r["requires_function"]))].append(r)
    # أولوية: خليجي ثم فصحى ثم باقي اللهجات
    weights = {"gulf": 0.5, "msa": 0.3}
    picked = []
    for need_fn, share in ((True, 1 - no_tool_share), (False, no_tool_share)):
        quota = int(n * share)
        dialects = sorted({d for d, f in by_d if f == need_fn})
        others = [d for d in dialects if d not in weights]
        plan = {d: int(quota * weights.get(d, 0.2 / max(1, len(others)))) for d in dialects}
        for d, q in plan.items():
            pool = by_d[(d, need_fn)]; R.shuffle(pool); picked += pool[:q]
    convs, fn_names = [], list(schemas)
    for i, r in enumerate(picked):
        d = str(r["dialect"]).lower()
        if r["requires_function"]:
            args = json.loads(r["arguments"]) if isinstance(r["arguments"], str) else r["arguments"]
            exp = {"action": "tool_call", "tool": r["function_name"], "arguments": args}
            tools = [schemas[r["function_name"]]] + [schemas[f] for f in (lambda pool: R.sample(pool, min(5, len(pool))))([f for f in fn_names if f != r["function_name"]])]
        else:
            exp = {"action": "no_tool"}
            tools = [schemas[f] for f in R.sample(fn_names, min(6, len(fn_names)))]
        if R.random() < 0.3:                          # أحياناً نخلط أدوات البنك عشان النموذج يتعلم يختار من قوائم مختلطة
            tools += R.sample(TOOLS, 3)
        R.shuffle(tools)
        convs.append({"id": f"A{i+1:05d}", "source": "arabic_function_calling", "dialect": d,
                      "case_type": "valid_call" if r["requires_function"] else "no_tool",
                      "tools": tools, "turns": [{"user": r["query_ar"], "expected": exp}]})
    with open(os.path.join(OUT, "afc.jsonl"), "w", encoding="utf-8") as f:
        for c in convs: f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print(f"afc.jsonl: {len(convs)} | dialects {dict(Counter(c['dialect'] for c in convs))} | {dict(Counter(c['case_type'] for c in convs))}")


# =====================================================================
# ArBanking77 — ربط التصنيفات بأدواتنا
# =====================================================================
STOLEN_KW = ["سرق", "مسروق"]
LOST_KW = ["مفقود", "فقدان", "ضايع", "ضاع"]
COMPLAINT = ["لم ", "خاطئ", "فشل", "رفض", "مرفوض", "معلق", "مكرر", "لا تعمل", "لا يعمل", "ابتلاع", "استرداد", "ارجاع", "غير معروف", "غير صحيح", "اضافي"]
CUR_WORDS = {"USD": ["دولار"], "EUR": ["يورو"], "GBP": ["استرليني", "باوند"], "AED": ["درهم"], "KWD": ["دينار كويتي"], "EGP": ["جنيه مصري"]}


def map_label(label: str) -> str:
    l = normalize_ar(label)
    if "بطاق" in l and any(k in l for k in STOLEN_KW + LOST_KW):
        return "block_card"
    if "هاتف" in l and any(k in l for k in STOLEN_KW + LOST_KW):
        return "ticket:app"
    if any(normalize_ar(k) in l for k in COMPLAINT):
        if "تحويل" in l or "حوال" in l: return "ticket:transfer"
        if any(k in l for k in ["بطاق", "دفع", "صراف", "سحب", "نقد"]): return "ticket:card"
        if any(k in l for k in ["رصيد", "ايداع", "تعبئه", "شحن"]): return "ticket:account"
        return "ticket:other"
    if "سعر الصرف" in l or ("سعر" in l and "صرف" in l and "رسوم" not in l):
        return "exchange"
    return "faq"


def arb_inspect():
    from datasets import load_dataset
    ds = load_dataset("SinaLab/ArBanking77")
    tr = ds["train"]
    cnt = Counter(tr["label"])
    path = os.path.join(OUT, "arbanking_label_map.csv")
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(["label", "rows", "mapped_to", "example"])
        for lab, n in cnt.most_common():
            ex = next(t for t, l in zip(tr["text"], tr["label"]) if l == lab)
            w.writerow([lab, n, map_label(lab), ex])
    print(f"ArBanking77 train rows: {len(tr)} | labels: {len(cnt)} | splits: { {k: len(v) for k, v in ds.items()} }")
    print("mapping:", dict(Counter(map_label(l) for l in cnt)))
    print(f"label map: {path}")


def arb_build(per_label=14):
    from datasets import load_dataset
    tr = load_dataset("SinaLab/ArBanking77")["train"]
    p = os.path.join(ROOT, "data", "prepare", "arbanking_label_map_reviewed.csv")   # الجدول بعد المراجعة اليدوية
    if not os.path.exists(p):
        sys.exit("arbanking_label_map_reviewed.csv not found")
    overrides = {r["label"]: r["mapped_to"] for r in csv.DictReader(open(p, encoding="utf-8"))}
    missing = set(tr["label"]) - set(overrides)
    if missing:
        sys.exit(f"labels not in reviewed map: {missing}")
    by_label = defaultdict(list)
    for t, l in zip(tr["text"], tr["label"]):
        by_label[l].append(t)
    convs = []
    for lab, texts in by_label.items():
        m = overrides.get(lab, map_label(lab))
        if m == "skip":
            continue
        R.shuffle(texts)
        for t in texts[:per_label]:
            if m.startswith("block_card"):
                nl = normalize_ar(lab)
                stolen = any(k in nl for k in STOLEN_KW); lost = any(k in nl for k in LOST_KW)
                reason = None if (stolen and lost) else ("stolen" if stolen else ("lost" if lost else None))
                if ":" in m:                               # سبب محدد في الجدول، مثل block_card:suspicious
                    reason = m.split(":")[1]
                args = {"reason": reason} if reason else {}
                missing = ["card_type"] + ([] if reason else ["reason"])
                exp = {"action": "clarify", "tool": "block_card", "arguments": args, "missing": missing}
            elif m.startswith("ticket:"):
                exp = {"action": "tool_call", "tool": "open_support_ticket", "arguments": {"category": m.split(":")[1], "description": t}}
            elif m == "exchange":
                found = [c for c, ws in CUR_WORDS.items() if any(w in t for w in ws)]
                exp = ({"action": "tool_call", "tool": "get_exchange_rate", "arguments": {"from_currency": found[0], "to_currency": "SAR"}}
                       if len(found) == 1 else {"action": "clarify", "tool": "get_exchange_rate", "arguments": {"to_currency": "SAR"}, "missing": ["from_currency"]})
            else:
                exp = {"action": "tool_call", "tool": "search_faq", "arguments": {"query": t}}
            convs.append({"id": f"B{len(convs)+1:05d}", "source": "arbanking77", "dialect": "msa_or_levantine",
                          "case_type": exp["action"] if exp["action"] != "tool_call" else "valid_call",
                          "label": lab, "turns": [{"user": t, "expected": exp}]})
    with open(os.path.join(OUT, "arbanking.jsonl"), "w", encoding="utf-8") as f:
        for c in convs: f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print(f"arbanking.jsonl: {len(convs)} | {dict(Counter(c['turns'][0]['expected'].get('tool', c['turns'][0]['expected']['action']) for c in convs))}")


if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else "inspect"
    if step == "inspect":
        afc_inspect(load_afc()); arb_inspect()
    elif step == "build":
        afc_build(load_afc()); arb_build()
