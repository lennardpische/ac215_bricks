| split_reason | model | valid & non-empty | shape IoU vs ref (mean) | abs aspect err vs ref (median) | shape IoU vs OSM (mean, n) | abs aspect err vs OSM (median) |
|---|---|---|---|---|---|---|
| heldout_real_building | reference (gold) | 20/20 | 1.00 | 0% | 0.74 (n=13) | 27% |
| heldout_real_building | SmolLM2-135M FT (v1) | 7/20 | 0.82 | 86% | 0.75 (n=5) | 191% |
| heldout_real_building | Qwen r0 (v1) | 8/20 | 0.85 | 68% | 0.74 (n=5) | 72% |
| heldout_real_building | Qwen r1 (v2: v1 + distill) | 14/20 | 0.72 | 55% | 0.67 (n=10) | 55% |
| heldout_family | reference (gold) | 10/10 | 1.00 | 0% | - (n=0) | - |
| heldout_family | SmolLM2-135M FT (v1) | 2/10 | 0.84 | 4% | - (n=0) | - |
| heldout_family | Qwen r0 (v1) | 9/10 | 0.80 | 3% | - (n=0) | - |
| heldout_family | Qwen r1 (v2: v1 + distill) | 8/10 | 0.55 | 9% | - (n=0) | - |
| heldout_building | reference (gold) | 10/10 | 1.00 | 0% | - (n=0) | - |
| heldout_building | SmolLM2-135M FT (v1) | 3/10 | 0.94 | 20% | - (n=0) | - |
| heldout_building | Qwen r0 (v1) | 6/10 | 0.81 | 7% | - (n=0) | - |
| heldout_building | Qwen r1 (v2: v1 + distill) | 9/10 | 0.71 | 42% | - (n=0) | - |
| ALL | reference (gold) | 40/40 | 1.00 | 0% | 0.74 (n=13) | 27% |
| ALL | SmolLM2-135M FT (v1) | 12/40 | 0.85 | 76% | 0.75 (n=5) | 191% |
| ALL | Qwen r0 (v1) | 23/40 | 0.82 | 15% | 0.74 (n=5) | 72% |
| ALL | Qwen r1 (v2: v1 + distill) | 31/40 | 0.68 | 42% | 0.67 (n=10) | 55% |
