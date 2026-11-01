# Run card: smoke-smollm2-135m-lora

- base model: `HuggingFaceTB/SmolLM2-135M-Instruct`; method: LoRA r=16 alpha=32 dropout=0.05 targets=['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj']
- data: train 48 / val 6 examples (dropped over max_length 1024: 0 / 0)
- device: mps; torch 2.15.0; transformers 4.57.6; peft 0.21.2
- steps: 48; wall time 31.5 s; peak RSS 0.83 GB
- train loss first/last: 1.518 -> 0.1763; eval loss first/last: 1.5399441719055176 -> 0.1935635656118393
- trainable params: 4884480 of 139399488
- samples: {"n": 3, "compile_rate": 0.3333333333333333, "valid_rate": 0.3333333333333333}

W&B: project `brickedup`, run `smoke-smollm2-135m-lora` (offline).
