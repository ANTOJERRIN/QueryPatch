# QueryPatch — SQLite Query Repair

**QueryPatch is a Qwen3.5-2B LoRA adapter that repairs read-only SQLite 3 queries and explains the changes.**

[Download on Hugging Face](https://huggingface.co/jerru2007/QueryPatch-Qwen3.5-2B-SQLite) · [Download on Kaggle](https://www.kaggle.com/models/antojerrin/querypatch) · [Model card](docs/MODEL_CARD.md)

Built with Adaption AutoScientist for the [HackCulture Adaptive Intelligence Challenge](https://hackculture.io/hackathons/adaptive-intelligence-challenge). Both hosts publish the adapter and configuration under Apache 2.0. The adapter runs alongside the public Qwen3.5-2B base with Transformers and PEFT.

## Benchmark

| Five held-out SQLite cases | Public Qwen base | QueryPatch adapter |
| --- | ---: | ---: |
| Correct SQL result and valid response | 1/5 | 2/5 |
| Valid four-field JSON response | 3/5 | 5/5 |

The QueryPatch column uses the [December 2 adapter](https://huggingface.co/jerru2007/QueryPatch-Qwen3.5-2B-SQLite/tree/c38d24802480f0291e6f70cbcd106d4f767ed22d). Both models preserved duplicates in the set-operation case. QueryPatch also repaired Boolean precedence. It missed window partitioning and NULL-safe join semantics, and its recursive query exceeded the SQLite evaluator's instruction budget. These results describe five cases under matched decoding settings. [Base report](reports/base_heldout_score.json) · [Adapter report](reports/tuned_heldout_score.json)

## Example repair

Give QueryPatch a SQLite schema, the intended result, a candidate query, and any error message. It returns a JSON object with a status, suggested SQL, explanation, and error type.

The held-out Boolean-precedence example asks for reviewed, high-priority dispatches in either the east or west region. The candidate query mistakenly accepted every east-region dispatch. QueryPatch returned this repair, formatted for readability.

```sql
SELECT id FROM dispatches
WHERE region = 'east' AND priority = 'high' AND reviewed = 1
UNION ALL
SELECT id FROM dispatches
WHERE region = 'west' AND priority = 'high' AND reviewed = 1
ORDER BY id;
```

The scorer uses fictional SQLite databases. Review generated SQL before using it with a live database. [Recorded model output](reports/tuned_heldout_predictions.jsonl)

## Open the web workbench

Start the minimal SQLite repair frontend with Python 3.10 or newer.

```sh
python serve_querypatch.py
```

Open [localhost:3000](http://127.0.0.1:3000). Example mode replays the recorded Adaption response for the built-in dispatch query. For custom queries, install the inference dependencies and download an Adaption adapter as described below, then start the server with the adapter directory:

```sh
python serve_querypatch.py --adapter adapter
```

Enter the schema, intended result, current query, and optional SQLite error. The workbench displays suggested SQL or a clarification, with the explanation and verification status. Live requests send text to local inference. The workbench never runs submitted SQL or schema definitions.

## Repair a local SQLite query

Use the inference dependencies and an Adaption-trained adapter directory from the reproduction instructions below. Run against a local SQLite file you can read.

```sh
python repair_sqlite.py app.db --adapter adapter \
  --intent 'Return the names of active customers' \
  --sql 'SELECT full_name FROM customers WHERE active = 1' \
  --error 'no such column: full_name'
```

QueryPatch sends the schema and your inputs to local inference. It does not send table rows or the optional `--bindings` values to the model. The database is opened read-only. The command returns the adapter's four response fields plus `validation`:

| Status | Meaning |
| --- | --- |
| `compiled_readonly` | SQLite compiled one read-only query against the current schema. Query execution and result correctness require separate verification. |
| `rejected` | SQLite or the read-only policy rejected the proposal. The command reports the reason and exits with status 1. |
| `not_applicable` | The model asked for clarification and supplied no SQL. |

Use `--bindings '[1]'` for positional parameters or `--bindings '{"active": 1}'` for named parameters. The same command works with a local Adaption export. Hugging Face also hosts the [December 5 export](https://huggingface.co/jerru2007/QueryPatch-Qwen3.5-2B-SQLite/tree/9e574e4922a500b7e2a8a36e33ae883cc8eecb0d). The recorded benchmark above used the December 2 adapter.

## Repair a query in Python source

Use Python 3.12 or newer. At an application query site, use
`execute_with_capture(connection, "SELECT full_name FROM customers", on_failure=save_failure)`
from `repair_source` in place of `connection.execute`. The callback receives
the file, line, SQL, and SQLite error. Save that object as a local JSON file.
The original SQLite exception still reaches the application.

```sh
python repair_source.py failure.json --repo /path/to/app \
  --database /path/to/test.db --intent 'List customer names' --adapter adapter \
  --test python -m unittest discover
```

Use a test database with the app's schema. The command checks the proposed query
with SQLite and runs your chosen test command in a temporary copy of the
committed Git tree. Include a test that checks the affected query's results.
Add `--apply` before `--test` to update the original source after checks pass.
The JSON report contains the proposed repair, test result, and any unresolved
reason. Deploy applied edits through your normal application workflow.

The captured line must contain a unique matching Python string literal.
Dynamically built SQL, writes, and failures without a captured query site
require developer review. Tests must run from the committed tree with the app's
test dependencies and use test data.

## Queue repairs from a running Python app

On Linux or macOS, give the app and the worker a shared private queue directory.
Set up a callback for the intended result at each instrumented query site.

```python
from repair_source import execute_with_capture
from repair_worker import failure_sink

record_failure = failure_sink("/var/lib/myapp/querypatch", intent="List customer names")

def customer_names(connection):
    return execute_with_capture(
        connection, "SELECT full_name FROM customers", on_failure=record_failure
    ).fetchall()
```

Run the worker on demand or from a scheduler. It processes a batch of pending
failures and prints the paths of its JSON reports.

```sh
python repair_worker.py /var/lib/myapp/querypatch --repo /path/to/app \
  --database /path/to/test.db --adapter adapter --test python -m unittest discover
```

The worker loads the local model on the first repair and reuses it for the batch.
Reports under `reports/` can be opened in the workbench when its report viewer
is installed. The worker tests proposals without editing the app checkout.
To apply an approved repair, pass its matching event under `processed/` to
`repair_source.py` with `--apply` and the same intent and test settings. The
source command reruns the checks before editing. Queue one app and test configuration per
directory. Use `--bindings` for a batch that shares the same test bindings.
Capture includes SQL text and the SQLite error. Keep the queue and reports
private and use placeholders for sensitive SQL values.

## Reproduce the comparison

Replay the stored outputs with Python 3.10 or newer and SQLite support. Run the commands from the repository root.

```sh
python score_heldout.py self-check
python score_heldout.py score reports/base_heldout_predictions.jsonl --model public-qwen --output reports/replay_base.json
python score_heldout.py score reports/tuned_heldout_predictions.jsonl --model querypatch --output reports/replay_tuned.json
```

Add `--rubric` to either scoring command for a versioned breakdown of missing or invalid responses, incorrect repair or clarification decisions, and per-fixture execution or result failures. The benchmark counts remain the same. A SQL repair earns a pass only when the returned columns and row values match every fixture, including duplicate rows and order. Explanation quality requires manual review.

To generate fresh outputs, install the inference dependencies and download the adapter. The recorded run used Python 3.12, PyTorch 2.15.0+cpu, Transformers 5.25.0, and PEFT 0.22.0.

```sh
python -m pip install torch transformers peft huggingface_hub
hf download jerru2007/QueryPatch-Qwen3.5-2B-SQLite --revision c38d24802480f0291e6f70cbcd106d4f767ed22d adapter_config.json adapter_model.safetensors --local-dir adapter
python run_querypatch.py reports/heldout_prompts.jsonl reports/fresh_base.jsonl
python run_querypatch.py reports/heldout_prompts.jsonl reports/fresh_tuned.jsonl --adapter adapter
```

The runner uses the same pinned public Qwen revision and greedy decoding for both variants. To use files from Kaggle, download the Transformers variation and pass the directory containing its `adapter_config.json` and `adapter_model.safetensors` to `--adapter`. [Model card and checkpoint provenance](docs/MODEL_CARD.md)

## Check an application’s SQLite connection

Run this after your backend initializes its real SQLite connection. Use `expect_readonly=True` for a connection intended only for reads and `False` for a writer.

```python
from audit_connection import audit_connection

report = audit_connection(connection, expect_readonly=True)
for check in report["checks"]:
    if check["status"] != "pass":
        print(check["check"], check["remediation"])
```

The report checks foreign key enforcement, trusted-schema configuration, and query-only mode for connections intended for reads. It shows the observed and expected setting for each check. It runs locally without model inference, reading application rows, or changing settings. The findings cover this connection at the time of the check. Application authorization, filesystem access, and SQL construction need their own review.

## Training and data

- Adaption AutoScientist trained the LoRA adapter on **1,440** controlled examples across 12 SQLite repair patterns with no augmentation.
- The controlled dataset includes **288** development pairs that share structure and templates with training. Reference queries passed **4,752** SQLite fixture checks against expected results produced by Python.
- The original **6,000** generated examples were audited and preserved for review. The controlled dataset supplied the training examples.
- AutoScientist reported a 79.8% platform gain. The five-case benchmark above reports executed SQL results and JSON format compliance.

## Project files

| Path | Contents |
| --- | --- |
| [run_querypatch.py](run_querypatch.py) | Inference with and without the adapter |
| [score_heldout.py](score_heldout.py) | Five held-out cases, fixture checks, and scoring |
| [score_grounded.py](score_grounded.py) | Template-based development suite |
| [data/grounded/](data/grounded/) | Controlled training data and development cases |
| [data/raw/](data/raw/) | Generated examples preserved for audit |
| [reports/](reports/) | Prompts, raw outputs, scores, and platform checkpoint |
| [docs/BUILD_STATUS.md](docs/BUILD_STATUS.md) | Build history and evaluation limits |

`python querypatch.py self-check` runs the original smoke suite. `python verify_raw_findings.py` replays two reviewed dataset issues. The model and its surrounding tools were developed with AI assistance.

## Contributors

- OpenAI Codex — contributed to the code in collaboration with the project owner.
