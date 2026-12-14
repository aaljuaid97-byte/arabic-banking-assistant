# Dataset card — training data and golden test

Training data is built by code, not stored in the repository: `notebooks/03_train.ipynb` runs
`data/prepare/prepare_external.py build`, `data/prepare/saudi_templates.py --n 1500 --seed 7` and
`data/prepare/build_training_set.py`. The same seeds give the same files.

## Task

One customer message plus the conversation so far plus a tool list → one JSON decision
(`tool_call`, `clarify`, `reject` or `no_tool`). Confirmations ("ايه" / "لا") are handled by the system and appear in the
history as `{"system": "executed"}` or `{"system": "cancelled"}`.

## Sources

| Source | License | Used | How |
|---|---|---|---|
| Saudi templates (`data/prepare/saudi_templates.py`), written for this project | same as this repository | 1,500 conversations → 1,477 after the leakage check | Najdi vocabulary (ابي، وش، وين، الحين، خلها، ايه) plus MSA; 85% Saudi; 73% multi-turn; 108 code-switched messages (e.g. «ابي اسوي transfer لفهد»). Case mix: valid call 30%, missing arguments 25%, invalid values 15%, transfer with confirmation 15%, FAQ 8%, no tool 7% |
| [HeshamHaroon/Arabic_Function_Calling](https://huggingface.co/datasets/HeshamHaroon/Arabic_Function_Calling) | Apache 2.0 | 1,285 examples from the train split | 45,729 rows, of which 7,831 duplicates (17%) and 456 overlap its own test split. Duplicates removed, its test split not used, functions with fewer than 50 rows dropped, and two functions that conflict with our tools (transfer_money, convert_currency) dropped. Each example keeps its own tools plus 5 distractors and 3 of our bank tools. Dialects: Gulf 639, MSA 386, Egyptian 87, Levantine 87, Maghrebi 86 |
| [SinaLab/ArBanking77](https://huggingface.co/datasets/SinaLab/ArBanking77), public sample | CC BY-SA 4.0 ([LICENSE](https://github.com/SinaLab/ArBanking77/blob/main/LICENSE) in SinaLab's GitHub repository; the Hub page states none). Paper: Jarrar et al., 2023 | 913 examples | 77 banking intents in MSA and Palestinian dialect, no arguments. Each intent mapped by hand to one of our tools (search_faq 545, open_support_ticket 341, get_exchange_rate 14, block_card 13); 19 of the 77 automatic mappings were changed after review (`data/prepare/arbanking_label_map_reviewed.csv`) |

ShareAlike: CC BY-SA 4.0 requires that material adapted from ArBanking77 is shared under the same licence. Our adapted
material is the reviewed intent-to-tool map (`data/prepare/arbanking_label_map_reviewed.csv`) and the 913 training
examples built from it; we release both under CC BY-SA 4.0, with attribution to SinaLab, Birzeit University. The rest of
this repository keeps its own licence. We do not redistribute the ArBanking77 sample itself; `data/prepare` downloads it.

## Leakage check against the golden test

`data/prepare/leakage.py`: character 5-gram Jaccard similarity between every training message and every golden-test message of
4 words or more. Any conversation with a message at 0.6 or above is removed. Result: 23 of 3,698 conversations removed, all from the
templates. Run after the golden test was committed (2026-12-09), before training.

Messages under 4 words are skipped by that check, so a golden conversation made only of short messages could still appear
whole. `data/prepare/exact_overlap.py` (added on 2026-12-14, after training) compares whole conversations with the templates
regenerated with the training seed: one golden conversation, G028 («كم رصيدي؟» → «الجاري»), is identical to template T00166.
Without G028 the scores barely move: B 92.7% → 92.6%, GGUF Q8_0 90.1% → 89.9%, full system 93.0% → 92.9%
(`eval/results/exact_overlap.json`). The check covers the templates only; the two public datasets were checked by
`leakage.py` alone.

## Final split (by conversation, 90/10)

| | Conversations | Examples (model turns) | tool_call | clarify | reject | no_tool |
|---|---|---|---|---|---|---|
| Train | 3,308 | 4,110 | 3,382 | 335 | 195 | 198 |
| Validation | 367 | 464 | 378 | 33 | 22 | 31 |

Tokens per example (prompt + decision): median 832, 95th percentile 910, max 1,040. None removed by the 2,048 limit.

## Golden test (`data/golden/golden_test.jsonl`)

100 conversations written by hand (60 Saudi, 40 MSA), 177 turns, 61 multi-turn, 151 turns scored on the model.
Cases: valid call 25, missing arguments 20, invalid values 15, transfer with confirmation 15, FAQ 15, no tool 10.
Written by Ali Aljuaid and reviewed by Ali Aljuaid and Muteb Al-Mutairi: two full passes, 4 days apart, committed before any
training. No agreement rate was recorded. `data/golden/validate_golden.py` checks counts, consistency and FAQ ids.

## SAB FAQ (`faq/sab_faq.jsonl`)

61 questions based on SAB's public FAQ pages, rewritten in our own words (not copied), each with its source URL and the date checked
(2026-12-05). 30 checked against the Arabic page, 31 against the English page; 11 corrections made during the check.

## Known issues

- 8 template turns contain «بنك بنك الرياض» and 4 MSA sentences are labelled Saudi (found in a 30-conversation sample review).
  Left as they are so the repository matches the data the model was trained on.
- Rejection examples are 4.7% of the training data; invalid values are the weakest case after training.
- The templates and the golden test share an author and rules.
- ArBanking77 is Palestinian and MSA, not Saudi; it was used for intent coverage only.
