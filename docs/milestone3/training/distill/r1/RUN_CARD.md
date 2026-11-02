# Run card: qwen05-v2-r1

- base model: `Qwen/Qwen2.5-Coder-0.5B-Instruct`; method: LoRA r=16 alpha=32 dropout=0.05 targets=['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj']
- data: train 2063 / val 24 examples (dropped over max_length 1536: 6 / 0)
- device: mps; torch 2.15.0; transformers 4.57.6; peft 0.21.2
- steps: 300; wall time 793.5 s; peak RSS 0.92 GB
- train loss first/last: 1.2214 -> 0.2796; eval loss first/last: 1.2169731855392456 -> 0.18249548971652985
- trainable params: 8798208 of 502830976

W&B: project `brickedup`, run `qwen05-v2-r1` (offline).
