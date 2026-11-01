# Comparison: v0 vs v0.3

- **v0**: `docs/milestone3/eval/model0` (engine massing, target 1500)
- **v0.3**: `docs/milestone3/eval/model0-v03` (engine massing, target 1500)

## Aggregate

| metric | v0 | v0.3 | delta (b - a) | better |
|---|---|---|---|---|
| programs | 13 | 13 | 0 | - |
| compile rate | 1 | 1 | 0 | - |
| validity rate | 1 | 1 | 0 | - |
| mean validator score (engine-specific) | 92.7 | 92.2 | -0.461 | v0 |
| mean pieces | 1485.5 | 1503.9 | 18.4 | - |
| mean abs(pieces - target) (%), massing only | 1.847 | 1.145 | -0.702 | v0.3 |
| weak joints per 1000 pieces (mean) | 1.755 | 1.338 | -0.417 | v0.3 |
| mean colours | 2.923 | 4.846 | 1.923 | v0.3 |
| collisions (total) | 0 | 0 | 0 | - |
| floating (total) | 0 | 0 | 0 | - |
| weak joints (total) | 34 | 26 | -8 | - |
| programs with a spec | 12 | 12 | 0 | - |
| mean shape IoU (scale-invariant) | 0.877 | 0.896 | 0.019 | v0.3 |
| median shape IoU (scale-invariant) | 0.982 | 0.962 | -0.02 | v0 |
| median abs aspect-ratio error (%) | 4.365 | 5.185 | 0.82 | v0 |
| mean abs aspect-ratio error (%) | 10.5 | 11.2 | 0.675 | v0 |
| programs with a known scale | 13 | 13 | 0 | - |
| median abs height error (%), scale needed | 0.155 | 0.18 | 0.025 | v0 |
| mean abs height error (%), scale needed | 3.033 | 3.279 | 0.246 | v0 |
| mean ground-plate IoU at true scale, massing only | 0.706 | 0.718 | 0.012 | v0.3 |
| median ground-plate IoU at true scale, massing only | 0.742 | 0.764 | 0.022 | v0.3 |

## Per building

| building | valid v0 | valid v0.3 | score v0 | score v0.3 | pieces v0 | pieces v0.3 | weak/1k v0 | weak/1k v0.3 | shape IoU v0 | shape IoU v0.3 | aspect err % v0 | aspect err % v0.3 | h err % v0 | h err % v0.3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arc | yes | yes | 93 | 93 | 1482 | 1497 | 0 | 0 | 0.971 | 1 | 2.55 | 1.03 | 0.09 | -0.54 |
| burj | yes | yes | 92 | 92 | 1463 | 1519 | 0 | 0 | 0.719 | 0.787 | -8.88 | -3.77 | -4.78 | -0.21 |
| cctv | yes | yes | 92 | 91 | 1503 | 1495 | 2.66 | 5.35 | 0.656 | 0.672 | -1.54 | -2.11 | 0.37 | -0.06 |
| citic | yes | yes | 92 | 92 | 1461 | 1446 | 0 | 0 | 1 | 0.96 | 12.8 | 6.95 | 0.21 | 0.15 |
| esb | yes | yes | 92 | 92 | 1497 | 1525 | 0 | 0 | 1 | 0.963 | 1.97 | -2.69 | 0.17 | -0.05 |
| giza | yes | yes | 94 | 94 | 1534 | 1510 | 0 | 0 | 0.994 | 0.997 | 4.26 | 1.62 | 4.98 | 2.66 |
| lowell | yes | yes | 92 | 91 | 1503 | 1491 | 1.33 | 5.37 | n/a | n/a | n/a | n/a | n/a | n/a |
| patneff | yes | yes | 90 | 91 | 1492 | 1496 | 11.4 | 6.68 | 0.614 | 0.694 | -25.8 | 32.2 | -25.5 | 34.7 |
| petronas | yes | yes | 92 | 92 | 1377 | 1496 | 1.45 | 0 | 0.658 | 0.729 | -15.2 | -15.6 | 0.02 | -0.05 |
| shanghai | yes | yes | 95 | 93 | 1543 | 1516 | 0 | 0 | 0.914 | 0.946 | 42.4 | 48.6 | 0.06 | 0.24 |
| taipei | yes | yes | 91 | 92 | 1503 | 1563 | 5.99 | 0 | 1 | 1 | 4.47 | 12.7 | 0.14 | -0 |
| washington | yes | yes | 95 | 94 | 1455 | 1504 | 0 | 0 | 1 | 1 | -2.88 | 6.6 | -0.1 | -0.59 |
| willis | yes | yes | 95 | 92 | 1499 | 1493 | 0 | 0 | 1 | 1 | -3.23 | -0.05 | -0.01 | 0.1 |

![compare_rates](compare_rates.png)

![compare_shape_iou](compare_shape_iou.png)

![compare_aspect_error](compare_aspect_error.png)

![compare_weak](compare_weak.png)

![compare_height_error](compare_height_error.png)

![compare_score](compare_score.png)
