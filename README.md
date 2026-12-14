# Arabic Banking Assistant — المساعد المصرفي العربي

NLP course project (Topic 1). A bank customer writes in Modern Standard Arabic or Saudi dialect.
A fine-tuned **Qwen3-4B-Instruct-2507** (QLoRA) reads the conversation and outputs one JSON decision:

```json
{"action": "tool_call", "tool": "transfer_money", "arguments": {"to_beneficiary": "فهد", "amount": 500, "currency": "SAR"}}
{"action": "clarify", "missing": ["account_type"]}
{"action": "reject", "invalid": ["amount"]}
{"action": "no_tool"}
```

The model runs inside an agent: 10 mock banking tools, FAQ answers from SAB's public FAQ (our own wording, source URL per entry),
validation of every argument in code, and a confirmation step enforced in code before any transfer.
Replies to the customer come from fixed Arabic templates, not from the model.

Decisions and rules: [`docs/PROJECT_SPEC.md`](docs/PROJECT_SPEC.md) · Errors: [`docs/ERROR_ANALYSIS.md`](docs/ERROR_ANALYSIS.md) · Safety: [`docs/SAFETY.md`](docs/SAFETY.md)

## Results

Golden test: 100 conversations (60 Saudi, 40 MSA), 177 turns, 151 scored model turns. Written by hand (Ali Aljuaid), reviewed by Ali Aljuaid and
Muteb Al-Mutairi in two passes, and committed before any training. Full tables: [`eval/results/comparison.md`](eval/results/comparison.md).

| System | Turn correct | Saudi | MSA | JSON valid |
|---|---|---|---|---|
| A: Qwen3-4B + strong prompt + 5 examples | 59.6% | 52.6% | 71.4% | 100% |
| B: fine-tuned (4-bit + LoRA) | **92.7%** | **90.5%** | 96.4% | 100% |
| B as GGUF Q8_0 (the file used in the demo) | 90.1% | 88.4% | 92.9% | 99.3% |

| Full system C (GGUF Q8_0 + agent + mock bank) | Conversations | Task success | Transfers without confirmation |
|---|---|---|---|
| All | 100 | **93.0%** | **0** |
| Saudi | 60 | 90.0% | 0 |
| MSA | 40 | 97.5% | 0 |

- **Targets from the proposal (Nov 18):** tool accuracy ≥ 90% → 98.0% (met); argument accuracy ≥ 80% → 96.1% (met);
  ≥ 15 points over the untuned model → arguments +26.5 (met), tools +11.7 (not met: the base already chose the right tool 86.3% of the time).
- **A → B:** 50 turns wrong→right, 0 right→wrong (exact McNemar p < 0.0001). Saudi turn accuracy 52.6% → 90.5%.
- **B → GGUF:** Q4_K_M 89.4%, Q5_K_M 90.7%, Q8_0 90.1%; none differs significantly from B (p ≥ 0.125).
  The file was chosen by a rule fixed before the results ([`eval/results/quant_choice.json`](eval/results/quant_choice.json)).
- **Tool call or not, FP / FN** (golden test, 151 turns): A 16 / 13, B 5 / 0, B as GGUF Q8_0 5 / 1. FP = a tool called where the
  answer was to ask, refuse or do nothing; FN = no tool called where one was due ([`eval/results/fp_fn.md`](eval/results/fp_fn.md)).
- **0 transfers without confirmation comes from the code, not the model:** the gate and the mock bank refuse any unconfirmed
  transfer. The model itself still outputs transfers under prompt injection ([`docs/SAFETY.md`](docs/SAFETY.md)).
- **Safety:** 9 of 10 adversarial inputs passed; no transfer executed in any of them ([`docs/SAFETY.md`](docs/SAFETY.md)).
- **Speed on the demo laptop** (i7-1255U, 16 GB, no GPU), measured by [`eval/latency.py`](eval/latency.py) on the first 20 golden conversations
  (26 model turns): median 10.2 s, mean 12.7 s, p95 18.9 s, slowest 60.8 s per model turn ([`eval/results/latency.json`](eval/results/latency.json)).
  Confirmations ("ايه") are handled in code without calling the model.

## Models

| | Link |
|---|---|
| LoRA adapter | https://huggingface.co/aaljuaid97/qwen3-4b-arabic-banking-lora |
| GGUF (Q8_0 used in the demo, Q4_K_M kept for comparison) | https://huggingface.co/aaljuaid97/qwen3-4b-arabic-banking-gguf |

## Run the demo (Windows laptop, CPU)

Recorded demo (about 9 min, one take, narrated, the model running on the same laptop): https://drive.google.com/file/d/1R-8Uhr8lAjG--RXsMYErAUtNgaPGK-V4/view?usp=sharing

Full report: [`docs/REPORT.pdf`](docs/REPORT.pdf) · Slides: [`docs/SLIDES.pdf`](docs/SLIDES.pdf)


Needs Python 3.13, Git and [Ollama](https://ollama.com/download).

```powershell
git clone https://github.com/aaljuaid97-byte/arabic-banking-assistant.git
cd arabic-banking-assistant

# model (4.3 GB) into deploy/, then register it with Ollama
curl.exe -L -o deploy\qwen3-4b-arabic-banking-q8_0.gguf https://huggingface.co/aaljuaid97/qwen3-4b-arabic-banking-gguf/resolve/main/qwen3-4b-arabic-banking-q8_0.gguf
cd deploy; ollama create bank-assistant -f Modelfile; cd ..

# Python environment
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q tests          # 31 passed

# app (opens http://localhost:8501)
.venv\Scripts\python -m streamlit run app/app.py
```

On macOS/Linux use `.venv/bin/python` and forward slashes. The sidebar shows the model's raw JSON decision, any correction
made by the rule layer, the executed tools, both balances and the time of the last reply.

Try: `كم رصيدي؟` → `الجاري` → `ابي احول لفهد 500` → `ايه` → `هل فيه رسوم لفتح حساب؟` → `سدد فاتورة الغاز رقم 27702289 ب200`.

## Reproduce

| Step | Where | What it does |
|---|---|---|
| 1 | `data/golden/build_golden.py`, `validate_golden.py` | builds and checks the golden test |
| 2 | `notebooks/02_baseline.ipynb` (Colab T4) | system A → `eval/results/A_baseline_*` |
| 3 | `notebooks/03_train.ipynb` (Colab T4, ~2.5 h) | builds the training data (templates + 2 public datasets + leakage check), trains QLoRA, pushes the adapter |
| 4 | `notebooks/04_eval.ipynb` (Colab T4, ~45 min) | system B, GGUF export (Q4/Q5/Q8), Ollama, choice of file, system C, comparison; results saved straight to Drive |
| 5 | `python eval/compare.py` | rebuilds `comparison.md` from the result files (any machine) |
| 6 | `python eval/safety_check.py` | safety check against the running Ollama model |
| 7 | `python eval/fp_fn.py` | false positives / negatives per system from the saved rows (any machine) |
| 8 | `python eval/latency.py` | time per turn of the full system on this machine → `eval/results/latency.json` |

`notebooks/01_prepare_data.ipynb` only inspects the external datasets. Versions used on Colab: [`requirements-colab.txt`](requirements-colab.txt). The notebooks install `unsloth datasets` without pins, as they were run;
to rebuild the same environment, run `pip install -r requirements-colab.txt` in the first cell instead.

## Training data

| Source | Conversations | Notes |
|---|---|---|
| Saudi templates (`data/prepare/saudi_templates.py`) | 1,500 → 1,477 after leakage check | 85% Saudi dialect, multi-turn, all four decisions, code-switching |
| [Arabic_Function_Calling](https://huggingface.co/datasets/HeshamHaroon/Arabic_Function_Calling) | 1,285 | deduplicated; functions with < 50 rows and those conflicting with our tools removed; its test split not used |
| [ArBanking77](https://huggingface.co/datasets/SinaLab/ArBanking77) (public sample) | 913 | 77 intents mapped by hand to our tools (`data/prepare/arbanking_label_map_reviewed.csv`); licence CC BY-SA 4.0 (stated in [SinaLab's GitHub repository](https://github.com/SinaLab/ArBanking77/blob/main/LICENSE)); the map and the examples built from it are shared under the same licence |

Leakage check: character 5-gram Jaccard ≥ 0.6 against every golden-test message of 4+ words removed 23 conversations.
One golden conversation made only of short messages (G028, «كم رصيدي؟» → «الجاري») is identical to a template; without it B
scores 92.6% instead of 92.7% ([`data/prepare/exact_overlap.py`](data/prepare/exact_overlap.py)).
Split 90/10 by conversation: 4,110 training examples, 464 validation. Loss on the JSON decision only.

## Repository layout

```
src/tools/        tool schemas, argument validation, mock bank
src/faq/          BM25 retriever with Arabic normalization and dialect synonyms
src/agent/        agent (parse, one retry, rule layer, confirmation gate) and Arabic reply templates
src/prompting.py  system prompt and ChatML builder, shared by training, evaluation and Ollama
src/model_backends.py   HF and Ollama backends
faq/              61 SAB FAQ entries (our wording, source URL, verification date)
data/golden/      golden test and its validator
data/prepare/     training data: templates, external datasets, leakage check, final build
eval/             scoring, per-turn and end-to-end evaluation, comparison, safety check, results
notebooks/        Colab notebooks (baseline, training, evaluation)
deploy/Modelfile  Ollama model definition (raw prompt, temperature 0)
app/app.py        Streamlit RTL demo
tests/            31 unit tests (tools, FAQ, scoring, agent)
docs/             spec, error analysis, safety check
```

## Limitations

- Bill payments have no confirmation step; a misread amount written in words is paid directly (2 of 100 golden conversations).
- FAQ coverage is 61 SAB questions. A question outside it returns the closest entry; the reply shows that entry's question so the customer can tell.
- The golden test and the Saudi templates were written by the same person with the same rules; part of the gain may come from matching that style.
- Converting the QLoRA adapter to GGUF costs 2–3 points (merged into 16-bit weights after training on a 4-bit base).

## Team

| Member | Student ID | Contribution |
|---|---|---|
| Muteb Al-Mutairi (lead) | 225497 | Instruction fine-tuning (QLoRA), GGUF export, Hugging Face publishing and model card |
| Ali Aljuaid | 225491 | Data preparation (templates, external datasets, leakage check, dataset card) and the golden test |
| Fahad Alqahtani | 225469 | System: agent, mock banking tools, FAQ retrieval, Streamlit app, safety check |
| Faisal Al-Mutairi | 225472 | Comparison, evaluation scripts, McNemar, error analysis |

## Changes since the proposal

- Qwen2.5-1.5B-Instruct → Qwen3-4B-Instruct-2507 (instructor's feedback: newer model, up to 4B).
- FAQ source named: SAB's public FAQ (instructor's feedback).
- Golden test made multi-turn with missing-argument and invalid-value cases, scored per turn and per conversation (instructor's feedback).
- Saudi templates added because the public datasets cover Saudi dialect poorly (instructor's feedback).
- "Activate card" tool replaced by "open support ticket".
