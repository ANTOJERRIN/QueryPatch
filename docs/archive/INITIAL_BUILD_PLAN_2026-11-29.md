> Historical record. See ../../README.md and ../BUILD_STATUS.md for the latest status.

# QueryPatch — Adaptive Intelligence Challenge

Prepared 29 November 2026. This is the working plan and starter implementation, not a finished submission.

## Latest continuation checkpoint - 29 November 2026

- Launched an additional **5,000-row** dataset, `querypatch_sqlite_edge_cases`, ID `07f6273c-865d-440f-8bab-8db133e6d702`, after verifying a **500-credit** price. The platform confirmed the third dataset was generating. It targets NULL-safe anti-joins, LEFT JOIN zero counts, join fan-out, entity grouping, duplicate semantics, HAVING, top-k ties, date boundaries, real division, and correlated subqueries. The intended distribution is 80% faulty queries, 10% correct queries, and 10% genuinely ambiguous tasks. Generated data is not yet validated training data.
- The prior revised 1,000-row dataset was still processing at the last check. There are now 6,000 new examples requested across two pending generation jobs, plus the completed 100-row pilot.
- Billing confirmed **640 credits remaining**, meaning **610 credits used in total** from the original 1,250 allowance. No paid top-up or subscription was purchased.
- Created and saved a Visualize chart for the completed pilot: [QueryPatch quality analysis](https://adaptionlabs.ai/app/chat/visualize/20110f53-db27-4a37-bbfb-55aaed272781). The interface confirmed **Chart Saved** and linked it to the pilot's Measure tab.
- Visualize's strict raw-completion analysis reported 70 valid JSON responses and 30 invalid, with 7 parsed fixed responses lacking usable SQL, 22 parsed responses with missing/non-string error categories, and 52 rows carrying at least one compliance or heuristic-review flag. These are platform-produced data-audit findings, not model accuracy results or independently executed SQL checks. Counts overlap. In particular, raw code fences fail strict JSON parsing even when the dataset viewer renders them away. This supersedes the earlier rendered-DOM count of one invalid JSON cell as a description of RAW JSON compliance. Row order/identifiers also differ between rendered views and Visualize; use each analysis's own row references.
- Inspected AutoScientist configuration without launching a run. The live UI required at least 1,000 training rows, offered Qwen3.5 2B with LoRA in the Tiny route, and showed an already-activated `AdaptYourWorld` voucher quoting zero training credits for that inspected configuration. A proposed 1,000-row domain augmentation was quoted at 10 credits. These are live UI quotations, not guarantees for future jobs. The inspected configuration used the flawed pilot solely to discover settings; it was NOT launched and must not be launched accidentally. Configure the final run from validated revised data instead.
- Drafted `LinkedIn_Draft.md` based on verified work. It has not been published.

Next work: wait for the remote data jobs to complete; audit raw outputs, independently execute-check SQL labels and separate data by schema family; then launch instruction tuning from the accepted data. Keep the remaining credits available for quality improvements and meaningful further experiments. No assistant monitoring is scheduled after this chat.

## Previous build checkpoint - 29 November 2026

The Adaption workbench is built and saved to the account dashboard:
[Open QueryPatch workbench](https://adaptionlabs.ai/app/chat/eeb94b55-123b-432e-8e4e-eba35b9e4843/interface/13565f4c-30d0-4b76-a0df-4fd6d24c116e).

It has editable schema, intended result, candidate query, and optional error fields; live repair suggestions; an explanation; copy/reset/example actions; and a clear baseline-model label. Suggested repairs are not executed against user databases. Three interactive smoke checks produced the expected behavior: NULL comparison repair, a nonexistent-column repair on a new parcels schema, and a clarification question for a request requiring a missing date column. These are observed functional checks, not an accuracy benchmark or a trained-model evaluation. A final NULL example was rerun successfully and left visible.

The 100-row pilot completed. A DOM-backed audit of all 100 response cells found:

| Check | Finding |
| --- | --- |
| Invalid JSON | 1 response, row 96 |
| Fixed status without SQL | 7 responses, rows 45, 46, 48, 50, 52, 77, 89 |
| Non-string error_type | 30 responses |
| Content issues found during review | Incorrect SQLite compatibility claims, NULL-sensitive NOT IN accepted as correct, needless clarification, and inconsistent explanations |

These counts can overlap. The pilot has not passed execution validation and must not be used directly for training. The JSONL export attempt stalled; no successful local export is being claimed.

A new dataset specification was created in response. The platform named it `sqlite_query_repair`, dataset ID `b5a07dfa-f943-4e35-900d-1e02a9e63c70`. Its summary requires exact four-field JSON, nonempty SQL for every fixed response, a string error category, read-only single statements, and a target mix of 75% faulty queries, 15% correct queries, and 10% genuinely ambiguous tasks. A 1,000-row job was launched at a displayed cost of 100 credits. The platform confirmed the second dataset was generating. This is a revised generation specification, not evidence that its output is now correct. Audit it independently when available.

The account balance was confirmed as 1,240 credits after the 10-credit pilot, before launching the revised 100-credit job. Expected remaining balance is 1,140 if that quote is the final debit; verify Billing. No purchase, subscription, AutoScientist training run, social post, final competition submission, or weight publication was made.

Next actions: audit and execute-check the revised dataset; preserve a schema-separated independent test set; then configure a bounded AutoScientist instruction-tuning run. The workbench's current baseline is not yet a named, versioned base checkpoint for a formal before/after comparison. Establish that model identity before benchmarking.

Both remote generation and the saved interface belong to the user's Adaption account. Generation can continue after the chat, but no ongoing assistant monitoring has been scheduled.

## What to build

Build a small, specialized SQLite 3 query repair model. Input: dialect, schema, user intent, candidate query, and optional error. Output: valid JSON with a repaired read-only query, short explanation, and error category, or a clarification request. The useful distinction is correctness on executable examples: a query that runs can still give the wrong answer.

Choose **Invent a Dataset → Instruction dataset → Text** to bootstrap original examples. Then validate and improve the data, use **AutoScientist → Instruction Tuning**, analyze it with **Visualize**, and export the trained weights. Tiny AutoScientist is a reasonable candidate for a modest demo, subject to the actual model options and training estimate; it constrains models to below 10B parameters. Do not choose a larger model merely to consume more credits.

This fits your DBMS practice and avoids a large web-app build during exams. A simple schema/query/result demonstration can come after the model works. SQLite is the first supported dialect because we can execute it locally without a database server. MySQL and Kannada explanations are possible later extensions, not promised capabilities.

## Verified challenge details

Read directly from the signed-in HackCulture pages and Adaption interface on 29 November:

| Item | What the page says |
| --- | --- |
| Participation | Individual; your dashboard shows registered and eligible |
| Required registration | Adaption signup through the event referral link |
| Credit balance before pilot | 1,250 credits on Free; no payment card required by that plan |
| Weekly challenge | Highest Adaption credit usage in the week's window, plus a LinkedIn build/experience post; tag Adaption and HackCulture per the announcement |
| Current weekly goodie | Latest 29 Nov announcement says MX Master 4; the earlier MX keypad has already been awarded |
| Exact current weekly cutoff | Not established from the inspected pages; do not assume a date from the previous round |
| Final submission | 10–17 December 2026; the page displays closing time 17 December at 11:59 PM |
| Safe personal target | Finish and submit on 16 December, after checking the displayed timezone and requirements |
| Final deliverables | Idea description, repository, model card, documentation, reproducible results, and open weights on BOTH Hugging Face and Kaggle |
| Submission changes | The page says submissions cannot be modified once submitted |
| Main prizes | ₹1.5 lakh / ₹1 lakh / ₹50,000 |
| Judging | Baseline improvement, dataset quality/originality, real-world impact, technical use of platform features, and open-release quality |
| Originality | Original work for this event; credit third-party tools and respect their licenses |

Weekly goodies and final judging are separate. Spending credits does not establish model quality or guarantee either prize. The page inconsistently mentions social/weekly bonus credits while also saying no additional credits will be provided. Plan within the currently available allowance and confirm bonuses before relying on them. The page also has inconsistent phase and AMA descriptions; use the actual submission window and subsequent official updates, not incidental dashboard labels.

## Initial setup (historical; latest checkpoint above)

- Created a proposed dataset named `querypatch_sqlite_repair` in Adaption.
- Submitted the original SQL repair specification and reduced the initial 1,000-row default to **100 rows**.
- Verified the displayed pilot cost was **10 credits**, then launched it.
- The dashboard subsequently showed the dataset as **Running**. Its completion, row quality, and final debit must be checked; do not count generated rows as validated.
- Inspected instruction tuning and Tiny AutoScientist setup. No model training run has been launched.
- Built `querypatch.py`, an offline evaluator using only Python's standard library. Its self-check passed. This verifies the evaluator, not a trained model.
- No LinkedIn post, final submission, purchase, or model publication has been made.

Continue from the [Adaption dataset](https://adaptionlabs.ai/app/dataset/1eb2047d-1abc-476c-92ab-bcfbabc8eadd). Dataset ID: `1eb2047d-1abc-476c-92ab-bcfbabc8eadd`.

## Build sequence

1. **Inspect the pilot.** Open View after generation completes. Check schema completeness, valid JSON, the stated SQLite dialect, invented columns, duplicate patterns, ambiguous tasks, and wrong answers. Export the data for executable validation. Do not train directly on an unchecked synthetic dataset.
2. **Create validation fixtures.** For every accepted repair, build at least three tiny fictional database instances. Include NULLs, duplicates, empty tables, unmatched joins, zero values, and ties. Manually establish a reference query from the task, then compare the proposed repair's rows on every instance. A reference generated by the same model without independent review is insufficient.
3. **Separate data before adapting.** Group examples by underlying schema family and semantic template, not just exact text. Maintain train and development groups; create a final test set on independently authored schema families and question compositions excluded from all generation, tuning, and prompt selection. Never upload final test answers for training. The bundled eight-case suite is a public development smoke check, not this final test set.
4. **Improve data on Adaption.** Reject faulty or underspecified labels; apply Adaptive Data quality controls to the accepted training examples. Use Visualize to check error-category distribution, prompt/completion length, schema diversity, and imbalance. Save charts and actual observations. Verify that the adaptation keeps exact identifiers and SQL semantics.
5. **Scale only after the pilot passes.** Target a first 1,000–2,000 accepted training examples, conditional on the chosen model's live minimum and the full adaptation/augmentation/training estimate. Several documented smaller models require at least 1,000 rows. Generating 1,000 examples does not mean all 1,000 will survive validation.
6. **Measure the base model first.** Use the same base model, system prompt, decoding settings, context, and test items for both runs. Save every raw output and model revision. Measure repair execution, result equivalence, JSON compliance, unnecessary changes to correct queries, and clarification accuracy. Keep latency separate and measure it under comparable conditions.
7. **Train with a bounded budget.** Select instruction tuning; review augmentation and train/dev splits. Record the actual base model, dataset version/hash, seed where supported, training recipe, stopping limits, and displayed estimate. Start with one bounded experiment, then inspect development failures before funding another. Preserve enough credits for evaluation and release.
8. **Evaluate and release.** Run the frozen independent test once the candidate is selected. Report counts, denominators, per-error results, absolute percentage-point improvement, and limitations. Publish actual checkpoint files to Hugging Face and Kaggle with the applicable base-model license, adapter/base requirements, model card, inference commands, test data, raw predictions, and reproducible evaluator. Confirm whether an adapter alone meets the event's open-weight requirement; do not silently substitute a demo link.

## Budget approach

The pilot's displayed price was 10 credits for 100 rows; that is a quote for that request, not a guaranteed tariff for other operations. After the pilot, approximately 1,240 credits would remain if that quote is the final charge; check Billing. Keep all work within free credits. Do not buy credits or add a subscription without a separate decision.

Suggested planning ceilings, not platform quotations: 10 for the pilot, up to 200 for validated data generation/adaptation, up to 650 for initial training, and reserve at least 300 for further evaluation, corrections, and release-related experiments. Revise the allocation from actual estimates before each job. Optimize weekly usage through useful, documented experiments that advance the final model; retain credit reserves for the final competition. No duplicate-account or artificial activity strategy is part of this plan.

## Your exam-friendly role

Until your 1 December exam, focus on exam preparation. Keep challenge involvement to a short status/review session when convenient. The generated pilot can run remotely while you study; no assistant work continues after this chat unless separately started or scheduled.

After the exam, review a handful of repairs with me so you understand and can explain the project. Aim to finish validated data and a base-model measurement first, train during the following week, then package the release before 16 December. This is a proposed schedule, not an automation or a guarantee of training duration.

## Run the starter evaluator

Use Python 3.10+ with SQLite support. No packages or network calls are required.

```powershell
python querypatch.py self-check
python querypatch.py export
python querypatch.py score predictions.jsonl
```

`export` creates eight development prompts. Run the base or trained model separately and save one response per ID:

```json
{"id":"null_filter","output":{"status":"fixed","corrected_sql":"SELECT name FROM people WHERE score IS NULL ORDER BY id;","explanation":"Use IS NULL to match missing scores.","error_type":"null_comparison"}}
```

The evaluator counts missing outputs as failures and rejects duplicate or unknown IDs. Repairs run against three in-memory fixtures per case. It checks row and column counts, row order where specified, blocks writes/ATTACH/PRAGMA/extension functions, and bounds execution. It does not grade explanation quality or establish equivalence on every possible database. It is a smoke evaluator, not a production SQL sandbox. Run only in its isolated fictional fixtures.

Self-check result: eight reference cases passed, six broken-query controls rejected, six prohibited/unbounded-query controls rejected, and two output-format controls rejected. **No model benchmark score exists yet.**

## Honest build-post draft — publish only after checking status

> Started QueryPatch for the Adaptive Intelligence Challenge: a specialized SQLite query repair model. I'm building an original training dataset on Adaption and evaluating repairs against executable database fixtures, because SQL can run successfully and still return the wrong answer. The first 100-example pilot is [insert actual current status]. Next: validate the data, measure a base model, and train with AutoScientist. I'll share measured results once they're available. [Tag the real Adaption and HackCulture pages.]

Do not claim improved accuracy, a trained model, SOTA, or completion before those are measured. AI assistance and external tools should be disclosed accurately. Individual participation does not mean claiming unaided work. Check any later organizer instructions about permitted assistance.

## Sources and open questions

- [Official challenge rules and schedule](https://hackculture.io/hackathons/adaptive-intelligence-challenge)
- [Registered participant announcements](https://hackculture.io/my-events/manage/6b0c2d7b8510bdf4abdc66c2?tab=announcements)
- [Invent a dataset](https://docs.adaptionlabs.ai/adaptive-data/invent-a-dataset/)
- [AutoScientist quickstart](https://docs.adaptionlabs.ai/autoscientist-quickstart/)
- [Supported models](https://docs.adaptionlabs.ai/autoscientist/supported-models/) — the live runtime list takes precedence
- [Download the model](https://docs.adaptionlabs.ai/autoscientist/download-the-model/)

Still to establish: the current weekly window and next cutoff/timezone; how usage is attributed to that window; any bonus-credit conditions; live training and augmentation costs; the export license and artifact requirements for the selected model; exact final submission fields once available. Do not send queries or publish anything on the user's behalf solely because this document proposes it.
