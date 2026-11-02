| split | system | n | valid & non-empty | mean shape IoU | median abs aspect err | mean silhouette err (vs v2 teacher) |
|---|---|---|---|---|---|---|
| test | r3 single-shot (spec-v4 eval) | 53 | 51/53 (96%) | 0.95 | 3% | 0.139 |
| test | r3 best-of-8 (no keyword rerank) | 53 | 53/53 (100%) | 0.98 | 1% | 0.115 |
| test | r4 single-shot (greedy) | 53 | 53/53 (100%) | 0.95 | 4% | 0.108 |
| test | r4 best-of-8 (T=0.8, keyword rerank) | 53 | 53/53 (100%) | 0.97 | 1% | 0.118 |
| heldout-real | r3 single-shot (spec-v4 eval) | 30 | 29/30 (97%) | 0.94 | 12% | 0.304 |
| heldout-real | r3 best-of-8 (no keyword rerank) | 30 | 30/30 (100%) | 0.97 | 1% | 0.289 |
| heldout-real | r4 single-shot (greedy) | 30 | 30/30 (100%) | 0.94 | 4% | 0.226 |
| heldout-real | r4 best-of-8 (T=0.8, keyword rerank) | 30 | 30/30 (100%) | 0.97 | 1% | 0.236 |
