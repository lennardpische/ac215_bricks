# Run card: qwen05-v1-r0

- base model: `Qwen/Qwen2.5-Coder-0.5B-Instruct`; method: LoRA r=16 alpha=32 dropout=0.05 targets=['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj']
- data: train 1331 / val 24 examples (dropped over max_length 1536: 6 / 0)
- device: mps; torch 2.15.0; transformers 4.57.6; peft 0.21.2
- steps: 300; wall time 496.8 s; peak RSS 0.65 GB
- train loss first/last: 1.0572 -> 0.2729; eval loss first/last: 1.2169731855392456 -> 0.11860448122024536
- trainable params: 8798208 of 502830976

W&B: project `brickedup`, run `qwen05-v1-r0` (offline).
