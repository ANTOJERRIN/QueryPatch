# QueryPatch: project understanding

This document describes the repository at [`455f51fca7f2`](https://github.com/ANTOJERRIN/QueryPatch/tree/455f51fca7f20308488751e7251396c00643b75d). It is a source review inspired by the evidence-first approach in [REA](https://github.com/ANTOJERRIN/Reverse-engineer); the REA tool was not run. It describes the code inspected, not a live deployment or a complete audit.

## Problem and purpose

Repair incorrect read-only SQLite queries and explain the proposed changes.

## Stack and responsibilities

- **Frontend:** Plain HTML, CSS and JavaScript workbench (`web/`).
- **Backend:** Python HTTP server and local Qwen3.5-2B inference with a LoRA adapter, Transformers and PEFT.
- **Data and database:** SQLite is the target database and fixture engine; local database repair opens the supplied database read-only.

## Main workflow

Enter schema, desired result, SQL and optional error → `/api/repair` validates fields → replay a saved example or invoke the local adapter → display four-field output and verification status. The separate CLI reads the schema, generates a proposal and compiles it with SQLite authorizer restrictions. Dataset generation and held-out scoring are separate workflows.

## Limits and open questions

The web workbench does not execute submitted SQL. Compilation is not proof of correctness. The recorded adapter passed 2 of 5 held-out cases; model weights are downloaded separately. The earlier REA analysis predates the workbench.

Further investigation should trace additional paths and run relevant checks before treating this overview as exhaustive or relying on deployment behavior.

## Evidence inspected

- [`serve_querypatch.py`](https://github.com/ANTOJERRIN/QueryPatch/blob/455f51fca7f20308488751e7251396c00643b75d/serve_querypatch.py)
- [`repair_sqlite.py`](https://github.com/ANTOJERRIN/QueryPatch/blob/455f51fca7f20308488751e7251396c00643b75d/repair_sqlite.py)
- [`docs/REA_REPOSITORY_ANALYSIS.md`](https://github.com/ANTOJERRIN/QueryPatch/blob/455f51fca7f20308488751e7251396c00643b75d/docs/REA_REPOSITORY_ANALYSIS.md)
- [`README.md`](https://github.com/ANTOJERRIN/QueryPatch/blob/455f51fca7f20308488751e7251396c00643b75d/README.md)
