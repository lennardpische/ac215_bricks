# Run card: qwen05-spec-v3-r2

- base model: `Qwen/Qwen2.5-Coder-0.5B-Instruct`; method: LoRA r=16 alpha=32 dropout=0.05 targets=['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj']
- data: train 1863 / val 47 examples (dropped over max_length 640: 32 / 0)
- device: mps; torch 2.15.0; transformers 4.57.6; peft 0.21.2
- steps: 344; wall time 3601.9 s; peak RSS 0.87 GB
- train loss first/last: 0.8332 -> 0.1028; eval loss first/last: 0.9713538289070129 -> 0.1465085744857788
- trainable params: 8798208 of 502830976

W&B: project `brickedup`, run `qwen05-spec-v3-r2` (offline).
