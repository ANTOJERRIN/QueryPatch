# QueryPatch — SQLite Query Repair

**QueryPatch helps learners and developers find mistakes in SQLite queries and understand how to fix them.**

This product is being built using **[Adaption](https://adaptionlabs.ai/)** as part of the **Adaptive Intelligence Challenge hosted on [HackCulture](https://hackculture.io/)**. Adaption is used for generating and processing training data, with AutoScientist model training planned next.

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

As of **30 November 2026**:

- Built a baseline query-repair workbench in Adaption.
- Audited 6,000 generated examples and identified data-quality issues.
- Created a separate controlled dataset with **1,440 training pairs** and **288 development pairs** across 12 repair patterns.
- Checked reference queries in **4,752 database-fixture executions**, comparing SQL results with independently calculated Python results.
- Uploaded the training data and completed its Adaptive Data processing job in Adaption.

**Custom model training has not started yet.** The workbench uses a baseline model, and there is no measured model-improvement result or released custom checkpoint yet. The fixture checks validate reference examples, not model accuracy.

The controlled dataset shares its table structure and repair patterns across training and development. Broader testing is still needed.

## What comes next

- Recheck Adaption's processed data against the verified examples.
- Measure a named base model.
- Run instruction tuning with AutoScientist.
- Compare the trained model with the same baseline.
- Prepare reproducible results and model-release documentation.

## Built with

- **Adaption:** dataset generation, Adaptive Data processing, and the baseline interface.
- **HackCulture:** the platform hosting the Adaptive Intelligence Challenge.
- **Python and SQLite:** local data checks and executable query tests.
- **AI-assisted development:** implementation and documentation support.

QueryPatch is a work in progress. This repository currently introduces the product; code, release artifacts, and trained weights will be added as the build progresses.
