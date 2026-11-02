# Run card: qwen05-spec-v4-r3

- base model: `Qwen/Qwen2.5-Coder-0.5B-Instruct`; method: LoRA r=16 alpha=32 dropout=0.05 targets=['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj']
- data: train 1880 / val 47 examples (dropped over max_length 800: 0 / 0)
- device: mps; torch 2.15.0; transformers 4.57.6; peft 0.21.2
- steps: 400; wall time 3101.4 s; peak RSS 1.13 GB
- train loss first/last: 0.863 -> 0.0981; eval loss first/last: 0.9804848432540894 -> 0.15205037593841553
- trainable params: 8798208 of 502830976

W&B: project `brickedup`, run `qwen05-spec-v4-r3` (offline).
