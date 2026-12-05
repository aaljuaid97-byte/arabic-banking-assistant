# Arabic Banking Assistant — المساعد المصرفي العربي

NLP course project (Topic 1). A customer writes in MSA or Saudi dialect; a fine-tuned
**Qwen3-4B-Instruct-2507** (QLoRA) turns the message into a JSON tool call, a clarification
question, a rejection of invalid values, or a no-tool reply. The model runs inside an agent with
10 mock banking tools, FAQ retrieval (based on SAB's public FAQ), and a confirmation step
enforced in code before any transfer.

> Full plan and fixed decisions: [`docs/PROJECT_SPEC.md`](docs/PROJECT_SPEC.md)

## Status

| Step | Status |
|---|---|
| 1. Tools + mock bank | ✅ |
| 2. SAB FAQ + BM25 retrieval | ✅ (manual verification of entries in progress) |
| 3. Golden test (committed before training) | ⏳ |
| 4–12. Data, agent, baseline, training, evaluation, app, delivery | ⏳ |

## Repository layout

```
src/tools/      tool schemas, validation, mock bank
src/faq/        BM25 retriever over the FAQ
faq/            SAB-based FAQ (our own wording, source URL per entry)
tests/          unit tests
docs/           project spec
```

## Quick check

```bash
python tests/test_tools.py
python tests/test_faq.py
```

## Team

| Member | Contribution |
|---|---|
| aaljuaid97-byte | Everything (solo project) |
