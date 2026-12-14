"""
Latency of the full system on this machine: the agent with the model on Ollama and the mock bank.

Runs the first N golden-test conversations through the agent and times every turn.
A turn that calls the model is timed separately from a turn the code handles alone
(a yes/no confirmation), so the model time is not mixed with near-zero turns.

Run (Ollama running, model bank-assistant registered):
  python eval/latency.py            # 20 conversations
  python eval/latency.py --n 100    # the whole golden test
Writes eval/results/latency.json and prints a summary.
"""
import argparse, json, os, platform, statistics, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from src.agent.agent import BankAgent
from src.model_backends import ollama_backend

MODEL = os.environ.get("OLLAMA_MODEL", "bank-assistant")
GOLDEN = os.path.join(ROOT, "data", "golden", "golden_test.jsonl")


def pct(values, p):
    s = sorted(values)
    return s[min(len(s) - 1, round(p / 100 * (len(s) - 1)))]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20)
    args = ap.parse_args()

    with open(GOLDEN, encoding="utf-8") as f:
        convs = [json.loads(line) for line in f if line.strip()][: args.n]
    fn = ollama_backend(MODEL, timeout=600)
    fn("<|im_start|>user\nهلا<|im_end|>\n<|im_start|>assistant\n")  # load the model; not timed

    model_secs, code_secs = [], []
    for c in convs:
        agent = BankAgent(fn)
        for t in c["turns"]:
            t0 = time.perf_counter()
            turn = agent.handle(t["user"])
            dt = time.perf_counter() - t0
            (model_secs if turn.get("model_called") else code_secs).append(dt)

    out = {
        "model": MODEL,
        "machine": {"system": platform.system(), "release": platform.release(),
                    "processor": platform.processor(), "cpu_count": os.cpu_count()},
        "conversations": len(convs),
        "model_turns": len(model_secs),
        "code_only_turns": len(code_secs),
        "model_turn_seconds": {"mean": round(statistics.mean(model_secs), 2),
                               "median": round(statistics.median(model_secs), 2),
                               "p95": round(pct(model_secs, 95), 2),
                               "max": round(max(model_secs), 2)},
        "code_only_turn_seconds_mean": round(statistics.mean(code_secs), 3) if code_secs else None,
    }
    with open(os.path.join(ROOT, "eval", "results", "latency.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    m = out["model_turn_seconds"]
    print(f"{out['conversations']} conversations | {out['model_turns']} model turns: "
          f"mean {m['mean']} s, median {m['median']} s, p95 {m['p95']} s | "
          f"{out['code_only_turns']} code-only turns: mean {out['code_only_turn_seconds_mean']} s")


if __name__ == "__main__":
    main()
