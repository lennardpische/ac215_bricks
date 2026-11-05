| split | system | training | valid & non-empty | mean shape IoU | median abs aspect err | mean silhouette err |
|---|---|---|---|---|---|---|
| test | Qwen2.5-Coder-0.5B r4 single | 600 steps, 1.12 ep, 4,700 s | 53/53 (100%) | 0.95 | 4% | 0.108 |
| test | Qwen2.5-Coder-0.5B r4 best-of-8 | same | 53/53 (100%) | 0.97 | 1% | 0.118 |
| test | Qwen3.5-0.8B single | 177 steps, 0.33 ep, 2,915 s | 51/53 (96%) | 0.94 | 5% | 0.127 |
| test | Qwen3.5-0.8B best-of-8 | same | not run (time) | | | |
| heldout-real | Qwen2.5-Coder-0.5B r4 single | 600 steps, 1.12 ep, 4,700 s | 30/30 (100%) | 0.94 | 4% | 0.226 |
| heldout-real | Qwen2.5-Coder-0.5B r4 best-of-8 | same | 30/30 (100%) | 0.97 | 1% | 0.236 |
| heldout-real | Qwen3.5-0.8B single | 177 steps, 0.33 ep, 2,915 s | 29/30 (97%) | 0.93 | 4% | 0.259 |
| heldout-real | Qwen3.5-0.8B best-of-8 | same | 30/30 (100%) | 0.97 | 1% | 0.274 |
