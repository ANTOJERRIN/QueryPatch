# QueryPatch checkpoint exported 2026-12-05

A newer Adaption LoRA checkpoint was exported on 5 December. Dataset: `ae03bf21-808c-46ae-b2a2-49e5d1e5a159` (`sqlite_error_fix_pairs`, 1,584 rows). Training model: `adaption_qwen3_5_2b_sqlite_error_fix_pairs_1bed72df`. Experiment: `1bed72df-00d6-4d1d-a924-9d93245a66f7`; fine-tune job: `f343e3ad-aead-4961-96fc-4f322fe8824a`.

Adapter SHA-256: `0916dcabfb97606ae3ed41149af4b2f484cefc11dd5222439beafd67a6926c74` (43,675,104 bytes). This differs from the previously published adapter (`7c87f88fe292408faac1bbd08b9b0a6af729ee568ba797a896dad4799eb34549`).

The export identifies `togethercomputer/Qwen3.5-2B` as its base with no revision. AutoScientist configuration identifies `Qwen/Qwen3.5-2B`. LoRA rank 16, alpha 32, dropout 0, three epochs, learning rate 0.00005, cosine schedule, warmup 0.05, weight decay 0.01. Original export configuration is preserved in the release package.

## Evaluation and release status

This checkpoint has not been independently benchmarked. The README's 2/5 held-out score and the earlier platform gain belong to the previous checkpoint and must not be attributed to this export. The [December 5 Hugging Face revision](https://huggingface.co/jerru2007/QueryPatch-Qwen3.5-2B-SQLite/tree/9e574e4922a500b7e2a8a36e33ae883cc8eecb0d) serves weights with the SHA-256 above. The current Kaggle checkpoint has not been reverified. Recent data augmentation and advanced dataset generation do not themselves change model weights.

To test this export, use the existing inference runner with `--adapter` pointing at its directory, then score fresh predictions with `score_heldout.py`. Publishing weights does not create a hosted inference endpoint.
