# Build status — 30 November 2026

QueryPatch is being built using Adaption for the Adaptive Intelligence Challenge hosted on HackCulture.

## Completed

- Baseline SQLite repair workbench created in Adaption. Its preview remained on Loading Interface in the latest check; current live inference availability is not verified.
- Exported and audited 6,000 generated examples. The audit found 107 invalid JSON completions and 26 query/schema compilation failures. Structural compliance does not establish semantic correctness.
- Reproduced two raw-data findings using fictional fixtures: a repair that merges different categories sharing a name, and an explanation incorrectly claiming SQLite requires an alias on every derived table.
- Authored 12 controlled repair templates and generated 1,440 training pairs plus 288 development pairs.
- Reference SQL passed 4,752 fixture checks against Python result oracles. All 1,440 deliberately faulty candidates across both splits were distinguished from their references.
- Completed Adaptive Data processing for the uploaded 1,440 training pairs. The platform's displayed quality gain is not a model-accuracy measurement.

## Dataset inventory

| Adaption name | Purpose |
| --- | --- |
| QueryPatch_SQLite_Repair_v1_1440 | Processed training candidate; needs output revalidation |
| QueryPatch_EdgeCases_5000_NEEDS_REVIEW | Raw generated edge cases |
| QueryPatch_Generated_1000_NEEDS_REVIEW | Raw generated repair examples |
| QueryPatch_Pilot_v0_100_DO_NOT_TRAIN | Flawed original pilot; not included in the training set |

`data/raw/` preserves the two generated exports. `data/grounded/` holds the separately authored controlled dataset, fixtures, and manifest. Do not train on raw examples merely because they parse or compile.

## Remaining

No custom model has been trained, no model improvement has been measured, and no trained weights have been released. Next: export and revalidate the processed data, establish a named base model and baseline predictions, run bounded instruction tuning, and evaluate the selected candidate.

Train and development schema names are disjoint, but their table structure and repair templates are shared. This development suite is not an independent final benchmark. Broader schemas and independently authored final tests remain necessary.

The local checks use isolated fictional SQLite databases. They are development utilities, not a production SQL sandbox. Explanations are not automatically graded.
