| split | system | n | valid & non-empty | mean shape IoU | median abs aspect err | mean silhouette err (vs teacher) | mean score |
|---|---|---|---|---|---|---|---|
| test | base Qwen (single-shot) | 52 | 0/52 (0%) | - | - | - | - |
| test | r2 fine-tuned, single-shot (greedy) | 52 | 52/52 (100%) | 0.95 | 3% | 0.129 | 92.2 |
| test | r2 fine-tuned, best-of-8 (T=0.8) | 52 | 52/52 (100%) | 0.97 | 1% | 0.085 | 92.3 |
| heldout-real | base Qwen (single-shot) | 30 | 0/30 (0%) | - | - | - | - |
| heldout-real | r2 fine-tuned, single-shot (greedy) | 30 | 30/30 (100%) | 0.93 | 5% | 0.311 | 92.4 |
| heldout-real | r2 fine-tuned, best-of-8 (T=0.8) | 30 | 30/30 (100%) | 0.97 | 1% | 0.230 | 92.3 |
