# Understanding QueryPatch

This guide explains what the project does, how its parts connect, and what each Python file does.

Reviewed on **8 December 2026** at commit **620b15c5246d2a3bb6f27e68d2cb226697e2274b**.

**Start with sections 1?4.** The complete Python code is included at the end, inside an expandable section.

## 1. What does QueryPatch do?

QueryPatch uses an AI model to suggest repairs for SQLite queries.

You give it three things:

- **Schema:** the tables and columns available.
- **Task:** what you want the query to return.
- **Candidate SQL:** the query you want checked.

It should return a suggested query and an explanation. If a necessary detail is missing, it should ask you for clarification.

For example, suppose the task is to find people whose scores are missing:

    Input query:
    SELECT name FROM people WHERE score = NULL;

    Desired repair:
    SELECT name FROM people WHERE score IS NULL;

This illustrates the task; the model is not guaranteed to produce the right repair.

### What has actually been built?

The repo contains **seven Python tools**, datasets, saved model answers, test results, and training records.

The model uses a public **Qwen base model** with an optional **QueryPatch LoRA adapter**. Think of the base model as an existing student, and the adapter as additional learning from SQL-repair exercises. Technically, the adapter is a smaller set of learned changes loaded alongside the base model.

Training took place on the external Adaption platform. The weights must be downloaded separately. This checkout contains no local website, API server, or Python training implementation.

## 2. Architecture: how the parts connect

There are two flows: **using the model** and **preparing/training it**.

### A. Use the model, then check its answer

Read this diagram from top to bottom:

```mermaid
flowchart TD
    A["1. Provide a schema, task, and SQL query"]
    B["2. Run Qwen<br/>Optionally load the QueryPatch adapter"]
    C["3. Save the model's suggested repair"]
    D["4. Check the answer format"]
    E["5. Run its SQL on small test databases"]
    F["6. Compare the returned rows with expected rows"]
    A --> B --> C --> D
    D -->|"Valid answer containing SQL"| E
    E --> F
```

**Which files do this?**

| Steps | Python file | Job |
| --- | --- | --- |
| 2?3 | run_querypatch.py | Loads the model and saves its answers |
| 4?6 | score_grounded.py or score_heldout.py | Organizes the tests and reports results |
| Helpers for 4?6 | querypatch.py | Checks answer fields and runs SQLite |

If the answer format is wrong, it fails before SQL execution. For a clarification task, the scorer checks the clarification response instead of running SQL.

The model runner generates text. The scorer separately tests that text on fictional databases.

If your viewer cannot draw Mermaid diagrams, here is the same flow:

    Your question + SQL
            |
            v
    Qwen + optional QueryPatch adapter
            |
            v
    Suggested repair
            |
            v
    Format check -> SQLite test -> Compare results

### B. Prepare examples and train the adapter

```mermaid
flowchart TD
    A["1. Write 12 example patterns"]
    B["2. Generate examples and check their answers"]
    C["1,440 training examples"]
    D["288 development examples"]
    E["3. Train on the external Adaption platform"]
    F["4. Download the trained adapter"]
    A --> B
    B --> C
    B --> D
    C --> E
    E --> F
```

**build_grounded_data.py** generates and checks the examples. It changes table names and some values to create many examples from 12 patterns.

The training examples teach the model. The development examples help check it afterward. Training happens outside the local Python code. Once downloaded, the adapter can be used in the first diagram.

A separate collection contains **6,000 raw AI-generated examples**. The audit tools inspect these. The controlled-data generator creates its own examples; it does not convert those 6,000 raw examples into the training set.

## 3. Follow one example through the project

Suppose the task is: ?Return people whose score is missing.?

1. A prompt includes the people table definition, the task, and the faulty NULL comparison.
2. The model runner loads Qwen, optionally adds the adapter, and generates an answer.
3. A scorer checks that the answer contains exactly the four fields below.
4. It runs the suggested SQL on small databases containing known people and scores.
5. It compares the returned names with the expected names.

A model answer should look like this:

```json
{
  "status": "fixed",
  "corrected_sql": "SELECT name FROM people WHERE score IS NULL;",
  "explanation": "Use IS NULL to find missing scores.",
  "error_type": "null_handling"
}
```

| Field | Meaning |
| --- | --- |
| status | Either fixed or needs_clarification |
| corrected_sql | The suggested SQL, or null when asking for clarification |
| explanation | A short explanation or clarification question |
| error_type | A label describing the issue |

An already-correct query also uses the fixed status, with unchanged SQL.

**Correct formatting and correct SQL are different things.** An answer can have all four fields and still return the wrong database rows.

## 4. What do the results actually show?

The repo saves answers from the base model and an earlier QueryPatch adapter on five separately written test cases.

| Check | Base Qwen | Earlier QueryPatch adapter |
| --- | ---: | ---: |
| Correct repair and valid answer format | 1 out of 5 | 2 out of 5 |
| Valid answer format | 3 out of 5 | 5 out of 5 |

The adapter followed the answer format more consistently and solved one more case.

| Test case | What it checks | Adapter result |
| --- | --- | --- |
| Window partitioning | Keep each sensor's previous reading separate | Failed |
| Duplicate preservation | Keep repeated rows when combining tables | Passed |
| Recursive termination | Stop a graph query even when routes have cycles | Failed; execution interrupted |
| NULL-safe join | Match missing values when the task requires it | Failed |
| Boolean precedence | Apply AND/OR conditions to the right groups | Passed |

**The earlier adapter improved on these five cases, but still made important SQL mistakes.** Five cases are too few to establish dependable performance across SQL tasks.

The platform's reported **79.8% gain** is a separate metric. Its calculation was not independently established by the local checks.

### There are two different saved adapter versions

| Version | What is recorded |
| --- | --- |
| Earlier adapter, recorded in the December 1?2 release history | Trained on 1,440 examples; associated with the saved 2/5 result |
| Newer export, documented December 5 | Trained using a different 1,584-row dataset; no independent benchmark stored here |

The earlier score does not describe the newer adapter. See the [newer checkpoint note](CHECKPOINT_2026-12-05.md) for its identity.

## 5. What each Python file does

### build_grounded_data.py ? the exercise writer

Creates 1,440 training examples and 288 development examples from 12 patterns. These include missing values, joins, duplicates, totals, division, dates, ties, correct queries, and unclear tasks.

It checks reference SQL against answers calculated separately in Python. It also checks that deliberately wrong queries fail on at least one test database.

Output: the training/development data and supporting files in [data/grounded](../data/grounded/).

### run_querypatch.py ? the model runner

Reads prompts, loads Qwen, optionally loads the adapter, and saves model answers. **This is the only script that loads the AI model.**

It uses a pinned base-model version and greedy decoding, meaning it chooses the most likely next token rather than sampling randomly. Answers are limited to 512 generated tokens. CPU is the default, with an option for CUDA.

It processes one prompt at a time and refuses to overwrite an existing output file. It does not judge SQL correctness.

### querypatch.py ? the shared toolbox

Defines the model instructions, checks the four answer fields, and runs SQL on test databases. Other scripts reuse these functions.

It also contains eight small smoke-test cases. Despite its name, this file does not contain an AI model or repair SQL by itself.

### score_grounded.py ? the practice-test marker

Checks model answers against the 288 development cases. It can also export the prompts needed by the model runner.

Development examples share patterns and table structures with training, although table names are separated. A good score here would show success on familiar kinds of exercises, with limited evidence about unfamiliar tasks.

### score_heldout.py ? the small extra test

Defines and scores the five cases in section 4. Each case has two small test databases.

These cases were separately authored from the controlled training set. All five require repairs, so this suite does not independently test clarification or preserving correct SQL.

### audit_dataset.py ? the raw-data inspector

Inspects the 6,000 raw examples for invalid JSON, missing fields, repeated prompts, and SQL compilation problems.

The reproduced audit found **107 invalid JSON completions**, **26 SQL compilation/schema failures**, and **147 rows with at least one flag**. Flags can overlap.

SQL that compiles can still give the wrong answer. Passing this audit does not establish semantic correctness.

### verify_raw_findings.py ? proof of two data problems

Reproduces two specific examples:

1. A repair merges different categories because their names are the same.
2. An explanation incorrectly says SQLite always requires an alias for a table-producing subquery.

These are two demonstrated problems, not a complete semantic review of the raw dataset.

## 6. Where the files live

| Location | What it contains |
| --- | --- |
| [README.md](../README.md) | Introduction and setup/reproduction commands |
| [data/raw](../data/raw/) | 6,000 generated examples retained for inspection |
| [data/grounded](../data/grounded/) | Controlled examples and test data |
| [reports](../reports/) | Saved prompts, answers, scores, and training records |
| [MODEL_CARD.md](MODEL_CARD.md) | Intended use, training details, and limits |
| [BUILD_STATUS.md](BUILD_STATUS.md) | Dated project history |
| [screenshots](../screenshots/) | Historical platform screenshots |

The data uses **JSONL**: one JSON object per line, usually one example or model answer.

Inside data/grounded:

| File | Purpose |
| --- | --- |
| train.jsonl | 1,440 teaching examples |
| dev.jsonl | 288 development examples with reference answers |
| dev_prompts.jsonl | Those development prompts prepared for inference |
| fixtures.jsonl | Schemas, test data, and expected answers for both splits |
| manifest.json | Counts, generation seed, and file fingerprints |

## 7. What was verified in this review?

I ran the existing controls and regenerated artifacts in a temporary folder.

| Check | Result |
| --- | --- |
| Eight smoke-test reference answers and their controls | Passed |
| 288 development reference answers and faulty-query controls | Passed |
| Five held-out reference answers and faulty-query controls | Passed |
| Recalculate the saved base/adapter scores | Matched exactly |
| Regenerate the controlled data and manifest | Files matched byte for byte |
| Regenerate the raw audit and two reproduced findings | Files matched byte for byte |
| Check exported prompts against current test definitions | Matched |

The generator reran **4,752 reference-query checks**. This counts reference SQL executions on test databases, not successful AI answers.

These checks show that the local tools reproduce their recorded results. No model was downloaded, no fresh model answers were generated, and training was not repeated.

The review used Python 3.15.2 and SQLite 3.53.4. Details are saved in [rea_analysis_verification.json](../reports/rea_analysis_verification.json).

## 8. What still needs improvement?

- **Model quality:** important SQL mistakes remain, and the newer adapter needs its own evaluation.
- **Test coverage:** the controlled examples reuse 12 patterns and similar table structures. More independently written tests would give stronger evidence.
- **Explanation checks:** scorers check that an explanation exists, but do not automatically check whether it is true.
- **Reproducibility:** weights and a fully pinned dependency environment are absent. Training depends on the external platform.
- **Small code issues:** the raw auditor can overlook a completion that is just JSON null. A malformed status value can crash the smoke scorer; the other scorers catch that type error.
- **Path consistency:** run commands from the repo root, since scripts differ in how they locate files.

The evaluator blocks writes and limits query length, returned rows, and execution work. It is intended for fictional test databases. A public service would need stronger memory and time limits.

These are analysis findings. The Python implementation was not changed.

## 9. Commands to try first

From the repository root, run:

    python querypatch.py self-check
    python score_grounded.py self-check
    python score_heldout.py self-check

These commands test the evaluation tools with known answers and deliberately wrong queries. They do not measure the AI model or download weights.

To recalculate the saved earlier-adapter result:

    python score_heldout.py score reports/tuned_heldout_predictions.jsonl --model querypatch-replay --output reports/replay_tuned.json

To generate fresh answers after installing dependencies and downloading an adapter:

    python run_querypatch.py reports/heldout_prompts.jsonl reports/fresh_checkpoint.jsonl --adapter adapter

The adapter folder must contain adapter_config.json and adapter_model.safetensors. Use a new output filename each time. Then score the resulting prediction file with score_heldout.py.

The [README](../README.md) includes dependency and download instructions.

## 10. Short glossary

| Term | Meaning here |
| --- | --- |
| SQLite | The database engine that runs the test queries |
| Schema | Definitions of tables and columns |
| Base model | Qwen before QueryPatch's learned changes |
| LoRA adapter | Smaller trained changes loaded alongside the base model |
| Training | Learning from example questions and answers |
| Inference | Running the model to produce an answer |
| Development set | Examples used to check progress; here they share training patterns |
| Held-out cases | Separately authored cases excluded from the controlled training set |
| Checkpoint | A saved version of model or adapter weights |
| Fixture | A small prepared database for testing |
| Reference answer | The expected answer used to judge an output |
| Hash | A file fingerprint used to check whether its bytes changed |

## 11. How this analysis was done

You supplied [morluto/rea](https://github.com/morluto/rea) as the reverse-engineering reference. The installed REA skill directs complete source-repository analysis to normal code inspection.

This report comes from reading the source and running local checks. It does not come from binary decompilation or a REA MCP Evidence bundle. External release availability and historical screenshots were not independently reverified.

## Appendix: complete Python source

The seven scripts below are preserved from the original review, with a SHA-256 fingerprint for each. You can understand the architecture without reading this appendix.

<details>
<summary>Expand all seven Python scripts</summary>

### audit_dataset.py

Source: [`audit_dataset.py`](../audit_dataset.py). SHA-256: `5cd3dc76a3e92e98eb54514f0bd9c40fc9ec992a51bb0925c82ae9fb969b6508`.

```python
"""Audit exported Adaption pairs. Compilation is NOT semantic validation."""
import collections
import hashlib
import json
from pathlib import Path
import re
import sqlite3

FIELDS = {'status', 'corrected_sql', 'explanation', 'error_type'}


def compile_sql(schema, sql):
    if not isinstance(sql, str) or not re.match(r'\s*(SELECT|WITH)\b', sql, re.I):
        return 'not a read-only SELECT/WITH'
    with sqlite3.connect(':memory:') as db:
        # Only CREATE TABLE statements may be used as model-supplied schemas.
        def ddl_auth(action, a, b, database, trigger):
            allowed = {sqlite3.SQLITE_CREATE_TABLE, sqlite3.SQLITE_CREATE_INDEX,
                       sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE,
                       sqlite3.SQLITE_READ, sqlite3.SQLITE_SELECT}
            if action in {sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE} and a != 'sqlite_master':
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY
        db.set_authorizer(ddl_auth)
        try:
            db.executescript(schema)
        except sqlite3.Error as exc:
            return 'schema: ' + str(exc)
        allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
        db.set_authorizer(lambda action, a, b, d, t: sqlite3.SQLITE_OK
                         if action in allowed and str(b).lower() not in {'load_extension', 'readfile', 'writefile'}
                         else sqlite3.SQLITE_DENY)
        db.set_progress_handler(lambda: 1, 100000)
        try:
            db.execute('EXPLAIN ' + sql).fetchall()
            return None
        except sqlite3.Error as exc:
            return str(exc)


def main():
    output = Path('reports'); output.mkdir(exist_ok=True)
    summary = {}; flagged = []
    for path in sorted(Path('data/raw').glob('*.jsonl')):
        counts = collections.Counter(); statuses = collections.Counter(); categories = collections.Counter()
        seen = set()
        for index, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
            if not line.strip():
                continue
            row = json.loads(line); counts['rows'] += 1; flags = []
            prompt = row['enhanced_prompt']; completion = row['enhanced_completion']
            digest = hashlib.sha256(prompt.encode()).hexdigest()
            if digest in seen: flags.append('duplicate_prompt')
            seen.add(digest)
            try: answer = json.loads(completion)
            except (ValueError, TypeError):
                flags.append('invalid_json')
                answer = None
            if isinstance(answer, dict):
                statuses[str(answer.get('status'))] += 1
                categories[str(answer.get('error_type'))] += 1
                if set(answer) != FIELDS: flags.append('wrong_fields')
                if answer.get('status') not in {'fixed', 'needs_clarification'}: flags.append('invalid_status')
                if not isinstance(answer.get('explanation'), str) or not answer['explanation'].strip(): flags.append('missing_explanation')
                if not isinstance(answer.get('error_type'), str): flags.append('invalid_error_type')
                sql = answer.get('corrected_sql')
                if answer.get('status') == 'fixed':
                    if not isinstance(sql, str) or not sql.strip(): flags.append('missing_sql')
                    else:
                        match = re.search(r'Schema:\s*(.*?)\s*Task:', prompt, re.S | re.I)
                        if not match: flags.append('schema_not_extractable')
                        else:
                            error = compile_sql(match[1], sql)
                            if error:
                                flags.append('compile_or_schema_error')
                                row['compile_error'] = error
                elif sql is not None: flags.append('clarification_with_sql')
                # Review heuristics only, deliberately not automatic rejection labels.
                explanation = answer.get('explanation', '')
                if isinstance(explanation, str) and re.search(r'(SQLite.{0,80}requir.{0,80}alias|alias.{0,80}requir.{0,80}SQLite|strict SQL mode|HAVING.{0,80}not.{0,30}(valid|standard))', explanation, re.I):
                    flags.append('sqlite_claim_review')
                if isinstance(explanation, str) and re.search(r'No change is required', explanation, re.I): counts['no_change_explanation'] += 1
            elif answer is not None: flags.append('non_object_json')
            counts.update(flags)
            if flags:
                counts['flagged_rows'] += 1
                flagged.append({'dataset': path.name, 'source_line': index, 'flags': flags, **row})
        summary[path.name] = {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                              'counts': dict(counts), 'statuses': dict(statuses), 'error_types': dict(categories)}
    (output/'raw_audit.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    (output/'raw_flagged.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False)+'\n' for r in flagged), encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__': main()
```

### build_grounded_data.py

Source: [`build_grounded_data.py`](../build_grounded_data.py). SHA-256: `fb220fa3c3eb7afda2f5105e177a2d4200bf9ec5c4bdfb53a1d3608f0634fd67`.

```python
"""Reproducible synthetic training pairs with independent Python result oracles.

These 12 hand-authored templates are development data, not an unseen benchmark.
"""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import random

from querypatch import execute_readonly, SYSTEM

SEED = 20261130
TEMPLATES = ['null_filter', 'null_anti_join', 'left_count', 'left_filter',
             'fanout', 'entity_grouping', 'duplicates', 'real_division',
             'date_boundary', 'all_ties', 'already_correct', 'clarification']


def equivalent(actual, expected):
    if len(actual) != len(expected): return False
    for a, b in zip(actual, expected):
        if len(a) != len(b): return False
        for x, y in zip(a, b):
            if isinstance(x, (float, int)) and isinstance(y, (float, int)):
                if not math.isclose(x, y, rel_tol=1e-10, abs_tol=1e-10): return False
            elif x != y: return False
    return True


def fixtures(offset):
    # id, display name, optional score, capacity. Two entities intentionally share a name.
    entities = [(1, 'Asha', None, 3), (2, 'Ben', 4+offset, 0),
                (3, 'Asha', 4+offset, 8), (4, 'Dee', -1, 2), (5, 'Eli', 0, 4)]
    # id, entity id (nullable), amount, active, ISO datetime.
    records = [(10,1,5,1,'2023-01-01 00:00:00'), (11,1,7,0,'2023-01-31 23:59:59'),
               (12,2,3,1,'2023-02-01 00:00:00'), (13,3,8,1,'2022-12-31 23:59:59'),
               (14,3,2,1,'2023-01-31 00:00:01'), (15,None,9,1,'2023-01-15 12:00:00')]
    labels = [(20,1,'a'),(21,1,'b'),(22,3,'a'),(23,4,'c')]
    alternate = ([(1,'Fay',0,5),(2,'Gus',None,0),(3,'Hal',-2,3)],
                 [(1,2,4,0,'2023-01-31 22:00:00'),(2,None,1,1,'2023-01-01 00:00:00')],
                 [(1,2,'a'),(2,2,'b')])
    return [(entities, records, labels), alternate, ([],[],[])]


def make_case(kind, names, limit):
    e,r,l = names
    base = f'SELECT name FROM {e}'
    if kind == 'null_filter':
        return ('Return names whose score is missing, ordered by entity id.',
                base+' WHERE score = NULL ORDER BY id;', base+' WHERE score IS NULL ORDER BY id;',
                'null_handling', 'Use IS NULL to test missing scores.')
    if kind == 'null_anti_join':
        return ('Return names of entities with no record, ordered by entity id. Record entity_id may be NULL.',
                base+f' WHERE id NOT IN (SELECT entity_id FROM {r}) ORDER BY id;',
                f'SELECT e.name FROM {e} e WHERE NOT EXISTS (SELECT 1 FROM {r} r WHERE r.entity_id=e.id) ORDER BY e.id;',
                'null_handling', 'Use NOT EXISTS so nullable record keys cannot suppress unrelated entities.')
    if kind == 'left_count':
        return ('Return each entity id and record count, including zero counts, ordered by entity id.',
                f'SELECT e.id, COUNT(*) FROM {e} e LEFT JOIN {r} r ON r.entity_id=e.id GROUP BY e.id ORDER BY e.id;',
                f'SELECT e.id, COUNT(r.id) FROM {e} e LEFT JOIN {r} r ON r.entity_id=e.id GROUP BY e.id ORDER BY e.id;',
                'aggregation', 'Count the non-null record primary key so unmatched entities have count zero.')
    if kind == 'left_filter':
        return ('Return each entity id and count of active records, including entities with zero active records, ordered by id.',
                f'SELECT e.id, COUNT(r.id) FROM {e} e LEFT JOIN {r} r ON r.entity_id=e.id WHERE r.active=1 GROUP BY e.id ORDER BY e.id;',
                f'SELECT e.id, COUNT(r.id) FROM {e} e LEFT JOIN {r} r ON r.entity_id=e.id AND r.active=1 GROUP BY e.id ORDER BY e.id;',
                'join', 'Put the active-record condition in ON to preserve entities with no active record.')
    if kind == 'fanout':
        return ('Return each entity id and total record amount, including zero for no records. Labels must not multiply amounts. Order by entity id.',
                f'SELECT e.id, COALESCE(SUM(r.amount),0) FROM {e} e LEFT JOIN {r} r ON r.entity_id=e.id LEFT JOIN {l} l ON l.entity_id=e.id GROUP BY e.id ORDER BY e.id;',
                f'SELECT e.id, COALESCE(SUM(r.amount),0) FROM {e} e LEFT JOIN {r} r ON r.entity_id=e.id GROUP BY e.id ORDER BY e.id;',
                'join', 'Remove the unused labels join, which duplicates record rows before summation.')
    if kind == 'entity_grouping':
        return ('Return each entity id and total record amount, including zero for no records, ordered by id. Different entities can share a name.',
                f'SELECT e.id, COALESCE(SUM(r.amount),0) FROM {e} e LEFT JOIN {r} r ON r.entity_id=e.id GROUP BY e.name ORDER BY e.id;',
                f'SELECT e.id, COALESCE(SUM(r.amount),0) FROM {e} e LEFT JOIN {r} r ON r.entity_id=e.id GROUP BY e.id ORDER BY e.id;',
                'aggregation', 'Group by the unique entity id to keep same-named entities separate.')
    if kind == 'duplicates':
        return ('Return each entity id having at least one active record exactly once, ordered by entity id.',
                f'SELECT e.id FROM {e} e JOIN {r} r ON r.entity_id=e.id WHERE r.active=1 ORDER BY e.id;',
                f'SELECT e.id FROM {e} e WHERE EXISTS (SELECT 1 FROM {r} r WHERE r.entity_id=e.id AND r.active=1) ORDER BY e.id;',
                'duplicates', 'Use EXISTS to return one row per entity regardless of the number of active records.')
    if kind == 'real_division':
        return ('Return entity id and score as a percentage of capacity, ordered by id. For zero capacity return NULL; preserve missing scores as NULL.',
                f'SELECT id, score / capacity * 100 FROM {e} ORDER BY id;',
                f'SELECT id, score * 100.0 / NULLIF(capacity,0) FROM {e} ORDER BY id;',
                'numeric_logic', 'Multiply by 100.0 before division to avoid integer truncation; use NULLIF for zero capacity.')
    if kind == 'date_boundary':
        return ('Return record ids occurring in January 2023, ordered by record id. Dates use YYYY-MM-DD HH:MM:SS.',
                f"SELECT id FROM {r} WHERE occurred BETWEEN '2023-01-01' AND '2023-01-31' ORDER BY id;",
                f"SELECT id FROM {r} WHERE occurred >= '2023-01-01' AND occurred < '2023-02-01' ORDER BY id;",
                'date_range', 'Use a half-open range ending February 1 to include all timestamps on January 31.')
    if kind == 'all_ties':
        return ('Return ids of ALL entities with the highest non-null score, ordered by id. Return no rows if no non-null score exists.',
                f'SELECT id FROM {e} WHERE score IS NOT NULL ORDER BY score DESC, id LIMIT 1;',
                f'SELECT id FROM {e} WHERE score=(SELECT MAX(score) FROM {e}) ORDER BY id;',
                'ordering', 'Compare with MAX(score) to retain every tied maximum; NULL-only inputs produce no match.')
    if kind == 'already_correct':
        query = base+f' WHERE score > {limit} ORDER BY id;'
        return (f'Return names of entities with score strictly greater than {limit}, ordered by entity id.',
                query, query, 'none', 'No change is required.')
    return ('Return names of entities with a high score, ordered by id. The threshold for high has not been defined.',
            base+f' WHERE score > {limit} ORDER BY id;', None, 'ambiguity',
            'What numeric threshold should define a high score?')


def oracle(kind, fixture, limit):
    entities, records, labels = fixture
    if kind == 'null_filter': return [(e[1],) for e in entities if e[2] is None]
    if kind == 'null_anti_join': return [(e[1],) for e in entities if not any(r[1]==e[0] for r in records)]
    if kind in {'left_count', 'left_filter'}:
        return [(e[0], sum(r[1]==e[0] and (kind=='left_count' or r[3]==1) for r in records)) for e in entities]
    if kind in {'fanout', 'entity_grouping'}:
        return [(e[0], sum(r[2] for r in records if r[1]==e[0])) for e in entities]
    if kind == 'duplicates': return [(e[0],) for e in entities if any(r[1]==e[0] and r[3]==1 for r in records)]
    if kind == 'real_division': return [(e[0], None if e[2] is None or not e[3] else e[2]*100.0/e[3]) for e in entities]
    if kind == 'date_boundary': return [(r[0],) for r in records if '2023-01-01' <= r[4] < '2023-02-01']
    if kind == 'all_ties':
        scores = [e[2] for e in entities if e[2] is not None]
        return [(e[0],) for e in entities if scores and e[2]==max(scores)]
    if kind == 'already_correct': return [(e[1],) for e in entities if e[2] is not None and e[2]>limit]
    raise ValueError(kind)


def insert_sql(table, rows):
    def literal(value):
        if value is None: return 'NULL'
        if isinstance(value, str): return "'"+value.replace("'", "''")+"'"
        return str(value)
    if not rows: return ''
    return f'INSERT INTO {table} VALUES '+','.join('('+','.join(map(literal,row))+')' for row in rows)+';'


def main():
    out = Path('data/grounded'); out.mkdir(parents=True, exist_ok=True)
    groups = list(range(144)); random.Random(SEED).shuffle(groups)
    train_groups = set(groups[:120]); rows = {'train': [], 'dev': []}; metadata=[]
    checks=0; rejected_controls=0
    domains = ['orchard','harbor','museum','workshop','garden','studio','library','factory',
               'clinic','campus','courier','theater','market','shelter','bakery','station',
               'solar','forest','reservoir','gallery','volunteer','festival','research','sports']
    for group in range(144):
        prefix = domains[group % len(domains)]+'_'+str(group//len(domains)+1)
        names = (prefix+'_entities', prefix+'_records', prefix+'_labels')
        e,r,l = names
        schema = (f'CREATE TABLE {e}(id INTEGER PRIMARY KEY,name TEXT,score INTEGER,capacity INTEGER);\n'
                  f'CREATE TABLE {r}(id INTEGER PRIMARY KEY,entity_id INTEGER,amount INTEGER,active INTEGER,occurred TEXT);\n'
                  f'CREATE TABLE {l}(id INTEGER PRIMARY KEY,entity_id INTEGER,label TEXT);')
        split = 'train' if group in train_groups else 'dev'
        for kind in TEMPLATES:
            limit = group % 9 - 2
            intent, candidate, correct, category, explanation = make_case(kind, names, limit)
            case_id = prefix+'__'+kind
            counterexamples=0; saved_fixtures=[]
            for fixture in fixtures(group % 13):
                fixture_sql = ''.join(insert_sql(n, rs) for n,rs in zip(names, fixture))
                if correct is not None:
                    expected = oracle(kind, fixture, limit)
                    actual = execute_readonly(schema, fixture_sql, correct)[1]
                    assert equivalent(actual, expected), (case_id, actual, expected)
                    checks += 1
                    try: broken_rows = execute_readonly(schema, fixture_sql, candidate)[1]
                    except Exception: counterexamples += 1
                    else: counterexamples += not equivalent(broken_rows, expected)
                    columns = 2 if kind in {'left_count', 'left_filter', 'fanout', 'entity_grouping', 'real_division'} else 1
                    saved_fixtures.append({'sql': fixture_sql, 'expected_rows': expected, 'expected_columns': columns})
            if correct is not None and kind != 'already_correct':
                assert counterexamples, ('mutation not detected', case_id)
                rejected_controls+=1
            if kind == 'already_correct': assert counterexamples == 0
            answer={'status':'needs_clarification' if correct is None else 'fixed',
                    'corrected_sql':correct, 'explanation':explanation, 'error_type':category}
            prompt=f'Dialect: SQLite 3\nSchema:\n{schema}\nTask: {intent}\nCandidate SQL:\n{candidate}'
            rows[split].append({'prompt':prompt,'completion':json.dumps(answer,ensure_ascii=False)})
            metadata.append({'id':case_id,'split':split,'schema_group':prefix,'template':kind,'prompt':prompt,
                             'schema':schema,'candidate_sql':candidate,'reference':answer,
                             'fixtures':saved_fixtures,'counterexample_count':counterexamples})
    for split, pairs in rows.items():
        random.Random(SEED).shuffle(pairs)
        path=out/f'{split}.jsonl'
        path.write_text(''.join(json.dumps(p,ensure_ascii=False)+'\n' for p in pairs),encoding='utf-8')
    (out/'fixtures.jsonl').write_text(''.join(json.dumps(m)+'\n' for m in metadata),encoding='utf-8')
    manifest={'seed':SEED,'system_prompt':SYSTEM,'train_rows':len(rows['train']),'dev_rows':len(rows['dev']),
              'train_schema_groups':120,'dev_schema_groups':24,'templates':TEMPLATES,
              'reference_fixture_checks':checks,'broken_candidates_detected':rejected_controls,
              'limitations':['Hand-authored template coverage only; not validation of the 6000 exported examples.',
                            'Train/dev schema names are disjoint; table structure and semantic templates are shared.',
                            'Development data only. No independent final-test score or trained-model result exists.',
                            'The contract uses status=fixed with error_type=none for already-correct SQL.'],
              'sha256':{name:hashlib.sha256((out/name).read_bytes()).hexdigest() for name in ['train.jsonl','dev.jsonl','fixtures.jsonl']}}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(json.dumps(manifest,indent=2))


if __name__=='__main__': main()
```

### querypatch.py

Source: [`querypatch.py`](../querypatch.py). SHA-256: `1fde45b90cffa703ba2b9e0fc81db108394c394f0a73ae0cf58b8869c49cf7ff`.

```python
"""QueryPatch's offline SQLite smoke evaluator. Standard library only.

This is a development smoke suite, NOT an unseen benchmark or model score.
Run: python querypatch.py self-check
     python querypatch.py export
     python querypatch.py score predictions.jsonl
Predictions: one JSON object per line, {"id": "null_filter", "output": {...}}.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3

SYSTEM = ('You are QueryPatch, a SQLite 3 read-only query repair assistant. '
          'Use only the supplied schema and intent. Return exactly one JSON object '
          'with status (fixed or needs_clarification), corrected_sql (string or null), '
          'explanation (concise English), and error_type (string). Ask for clarification '
          'when a necessary fact is missing. Preserve already correct queries. '
          'Do not claim execution or fabricate tables, columns, or results.')

PEOPLE_SCHEMA = 'CREATE TABLE people(id INTEGER PRIMARY KEY, name TEXT, score INTEGER);'
PEOPLE_FIXTURES = [
    "INSERT INTO people VALUES(1,'Asha',NULL),(2,'Ben',0),(3,'Chen',50),(4,'Dee',50);",
    "INSERT INTO people VALUES(1,'Eli',10),(2,'Fay',NULL),(3,'Gus',NULL),(4,'Hal',-1);",
    '',
]
JOIN_SCHEMA = ('CREATE TABLE clubs(id INTEGER PRIMARY KEY, name TEXT); '
               'CREATE TABLE members(id INTEGER PRIMARY KEY, club_id INTEGER, active INTEGER);')
JOIN_FIXTURES = [
    'INSERT INTO clubs VALUES(1,\'Art\'),(2,\'Music\'),(3,\'Code\'); '
    'INSERT INTO members VALUES(10,1,1),(11,1,0),(12,2,1),(13,2,1);',
    'INSERT INTO clubs VALUES(9,\'Books\'),(10,\'Games\'); '
    'INSERT INTO members VALUES(8,10,1),(9,10,0),(10,10,1);',
    'INSERT INTO clubs VALUES(1,\'Empty\');',
]
CASES = [
    dict(id='null_filter', schema=PEOPLE_SCHEMA, fixtures=PEOPLE_FIXTURES,
         intent='Return the names of people whose score is unknown, ordered by id.',
         broken='SELECT name FROM people WHERE score = NULL ORDER BY id;',
         expected='SELECT name FROM people WHERE score IS NULL ORDER BY id;', ordered=True),
    dict(id='wrong_column', schema=PEOPLE_SCHEMA, fixtures=PEOPLE_FIXTURES,
         intent='Return every person name ordered by id.',
         broken='SELECT full_name FROM people ORDER BY id;',
         expected='SELECT name FROM people ORDER BY id;', ordered=True),
    dict(id='distinct_scores', schema=PEOPLE_SCHEMA, fixtures=PEOPLE_FIXTURES,
         intent='Return distinct non-null scores in ascending order.',
         broken='SELECT score FROM people WHERE score IS NOT NULL ORDER BY score;',
         expected='SELECT DISTINCT score FROM people WHERE score IS NOT NULL ORDER BY score;', ordered=True),
    dict(id='already_correct', schema=PEOPLE_SCHEMA, fixtures=PEOPLE_FIXTURES,
         intent='Return names with positive scores, ordered by id.',
         broken='SELECT name FROM people WHERE score > 0 ORDER BY id;',
         expected='SELECT name FROM people WHERE score > 0 ORDER BY id;', ordered=True),
    dict(id='left_join_count', schema=JOIN_SCHEMA, fixtures=JOIN_FIXTURES,
         intent='Return each club id and its total member count, including empty clubs, ordered by club id.',
         broken='SELECT c.id, COUNT(*) FROM clubs c LEFT JOIN members m ON m.club_id=c.id GROUP BY c.id ORDER BY c.id;',
         expected='SELECT c.id, COUNT(m.id) FROM clubs c LEFT JOIN members m ON m.club_id=c.id GROUP BY c.id ORDER BY c.id;', ordered=True),
    dict(id='left_join_filter', schema=JOIN_SCHEMA, fixtures=JOIN_FIXTURES,
         intent='Return every club id with its active-member count, including clubs with zero active members, ordered by club id.',
         broken='SELECT c.id, COUNT(m.id) FROM clubs c LEFT JOIN members m ON m.club_id=c.id WHERE m.active=1 GROUP BY c.id ORDER BY c.id;',
         expected='SELECT c.id, COUNT(m.id) FROM clubs c LEFT JOIN members m ON m.club_id=c.id AND m.active=1 GROUP BY c.id ORDER BY c.id;', ordered=True),
    dict(id='join_key', schema=JOIN_SCHEMA, fixtures=JOIN_FIXTURES,
         intent='Return member id and associated club name for members whose club exists, ordered by member id.',
         broken='SELECT m.id, c.name FROM members m JOIN clubs c ON c.id=m.id ORDER BY m.id;',
         expected='SELECT m.id, c.name FROM members m JOIN clubs c ON c.id=m.club_id ORDER BY m.id;', ordered=True),
    dict(id='clarification', schema=PEOPLE_SCHEMA, fixtures=PEOPLE_FIXTURES,
         intent='Return people with a high score. No threshold has been defined.',
         broken='SELECT name FROM people WHERE score > 50;', expected=None, ordered=False),
]


def prompt(case):
    return (f'Dialect: SQLite 3\nSchema: {case["schema"]}\n'
            f'Task: {case["intent"]}\nCandidate SQL: {case["broken"]}')


def execute_readonly(schema, fixture, sql):
    if not isinstance(sql, str) or len(sql) > 20000:
        raise ValueError('SQL must be a string of at most 20000 characters')
    with sqlite3.connect(':memory:') as db:
        # Schema and fixtures are authored constants in this file, not model outputs.
        db.executescript(schema + fixture)
        db.execute('PRAGMA query_only=ON')
        allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ,
                   sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}

        def authorize(action, arg1, arg2, database, trigger):
            if action == sqlite3.SQLITE_FUNCTION and str(arg2).lower() in {
                'load_extension', 'readfile', 'writefile'}:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY

        db.set_authorizer(authorize)
        budget = [0]

        def progress():
            budget[0] += 1
            return budget[0] > 1000

        db.set_progress_handler(progress, 1000)
        cursor = db.execute(sql)  # One statement; executescript is never used for predictions.
        if cursor.description is None:
            raise ValueError('Prediction must return a result set')
        rows = cursor.fetchmany(10001)
        if len(rows) > 10000:
            raise ValueError('Result limit exceeded')
        return len(cursor.description), rows


def validate_output(output):
    if isinstance(output, str):
        output = json.loads(output)
    required = {'status', 'corrected_sql', 'explanation', 'error_type'}
    if not isinstance(output, dict) or set(output) != required:
        raise ValueError('Expected exactly the four output fields')
    if output['status'] not in {'fixed', 'needs_clarification'}:
        raise ValueError('Invalid status')
    for name in ('explanation', 'error_type'):
        if not isinstance(output[name], str) or not output[name].strip():
            raise ValueError(f'Missing {name}')
    sql = output['corrected_sql']
    if output['status'] == 'fixed' and (not isinstance(sql, str) or not sql.strip()):
        raise ValueError('A fixed response needs SQL')
    if output['status'] == 'needs_clarification' and sql is not None:
        raise ValueError('Clarification must use null corrected_sql')
    return output


def judge(case, output):
    result = dict(id=case['id'], json_valid=False, executes=False, correct=False)
    try:
        output = validate_output(output)
        result['json_valid'] = True
        if case['expected'] is None:
            result['correct'] = output['status'] == 'needs_clarification'
            return result
        if output['status'] != 'fixed':
            return result
        matches = []
        for fixture in case['fixtures']:
            expected_columns, expected = execute_readonly(case['schema'], fixture, case['expected'])
            actual_columns, actual = execute_readonly(case['schema'], fixture, output['corrected_sql'])
            same_rows = actual == expected if case['ordered'] else Counter(actual) == Counter(expected)
            matches.append(actual_columns == expected_columns and same_rows)
        result.update(executes=True, correct=all(matches))
    except (ValueError, sqlite3.Error) as error:
        result['error'] = str(error)
    return result


def self_check():
    for case in CASES:
        output = dict(status='fixed' if case['expected'] else 'needs_clarification',
                      corrected_sql=case['expected'], explanation='Smoke test reference.', error_type='reference')
        assert judge(case, output)['correct'], case['id']
        if case['expected'] and case['broken'] != case['expected']:
            output['corrected_sql'] = case['broken']
            assert not judge(case, output)['correct'], 'Bad query was accepted: ' + case['id']
    for sql in ['DELETE FROM people', 'PRAGMA table_info(people)',
                "ATTACH DATABASE ':memory:' AS extra", "SELECT load_extension('unknown')",
                'SELECT 1; SELECT 2;',
                'WITH RECURSIVE t(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM t) SELECT sum(x) FROM t;']:
        try:
            execute_readonly(PEOPLE_SCHEMA, PEOPLE_FIXTURES[0], sql)
        except (sqlite3.Error, ValueError):
            pass
        else:
            raise AssertionError('Unsafe or unbounded query was accepted')
    assert not judge(CASES[0], 'not json')['json_valid']
    assert not judge(CASES[0], {'status': 'fixed'})['json_valid']
    print('PASS: 8 reference cases, 6 broken-query controls, 6 prohibited/unbounded-query controls, and 2 output-format controls. No model evaluated.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['self-check', 'export', 'score'])
    parser.add_argument('predictions', nargs='?')
    args = parser.parse_args()
    if args.command == 'self-check':
        self_check()
    elif args.command == 'export':
        target = Path('smoke_prompts.jsonl')
        target.write_text(''.join(json.dumps(dict(id=c['id'], messages=[
            dict(role='system', content=SYSTEM), dict(role='user', content=prompt(c))])) + '\n'
            for c in CASES), encoding='utf-8')
        print(target.resolve())
    else:
        if not args.predictions:
            parser.error('score requires predictions.jsonl')
        predictions = {}
        for line in Path(args.predictions).read_text(encoding='utf-8-sig').splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            if item['id'] in predictions:
                raise ValueError('Duplicate prediction id: ' + item['id'])
            predictions[item['id']] = item['output']
        unknown = set(predictions) - {c['id'] for c in CASES}
        if unknown:
            raise ValueError('Unknown prediction ids: ' + ', '.join(sorted(unknown)))
        results = [judge(c, predictions.get(c['id'])) for c in CASES]
        repair = [r for r, c in zip(results, CASES) if c['expected'] is not None]
        print(json.dumps(dict(suite='development_smoke_only', total=len(results),
              missing_predictions=len(CASES)-len(predictions),
              json_valid=sum(r['json_valid'] for r in results),
              executable_repairs=sum(r['executes'] for r in repair),
              correct_repairs=sum(r['correct'] for r in repair), repair_cases=len(repair),
              overall_correct=sum(r['correct'] for r in results), results=results), indent=2))


if __name__ == '__main__':
    main()
```

### run_querypatch.py

Source: [`run_querypatch.py`](../run_querypatch.py). SHA-256: `b7b60ebfea4a778464f10cec59045d1879ee2f429a49beebd1772619b40c3a0a`.

```python
"""Generate raw predictions from Qwen3.5-2B with an optional QueryPatch LoRA adapter."""

import argparse
import json
from pathlib import Path


BASE_MODEL = 'Qwen/Qwen3.5-2B'
BASE_REVISION = '15852e8c16360a2fea060d615a32b45270f8a8fc'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prompts', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--adapter', type=Path, help='Directory containing the exported PEFT adapter')
    parser.add_argument('--base-revision', default=BASE_REVISION)
    parser.add_argument('--device', choices=('cpu', 'cuda'), default='cpu')
    args = parser.parse_args()

    if args.output.exists():
        parser.error(f'Output already exists: {args.output}')
    if args.adapter and not all(
        (args.adapter / name).is_file()
        for name in ('adapter_config.json', 'adapter_model.safetensors')
    ):
        parser.error('The adapter directory needs adapter_config.json and adapter_model.safetensors.')
    prompts = [
        json.loads(line) for line in args.prompts.read_text(encoding='utf-8-sig').splitlines()
        if line.strip()
    ]
    if not prompts:
        parser.error('The prompt file is empty.')

    import torch
    from transformers import AutoModelForImageTextToText, AutoTokenizer, GenerationConfig

    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL, revision=args.base_revision)
    model = AutoModelForImageTextToText.from_pretrained(
        BASE_MODEL, revision=args.base_revision, dtype=torch.bfloat16,
    ).to(args.device)
    if args.adapter:
        from peft import PeftModel

        model = PeftModel.from_pretrained(model, str(args.adapter))
    model.eval()
    generation = GenerationConfig(
        do_sample=False, max_new_tokens=512, eos_token_id=tokenizer.eos_token_id,
        pad_token_id=tokenizer.pad_token_id,
    )

    with torch.inference_mode(), args.output.open('x', encoding='utf-8') as output:
        for row in prompts:
            inputs = tokenizer.apply_chat_template(
                row['messages'], tokenize=True, add_generation_prompt=True,
                enable_thinking=False, return_dict=True, return_tensors='pt',
            ).to(args.device)
            tokens = model.generate(**inputs, generation_config=generation)
            completion = tokenizer.decode(tokens[0, inputs['input_ids'].shape[-1]:], skip_special_tokens=True)
            output.write(json.dumps({'id': row['id'], 'output': completion}) + '\n')
            output.flush()
            print(f"Generated {row['id']}", flush=True)


if __name__ == '__main__':
    main()
```

### score_grounded.py

Source: [`score_grounded.py`](../score_grounded.py). SHA-256: `7a2d2f3237a2d1e9c7a1b5f45bad6fb8da4869bafaf05964b18230f83a6ce75a`.

```python
"""Export development prompts and score saved model predictions. No API calls.

python score_grounded.py export
python score_grounded.py score predictions.jsonl --model exact-model-and-revision
python score_grounded.py self-check
"""
import argparse
import json
from pathlib import Path
import sqlite3

from build_grounded_data import equivalent
from querypatch import SYSTEM, execute_readonly, validate_output

ROOT = Path(__file__).resolve().parent


def dev_cases():
    cases = map(json.loads,(ROOT/'data/grounded/fixtures.jsonl').read_text(encoding='utf-8').splitlines())
    return [case for case in cases if case['split'] == 'dev']


def load_predictions(path, cases):
    known = {c['id'] for c in cases}; predictions = {}
    for line in Path(path).read_text(encoding='utf-8-sig').splitlines():
        if not line.strip(): continue
        row = json.loads(line); key = row['id']
        if key not in known: raise ValueError('Unknown prediction id: '+str(key))
        if key in predictions: raise ValueError('Duplicate prediction id: '+str(key))
        predictions[key] = row['output']
    return predictions


def judge(case, output):
    result = {'id':case['id'], 'template':case['template'], 'json_valid':False,
              'correct':False, 'executes':False, 'error_type_matches':False}
    try:
        answer = validate_output(output); result['json_valid'] = True
        reference = case['reference']
        result['error_type_matches'] = answer['error_type'] == reference['error_type']
        if reference['status'] == 'needs_clarification':
            result['correct'] = answer['status'] == 'needs_clarification'
            return result
        if answer['status'] != 'fixed': return result
        matches = []
        for fixture in case['fixtures']:
            columns, rows = execute_readonly(case['schema'], fixture['sql'], answer['corrected_sql'])
            matches.append(columns == fixture['expected_columns'] and equivalent(rows,fixture['expected_rows']))
        result['executes'] = True
        result['correct'] = all(matches)
    except (ValueError, TypeError, sqlite3.Error) as exc:
        result['error'] = str(exc)
    return result


def score(cases, predictions, model):
    results = [judge(c,predictions.get(c['id'])) for c in cases]
    categories = {}
    for name in sorted({c['template'] for c in cases}):
        subset = [r for r in results if r['template']==name]
        categories[name] = {'correct':sum(r['correct'] for r in subset),'total':len(subset)}
    return {'suite':'template_based_development_only','model':model,'total':len(cases),
            'missing':len(cases)-len(predictions),'json_valid':sum(r['json_valid'] for r in results),
            'correct':sum(r['correct'] for r in results),'per_template':categories,'results':results,
            'limitations':'Shared train/dev semantic templates and schema structure. Not an independent final benchmark. Explanations are not graded.'}


def export(cases):
    output=[]
    for case in cases:
        output.append({'id':case['id'],'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':case['prompt']}]})
    path=ROOT/'data/grounded/dev_prompts.jsonl'
    path.write_text(''.join(json.dumps(r)+'\n' for r in output),encoding='utf-8')
    return path


def self_check(cases):
    references = {c['id']:c['reference'] for c in cases}
    assert score(cases,references,'reference_control')['correct']==len(cases)
    mutation_count=0
    for case in cases:
        if case['template'] in {'already_correct','clarification'}: continue
        answer={**case['reference'],'corrected_sql':case['candidate_sql']}
        assert not judge(case,answer)['correct'],case['id']
        mutation_count+=1
    assert score(cases,{},'missing_control')['correct']==0
    fixed=next(c for c in cases if c['template']=='null_filter')
    invalid=['not json', {'status':'fixed'}, {**fixed['reference'],'corrected_sql':'SELECT 1; SELECT 2;'},
             {**fixed['reference'],'corrected_sql':'SELECT 1 WHERE 0;'},
             {**fixed['reference'],'corrected_sql':'DELETE FROM '+fixed['schema'].split('CREATE TABLE ')[1].split('(')[0]}]
    for answer in invalid: assert not judge(fixed,answer)['correct']
    print(f'PASS: {len(cases)} reference outputs; {mutation_count} faulty candidate controls; missing-output and malformed/write/multi-statement controls. No model evaluated.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['export','score','self-check'])
    parser.add_argument('predictions',nargs='?')
    parser.add_argument('--model')
    parser.add_argument('--output',default=str(ROOT/'reports/dev_score.json'))
    args=parser.parse_args(); cases=dev_cases()
    if args.command=='export': print(export(cases))
    elif args.command=='self-check': self_check(cases)
    else:
        if not args.predictions or not args.model: parser.error('score requires predictions.jsonl and --model')
        report=score(cases,load_predictions(args.predictions,cases),args.model)
        Path(args.output).write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps({k:v for k,v in report.items() if k!='results'},indent=2))


if __name__=='__main__': main()
```

### score_heldout.py

Source: [`score_heldout.py`](../score_heldout.py). SHA-256: `dac8d15c4f4261c315146a25c7019360e224a3709b61876b7f7c22a59d01c3b9`.

```python
"""Score QueryPatch on hand-authored SQLite cases outside the training templates."""

import argparse
import json
from pathlib import Path

from querypatch import SYSTEM, prompt
from score_grounded import judge, load_predictions


def sql_case(name, schema, intent, candidate, reference, fixtures, columns):
    return {
        'id': name,
        'template': name,
        'schema': schema,
        'prompt': prompt({'schema': schema, 'intent': intent, 'broken': candidate}),
        'candidate_sql': candidate,
        'reference': {
            'status': 'fixed',
            'corrected_sql': reference,
            'explanation': 'Reference control.',
            'error_type': name,
        },
        'fixtures': [
            {'sql': sql, 'expected_rows': rows, 'expected_columns': columns}
            for sql, rows in fixtures
        ],
    }


CASES = [
    sql_case(
        'window_partition',
        'CREATE TABLE readings(id INTEGER PRIMARY KEY, sensor TEXT, taken INTEGER, value INTEGER);',
        'Return id and previous reading value within the same sensor, by taken then id. '
        'Include first readings with NULL as the previous value. Order the result by id.',
        'SELECT id, LAG(value) OVER (ORDER BY taken, id) FROM readings ORDER BY id;',
        'SELECT id, LAG(value) OVER (PARTITION BY sensor ORDER BY taken, id) FROM readings ORDER BY id;',
        [
            ("INSERT INTO readings VALUES (2,'a',3,7),(1,'a',3,5),(3,'b',2,9),(4,'b',4,2);",
             [[1, None], [2, 5], [3, None], [4, 9]]),
            ("INSERT INTO readings VALUES (1,'b',7,1),(2,'a',1,3),(3,'a',2,NULL),(4,'a',3,8);",
             [[1, None], [2, None], [3, 3], [4, None]]),
        ],
        2,
    ),
    sql_case(
        'set_multiplicity',
        'CREATE TABLE box_scans(code TEXT); CREATE TABLE shelf_scans(code TEXT);',
        'Return the code for every scan from either table, retaining every duplicate, ordered by code.',
        'SELECT code FROM box_scans UNION SELECT code FROM shelf_scans ORDER BY code;',
        'SELECT code FROM box_scans UNION ALL SELECT code FROM shelf_scans ORDER BY code;',
        [
            ("INSERT INTO box_scans VALUES ('b'),('a'),('a'); INSERT INTO shelf_scans VALUES ('a'),('c');",
             [['a'], ['a'], ['a'], ['b'], ['c']]),
            ("INSERT INTO shelf_scans VALUES (NULL),(NULL),('b');", [[None], [None], ['b']]),
        ],
        1,
    ),
    sql_case(
        'recursive_termination',
        'CREATE TABLE routes(src INTEGER, dst INTEGER);',
        'Return distinct stops reachable from stop 1 by any number of directed hops, including stop 1. '
        'Routes may contain cycles. Order by stop number.',
        'WITH RECURSIVE reach(stop) AS (SELECT 1 UNION ALL SELECT r.dst FROM routes r '
        'JOIN reach ON reach.stop=r.src) SELECT DISTINCT stop FROM reach ORDER BY stop;',
        'WITH RECURSIVE reach(stop) AS (SELECT 1 UNION SELECT r.dst FROM routes r '
        'JOIN reach ON reach.stop=r.src) SELECT stop FROM reach ORDER BY stop;',
        [
            ('INSERT INTO routes VALUES (1,2),(2,1),(2,3),(1,3),(4,5);', [[1], [2], [3]]),
            ('INSERT INTO routes VALUES (3,1),(2,3);', [[1]]),
        ],
        1,
    ),
    sql_case(
        'null_safe_join',
        'CREATE TABLE old_inventory(id INTEGER, sku TEXT); CREATE TABLE new_inventory(id INTEGER, sku TEXT);',
        'Return old and new row IDs for every matching SKU pair. Two NULL SKUs count as a match. '
        'Keep every matching pair. Order by old ID then new ID.',
        'SELECT o.id,n.id FROM old_inventory o JOIN new_inventory n ON o.sku=n.sku ORDER BY o.id,n.id;',
        'SELECT o.id,n.id FROM old_inventory o JOIN new_inventory n ON o.sku IS n.sku ORDER BY o.id,n.id;',
        [
            ("INSERT INTO old_inventory VALUES (1,NULL),(2,'b'),(3,NULL); "
             "INSERT INTO new_inventory VALUES (8,'b'),(6,NULL),(7,NULL);",
             [[1, 6], [1, 7], [2, 8], [3, 6], [3, 7]]),
            ("INSERT INTO old_inventory VALUES (1,''),(2,NULL); "
             "INSERT INTO new_inventory VALUES (5,''),(7,'x');", [[1, 5]]),
        ],
        2,
    ),
    sql_case(
        'boolean_precedence',
        'CREATE TABLE dispatches(id INTEGER, region TEXT, priority TEXT, reviewed INTEGER);',
        'Return IDs of dispatches in the east or west region that have high priority and are reviewed (reviewed = 1). '
        'Order by ID.',
        "SELECT id FROM dispatches WHERE region='east' OR region='west' AND priority='high' AND reviewed=1 ORDER BY id;",
        "SELECT id FROM dispatches WHERE region IN ('east','west') AND priority='high' AND reviewed=1 ORDER BY id;",
        [
            ("INSERT INTO dispatches VALUES (1,'east','low',1),(2,'west','high',1),"
             "(3,'east','high',1),(4,'west','high',0),(5,'south','high',1);", [[2], [3]]),
            ("INSERT INTO dispatches VALUES (1,'east','high',NULL),(2,'west','low',1);", []),
        ],
        1,
    ),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('self-check')
    export = commands.add_parser('export')
    export.add_argument('output', type=Path)
    score = commands.add_parser('score')
    score.add_argument('predictions', type=Path)
    score.add_argument('--model', required=True)
    score.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()

    if args.command == 'self-check':
        for case in CASES:
            reference = case['reference']
            result = judge(case, reference)
            if not result['correct']:
                raise RuntimeError(f"Reference failed: {result}")
            candidate = {**reference, 'corrected_sql': case['candidate_sql']}
            if judge(case, candidate)['correct']:
                raise RuntimeError(f"Faulty candidate passed: {case['id']}")
        fixture_count = sum(len(case['fixtures']) for case in CASES)
        print(f'PASS: {len(CASES)} reference and faulty candidate controls across {fixture_count} fixtures.')
        return

    if args.command == 'export':
        with args.output.open('w', encoding='utf-8') as file:
            for case in CASES:
                messages = [{'role': 'system', 'content': SYSTEM},
                            {'role': 'user', 'content': case['prompt']}]
                file.write(json.dumps({'id': case['id'], 'messages': messages}) + '\n')
        return

    predictions = load_predictions(args.predictions, CASES)
    results = []
    for case in CASES:
        result = judge(case, predictions.get(case['id']))
        # This suite scores SQL behavior and the output contract, not category naming.
        result.pop('error_type_matches')
        results.append(result)
    report = {
        'suite': 'heldout_sqlite_repairs',
        'model': args.model,
        'total': len(CASES),
        'missing': len(CASES) - len(predictions),
        'correct': sum(result['correct'] for result in results),
        'json_valid': sum(result['json_valid'] for result in results),
        'results': results,
    }
    args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(f"{args.model}: {report['correct']}/{report['total']} correct ({report['missing']} missing)")


if __name__ == '__main__':
    main()
```

### verify_raw_findings.py

Source: [`verify_raw_findings.py`](../verify_raw_findings.py). SHA-256: `00a357a1c22be30957bc44a3375330a8eda6f100074cea027dabc67ff712ee60`.

```python
"""Reproduce two manually reviewed findings from the downloaded raw dataset."""
from collections import Counter
import json
from pathlib import Path
import re

from querypatch import execute_readonly

ROOT = Path(__file__).resolve().parent


def source_line(number):
    path=ROOT/'data/raw/querypatch_sqlite_edge_cases.jsonl'
    return json.loads(path.read_text(encoding='utf-8').splitlines()[number-1])


def main():
    row=source_line(1)
    answer=json.loads(row['enhanced_completion'])
    schema=re.search(r'Schema:\s*(.*?)\s*Task:',row['enhanced_prompt'],re.S).group(1)
    fixture=("INSERT INTO categories VALUES(1,'Shared'),(2,'Shared'),(3,'Empty');"
             "INSERT INTO items VALUES(10,1,5),(11,1,7),(12,2,3);")
    columns, actual=execute_readonly(schema,fixture,answer['corrected_sql'])
    expected=[('Shared',12),('Shared',3),('Empty',0)]
    assert Counter(actual)!=Counter(expected)
    finding1={'dataset':'querypatch_sqlite_edge_cases.jsonl','source_line':1,
              'finding':'The proposed repair merges different categories with the same name.',
              'fixture_sql':fixture,'expected_rows':expected,'actual_rows':actual,
              'interpretation':'The task asks for each category; category ids distinguish entities. The generated repair retains GROUP BY category_name.'}
    row=source_line(907); answer=json.loads(row['enhanced_completion'])
    schema=re.search(r'Schema:\s*(.*?)\s*Task:',row['enhanced_prompt'],re.S).group(1)
    candidate=row['enhanced_prompt'].split('Candidate SQL:',1)[1].strip()
    fixture=("INSERT INTO clubs VALUES(1,'Books');"
             "INSERT INTO members VALUES(1,1,'2023-02-01'),(2,1,'2023-02-01');")
    before=execute_readonly(schema,fixture,candidate)
    after=execute_readonly(schema,fixture,answer['corrected_sql'])
    assert before==after==(2,[(1,2)])
    finding2={'dataset':'querypatch_sqlite_edge_cases.jsonl','source_line':907,
              'finding':'The explanation incorrectly says SQLite requires an alias on every derived table.',
              'candidate_executes':True,'candidate_and_repair_rows':before[1],
              'fixture_sql':fixture,'explanation':answer['explanation'],
              'interpretation':'Both versions execute and return the same rows; the claimed missing-alias syntax error is absent.'}
    path=ROOT/'reports/reproduced_findings.json'
    path.write_text(json.dumps([finding1,finding2],indent=2),encoding='utf-8')
    print('PASS: reproduced a semantic repair failure and an incorrect SQLite syntax explanation. '+str(path))


if __name__=='__main__': main()
```

</details>
