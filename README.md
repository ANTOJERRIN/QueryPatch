# QueryPatch — SQLite Query Repair

**QueryPatch helps learners and developers find mistakes in SQLite queries and understand how to fix them.**

This product is being built using **[Adaption](https://adaptionlabs.ai/)** as part of the **Adaptive Intelligence Challenge hosted on [HackCulture](https://hackculture.io/)**. Adaption is used for generating and processing training data, and AutoScientist model training.

## The problem

A SQL query can run without an error and still return the wrong answer. Common causes include missing values, incorrect joins, duplicate rows, and mistakes in counting or grouping.

QueryPatch aims to make these problems easier to spot and explain.

## How it works

You provide:

1. Your table structure.
2. A short description of the result you want.
3. The SQL query you want to check.
4. An error message, if you have one.

QueryPatch suggests a corrected read-only query and explains the change. If the request is unclear, it asks a specific question instead of guessing.

For example:

```sql
-- A comparison with NULL does not find missing scores:
SELECT name FROM people WHERE score = NULL;

-- Use IS NULL:
SELECT name FROM people WHERE score IS NULL;
```

Suggested queries need review before use. The current workbench does not execute them against a user's database.

## Progress so far

As of **1 December 2026**:

- Built a baseline query-repair workbench in Adaption.
- Audited 6,000 generated examples and identified data-quality issues.
- Created a separate controlled dataset with **1,440 training pairs** and **288 development pairs** across 12 repair patterns.
- Checked reference queries in **4,752 database-fixture executions**, comparing SQL results with independently calculated Python results.
- Uploaded the training data and completed its Adaptive Data processing job in Adaption.

**The first custom-model training run completed successfully in Adaption:** Qwen3.5 2B with LoRA, three epochs, and the original 1,440 verified completions. Extra augmentation is disabled. The active AutoScientist voucher quoted 0 credits; the balance after launch is 625 credits. The dashboard reports a 79.8% gain; this platform metric has not been independently verified on our development suite. No custom checkpoint has been exported or released yet. The fixture checks validate reference examples, not model accuracy.

The controlled dataset shares its table structure and repair patterns across training and development. Broader testing is still needed.

## What comes next

- Inspect the completed run and record the exact output checkpoint.
- Collect predictions from the named base model and the trained model with matching settings.
- Compare both using the held-out development fixtures.
- Export and revalidate rewritten data before considering it for later training.
- Prepare reproducible results and model-release documentation.

## Built with

- **Adaption:** dataset generation, Adaptive Data processing, and the baseline interface.
- **HackCulture:** the platform hosting the Adaptive Intelligence Challenge.
- **Python and SQLite:** local data checks and executable query tests.
- **AI-assisted development:** implementation and documentation support.

## Run the project checks

Use Python 3.10 or newer with SQLite support. All scripts use the Python standard library; no API keys or extra packages are needed for the offline checks. Run these commands from the repository root:

```sh
python querypatch.py self-check
python audit_dataset.py
python verify_raw_findings.py
python build_grounded_data.py
python score_grounded.py self-check
python score_grounded.py export
```

The generator recreates the controlled training data and checks its reference answers. The scorer's self-check uses reference answers and deliberately broken queries; it does not evaluate a trained model.

To evaluate actual saved model responses, use one JSON object per line:

```json
{"id":"an-id-from-dev_prompts.jsonl","output":{"status":"fixed","corrected_sql":"SELECT ...;","explanation":"...","error_type":"..."}}
```

```sh
python score_grounded.py score predictions.jsonl --model "exact-model-and-revision" --output reports/base_score.json
```

Missing predictions count as failures. Unknown or duplicate IDs are rejected. The current scorer checks output format and query results on fictional fixtures; it does not grade explanation quality.

## Repository contents

| Location | Contents |
| --- | --- |
| `querypatch.py` | Original eight-case SQLite smoke evaluator |
| `build_grounded_data.py` | Reproducible controlled dataset generator and fixture checks |
| `score_grounded.py` | Development-prompt export and saved-prediction scoring |
| `audit_dataset.py` | Structural and SQL compilation audit of raw exports |
| `verify_raw_findings.py` | Two executable checks of reviewed raw-data errors |
| `data/raw/` | Original generated exports; review required before training |
| `data/grounded/` | Training/development pairs, fixtures, prompts, and manifest |
| `reports/` | Audit findings and the recorded platform checkpoint |
| `screenshots/` | Screenshots of the dataset work in Adaption |
| [`docs/BUILD_STATUS.md`](docs/BUILD_STATUS.md) | Current progress and limitations |

The Adaption-hosted workbench is separate from these offline tools. This repository does not yet contain a standalone web-app implementation, a trained checkpoint, or model-accuracy results.

QueryPatch is a work in progress. Trained weights and model-release documentation will be added after training and evaluation.

## Latest build evidence

![Adaption dashboard showing QueryPatch training success](screenshots/training_success_2026-12-01.png)

The screenshot records the platform status and its reported gain. It does not establish independent test accuracy. A copy of the saved LinkedIn post text and its publication status is in [docs/LinkedIn_Draft_2026-12-01.md](docs/LinkedIn_Draft_2026-12-01.md).
