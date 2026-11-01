# Comparison: v0 vs v0.3

- **v0**: `docs/milestone3/eval/model0` (engine massing, target 1500)
- **v0.3**: `docs/milestone3/eval/model0-v03` (engine massing, target 1500)

## Aggregate

| metric | v0 | v0.3 | delta (b - a) | better |
|---|---|---|---|---|
| programs | 13 | 13 | 0 | - |
| compile rate | 1 | 1 | 0 | - |
| validity rate | 1 | 1 | 0 | - |
| mean validator score | 92.7 | 92.2 | -0.461 | v0 |
| mean abs(pieces - target) (%) | 1.847 | 1.145 | -0.702 | v0.3 |
| mean colours | 2.923 | 4.846 | 1.923 | v0.3 |
| collisions (total) | 0 | 0 | 0 | - |
| floating (total) | 0 | 0 | 0 | - |
| weak joints (total) | 34 | 26 | -8 | v0.3 |
| programs with a spec | 12 | 12 | 0 | - |
| median abs height error (%) | 0.155 | 0.18 | 0.025 | v0 |
| mean abs height error (%) | 3.033 | 3.279 | 0.246 | v0 |
| mean footprint IoU | 0.688 | 0.711 | 0.023 | v0.3 |
| median footprint IoU | 0.738 | 0.691 | -0.047 | v0 |

## Per building

| building | score v0 | score v0.3 | h err % v0 | h err % v0.3 | IoU v0 | IoU v0.3 |
|---|---|---|---|---|---|---|
| arc | 93 | 93 | 0.09 | -0.54 | 0.35 | 0.391 |
| burj | 92 | 92 | -4.78 | -0.21 | 0.697 | 0.688 |
| cctv | 92 | 91 | 0.37 | -0.06 | 0.388 | 0.381 |
| citic | 92 | 92 | 0.21 | 0.15 | 0.778 | 0.694 |
| esb | 92 | 92 | 0.17 | -0.05 | 0.938 | 0.885 |
| giza | 94 | 94 | 4.98 | 2.66 | 0.947 | 1 |
| lowell | 92 | 91 | n/a | n/a | n/a | n/a |
| patneff | 90 | 91 | -25.5 | 34.7 | 0.409 | 0.578 |
| petronas | 92 | 92 | 0.02 | -0.05 | 0.661 | 0.622 |
| shanghai | 95 | 93 | 0.06 | 0.24 | 0.442 | 0.443 |
| taipei | 91 | 92 | 0.14 | -0 | 0.886 | 0.852 |
| washington | 95 | 94 | -0.1 | -0.59 | 0.871 | 1 |
| willis | 95 | 92 | -0.01 | 0.1 | 0.886 | 1 |

![compare_rates](compare_rates.png)

![compare_score](compare_score.png)

![compare_height_error](compare_height_error.png)

![compare_iou](compare_iou.png)
