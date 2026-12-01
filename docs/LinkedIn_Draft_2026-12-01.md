# LinkedIn draft — 1 December 2026

Status: Saved in LinkedIn and reopened to verify. Actual adaption and HackCulture company mentions selected. Not published. Screenshot attachment remains pending; file upload was blocked by browser-extension file access. Image: ../screenshots/training_success_2026-12-01.png.

---

A SQL query can run successfully and still return the wrong answer.

That’s the problem I’m tackling with QueryPatch, a SQLite query-repair tool I’m building for the Adaptive Intelligence Challenge using Adaption, through HackCulture.

Today’s progress:
✅ Prepared 1,440 verified training examples and 288 development examples
✅ Checked reference queries across 4,752 database-fixture executions
✅ Completed a Qwen3.5 2B LoRA training run with AutoScientist
✅ Published the project code, data checks, and training settings on GitHub

Adaption now reports training success—the screenshot shows the platform dashboard. Its displayed gain is a platform metric; I still need to compare the trained model against its baseline on our development tests before claiming a verified improvement.

One useful lesson: valid SQL isn’t necessarily correct SQL. Testing against expected results matters, especially for NULL handling, joins, and aggregation.

What SQL mistake catches you most often? Share an example without private data—it could inspire a future QueryPatch test case.

Explore the project: https://github.com/ANTOJERRIN/QueryPatch

Built using Adaption, as part of the challenge hosted on HackCulture.

#Adaption #HackCulture #BuildInPublic #SQL #MachineLearning

@adaption @HackCulture
