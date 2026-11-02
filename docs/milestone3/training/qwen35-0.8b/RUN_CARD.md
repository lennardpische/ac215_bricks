# Run card: qwen35-08b-spec-v5-e1

- base model: `Qwen/Qwen3.5-0.8B`; method: LoRA r=16 alpha=32 dropout=0.05 targets=all-linear
- data: train 4280 / val 47 examples (dropped over max_length 912: 0 / 0)
- device: mps; torch 2.15.0; transformers 5.22.1; peft 0.21.2
- steps: 177; wall time 2915.2 s; peak RSS 1.34 GB
- train loss first/last: 0.8129172325134277 -> 0.13500447273254396; eval loss first/last: 0.8943212628364563 -> 0.14123594760894775
- trainable params: 10822656 of 763215680
- ABORTED: swap grew 3.4 GB (> 3.0) at step 177

W&B: project `brickedup`, run `qwen35-08b-spec-v5-e1` (offline).
