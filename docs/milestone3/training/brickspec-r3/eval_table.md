| split | system | n | valid & non-empty | mean shape IoU | median abs aspect err | mean silhouette err (vs v2 teacher) | mean score |
|---|---|---|---|---|---|---|---|
| test | base Qwen (single-shot) | 53 | 0/53 (0%) | - | - | - | - |
| test | r3 fine-tuned, single-shot (greedy) | 53 | 51/53 (96%) | 0.95 | 3% | 0.139 | 92.2 |
| test | r3 fine-tuned, best-of-8 (T=0.8) | 53 | 53/53 (100%) | 0.98 | 1% | 0.115 | 92.2 |
| heldout-real | base Qwen (single-shot) | 30 | 0/30 (0%) | - | - | - | - |
| heldout-real | r3 fine-tuned, single-shot (greedy) | 30 | 29/30 (97%) | 0.94 | 12% | 0.304 | 92.6 |
| heldout-real | r3 fine-tuned, best-of-8 (T=0.8) | 30 | 30/30 (100%) | 0.97 | 1% | 0.289 | 92.4 |
