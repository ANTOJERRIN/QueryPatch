# Build status

QueryPatch is being built using Adaption for the Adaptive Intelligence Challenge hosted on HackCulture.

## Release checkpoint · 2 December 2026

The existing QueryPatch LoRA adapter is public on [Hugging Face](https://huggingface.co/jerru2007/QueryPatch-Qwen3.5-2B-SQLite) and [Kaggle Models](https://www.kaggle.com/models/antojerrin/querypatch). Both list Apache 2.0. On five held-out cases, the public base passed 1/5 result checks and 3/5 JSON contract checks. The adapter passed 2/5 result checks and 5/5 JSON contract checks. The larger template-based development suite remains available for follow-up evaluation. [Model card](MODEL_CARD.md) · [Reproduction commands](../README.md#reproduce-the-comparison)

## Completed before release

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

## Training checkpoint · 1 December 2026

The first training run was launched on 1 December and the dashboard subsequently showed Success. Model: Qwen/Qwen3.5-2B; LoRA rank 16, alpha 32; three epochs; learning rate 0.00005. It uses Original prompt and Original completion from the original uploaded 1,440-row dataset, with both augmentation counts set to zero. The processed completion preview used free-form formatting, so it was excluded from this first run. Full export/revalidation of that processed version remains outstanding.

The activated AdaptYourWorld voucher quoted a total of 0 credits. The post-launch balance is 625 credits; no credits were charged today at this checkpoint. See reports/training_recipe_2026-12-01.json and reports/platform_checkpoint.json. No separate training-job ID was exposed in the observed dashboard.

Training is complete according to the dashboard, which reports a 79.8% gain. The meaning and evaluation basis of that platform metric have not yet been verified. Output-checkpoint identity, base-model predictions, and independent model-improvement measurements remain outstanding. No trained weights have been released. Next: inspect the completed run and compare the selected output model with the named base model under matching inference settings.

Train and development schema names are disjoint, but their table structure and repair templates are shared. This development suite is not an independent final benchmark. Broader schemas and independently authored final tests remain necessary.

The local checks use isolated fictional SQLite databases. They are development utilities, not a production SQL sandbox. Explanations are not automatically graded.

## LinkedIn draft

The updated post was saved as a native LinkedIn draft and reopened to verify the text. Actual adaption and HackCulture company mentions were selected. The post is not published. Screenshot attachment failed because the browser extension lacks file-URL access; the clipboard attempt did not attach an image. The captured success screenshot is preserved in this repository for later attachment.

The dashboard cleanup only applied a search filter to the active entry. The three older entries are datasets and were not deleted; no archive/delete control was found.
