| group | model | n | expected shape IoU vs ref (failures = 0) | expected shape IoU vs OSM (failures = 0), real landmarks with OSM spec |
|---|---|---|---|---|
| heldout_real_building | SmolLM2-135M FT (v1) | 20 | 0.29 | 0.29 (n=13) |
| heldout_real_building | Qwen r0 (v1) | 20 | 0.34 | 0.28 (n=13) |
| heldout_real_building | Qwen r1 (v2: v1 + distill) | 20 | 0.51 | 0.52 (n=13) |
| heldout_family | SmolLM2-135M FT (v1) | 10 | 0.17 | - |
| heldout_family | Qwen r0 (v1) | 10 | 0.72 | - |
| heldout_family | Qwen r1 (v2: v1 + distill) | 10 | 0.44 | - |
| heldout_building | SmolLM2-135M FT (v1) | 10 | 0.28 | - |
| heldout_building | Qwen r0 (v1) | 10 | 0.49 | - |
| heldout_building | Qwen r1 (v2: v1 + distill) | 10 | 0.64 | - |
| ALL | SmolLM2-135M FT (v1) | 40 | 0.26 | 0.29 (n=13) |
| ALL | Qwen r0 (v1) | 40 | 0.47 | 0.28 (n=13) |
| ALL | Qwen r1 (v2: v1 + distill) | 40 | 0.52 | 0.52 (n=13) |

Paired (valid & non-empty in both r0 and r1, n=21): mean shape IoU vs ref r0 0.82, r1 0.70; r1 better on 5, worse on 12, tied 4
