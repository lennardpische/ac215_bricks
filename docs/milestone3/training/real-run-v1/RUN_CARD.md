# Run card: smollm2-135m-lora-r16-v1-mac

- base model: `HuggingFaceTB/SmolLM2-135M-Instruct`; method: LoRA r=16 alpha=32 dropout=0.05 targets=['q_proj', 'k_proj', 'v_proj', 'o_proj', 'gate_proj', 'up_proj', 'down_proj']
- data: train 1331 / val 24 examples (dropped over max_length 1536: 6 / 0)
- device: mps; torch 2.15.0; transformers 4.57.6; peft 0.21.2
- steps: 300; wall time 330.9 s; peak RSS 1.3 GB
- train loss first/last: 1.3001 -> 0.3848; eval loss first/last: 1.3849927186965942 -> 0.218600332736969
- trainable params: 4884480 of 139399488

W&B: project `brickedup`, run `smollm2-135m-lora-r16-v1-mac` (offline).
