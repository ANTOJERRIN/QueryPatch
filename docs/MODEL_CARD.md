---
language:
- en
base_model: Qwen/Qwen3.5-2B
base_model_relation: adapter
library_name: peft
pipeline_tag: text-generation
license: apache-2.0
tags:
- sqlite
- sql
- lora
---

# QueryPatch Qwen3.5-2B SQLite Repair

QueryPatch is a LoRA adapter trained to repair read-only SQLite 3 queries. Give it the schema, the intended result, the candidate query, and the SQLite error message if one is available. It returns a JSON object with `status`, `corrected_sql`, `explanation`, and `error_type`. When a required detail is missing, it can return `needs_clarification` with a null `corrected_sql`.

## Training

The adapter was trained through Adaption AutoScientist for the HackCulture Adaptive Intelligence Challenge. The supervised training set contains 1,440 English instruction examples generated from 12 hand-authored SQLite repair templates. Training used the original controlled completions, with zero domain or diversity augmentation. LoRA rank was 16, alpha was 32, and training ran for three epochs at a learning rate of 0.00005.

The export recorded the training provider's base identifier as `togethercomputer/Qwen3.5-2B` without a revision. The release configuration points to the public Qwen checkpoint used for local inference. The [December 2 adapter weights](https://huggingface.co/jerru2007/QueryPatch-Qwen3.5-2B-SQLite/tree/c38d24802480f0291e6f70cbcd106d4f767ed22d) match the Adaption export byte for byte (SHA-256 `7c87f88fe292408faac1bbd08b9b0a6af729ee568ba797a896dad4799eb34549`).

## Evaluation

AutoScientist displayed a 79.8% gain for this run. That is the platform’s metric. The independent comparison uses identical prompts, deterministic decoding, and the same base revision for both model variants. The scorer validates the JSON response contract and compares query results with expected rows in fictional SQLite databases. The five-case held-out suite uses separately authored schema structures. The 288-case development suite shares templates with training. Explanation quality requires manual review.

| Held-out SQLite cases | Public Qwen base | QueryPatch adapter |
| --- | ---: | ---: |
| Correct result and valid response | 1/5 | 2/5 |
| Valid four-field JSON response | 3/5 | 5/5 |

Both models preserved duplicate rows in the set-operation case. QueryPatch also fixed the Boolean-precedence case. Its window-partition and NULL-safe join repairs returned incorrect rows, and the recursive-query case exceeded the SQLite evaluator's instruction budget. These results apply to the five cases and the documented decoding configuration. See the repository's [reproduction instructions](../README.md#reproduce-the-comparison), [base report](../reports/base_heldout_score.json), and [adapter report](../reports/tuned_heldout_score.json).

## Usage and limitations

Load the adapter alongside the public Qwen base with Transformers and PEFT. The evaluation used bfloat16, greedy decoding, thinking disabled, and a 512-token completion limit.

```python
import torch
from peft import PeftModel
from transformers import AutoModelForImageTextToText, AutoTokenizer

base = "Qwen/Qwen3.5-2B"
revision = "15852e8c16360a2fea060d615a32b45270f8a8fc"
tokenizer = AutoTokenizer.from_pretrained(base, revision=revision)
model = AutoModelForImageTextToText.from_pretrained(
    base, revision=revision, dtype=torch.bfloat16
)
model = PeftModel.from_pretrained(
    model, "jerru2007/QueryPatch-Qwen3.5-2B-SQLite"
).eval()
```

The adapter is intended for English instructions and SQLite 3. Review suggested SQL before using it with a live database. Training coverage is narrow, and a query can agree with the test fixtures while still failing on other data.

[Current Hugging Face release](https://huggingface.co/jerru2007/QueryPatch-Qwen3.5-2B-SQLite) · [Kaggle release](https://www.kaggle.com/models/antojerrin/querypatch) · [Base model card and license](https://huggingface.co/Qwen/Qwen3.5-2B) · [HackCulture challenge](https://hackculture.io/hackathons/adaptive-intelligence-challenge)
