---
base_model: Qwen/Qwen3-4B-Instruct-2507
library_name: peft
license: apache-2.0
language:
- ar
tags:
- function-calling
- tool-use
- arabic
- saudi-dialect
- banking
- qlora
- unsloth
---

# Qwen3-4B Arabic Banking Assistant (LoRA)

A LoRA adapter for [Qwen/Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) that turns a bank customer's
message in Modern Standard Arabic or Saudi dialect into one JSON decision for an agent with 10 banking tools.
Made for a university NLP course project. Code, data pipeline and evaluation:
https://github.com/aaljuaid97-byte/arabic-banking-assistant

GGUF versions (Q8_0, Q4_K_M) for Ollama / llama.cpp: https://huggingface.co/aaljuaid97/qwen3-4b-arabic-banking-gguf

## Output

The model outputs the decision only, never a reply to the customer:

```json
{"action": "tool_call", "tool": "<name>", "arguments": {...}}
{"action": "clarify", "missing": ["<arg>"]}
{"action": "reject", "invalid": ["<arg>"]}
{"action": "no_tool"}
```

The prompt must be built exactly as in training: `src/prompting.py` (`system_prompt`, `history_messages`, `to_chatml`) in the repository.
It contains the rules and the tool list. Use greedy decoding and stop at `<|im_end|>`.

Rules learned from the data: transfer currency defaults to SAR; "price of X" means X→SAR; account type and period are never assumed;
yes/no confirmations are handled by the system, not the model.

## Training

| | |
|---|---|
| Method | QLoRA with Unsloth, 4-bit base (`unsloth/Qwen3-4B-Instruct-2507-unsloth-bnb-4bit`) |
| LoRA | r = 16, alpha = 32, dropout 0, all attention and MLP projections (33M trainable parameters, 0.81%) |
| Optimisation | lr 2e-4, cosine, 15 warmup steps, batch 2 × grad accum 8, 2 epochs, 514 steps, fp16 |
| Loss | on the JSON decision only (prompt tokens masked), no packing |
| Hardware | one Colab T4, 2 h 29 min |
| Loss (train / validation) | step 200: 0.029 / 0.026 · step 400: 0.013 / 0.022 · step 514: 0.013 / 0.021 |

Data: 4,110 examples from 3,308 conversations (Saudi templates, Arabic_Function_Calling, ArBanking77 sample).
See the dataset card in the repository: `docs/DATASET_CARD.md`.

## Evaluation

Hand-written golden test, committed before training: 100 conversations (60 Saudi, 40 MSA), 151 scored model turns.

| | Turn correct | Saudi | MSA |
|---|---|---|---|
| Base model + strong prompt + 5 examples | 59.6% | 52.6% | 71.4% |
| This adapter (4-bit base) | 92.7% | 90.5% | 96.4% |
| GGUF Q8_0 | 90.1% | 88.4% | 92.9% |

50 turns wrong→right and 0 right→wrong against the base model (exact McNemar p < 0.0001).
Weakest case: invalid values that should be rejected, 77.8% (few rejection examples in training, 4.7%).
In the full agent with GGUF Q8_0: 93% task success over 100 conversations, 0 transfers without confirmation.

## Limitations

- Trained and tested on a mock bank with 10 tools; not tested with real customers or real banking systems.
- Amounts written in words ("بمية وخمسين") are sometimes misread, more often after GGUF conversion.
- Requests about another person ("كم رصيد فهد؟") may be answered with the user's own data.
- The golden test and the Saudi templates were written by the same author; part of the gain may come from matching that style.
- Only Saudi (Najdi vocabulary) and MSA were evaluated.
- Must run behind code that validates arguments and confirms money movements. Do not let it execute actions on its own.
