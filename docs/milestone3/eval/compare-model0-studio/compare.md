# Comparison: model 0 (massing) vs model 1 (studio)

- **model 0 (massing)**: `../../docs/milestone3/eval/model0` (engine massing, target 1500)
- **model 1 (studio)**: `../../docs/milestone3/eval/studio` (engine studio, target 1500)

## Aggregate

| metric | model 0 (massing) | model 1 (studio) | delta (b - a) | better |
|---|---|---|---|---|
| programs | 13 | 12 | -1 | - |
| compile rate | 1 | 1 | 0 | - |
| validity rate | 1 | 1 | 0 | - |
| mean validator score | 92.7 | 83.6 | -9.109 | model 0 (massing) |
| mean abs(pieces - target) (%) | 1.847 | 292.6 | 290.8 | model 0 (massing) |
| mean colours | 2.923 | 0 | -2.923 | model 0 (massing) |
| collisions (total) | 0 | 0 | 0 | - |
| floating (total) | 0 | 0 | 0 | - |
| weak joints (total) | 34 | 534 | 500 | model 0 (massing) |
| programs with a spec | 12 | 12 | 0 | - |
| median abs height error (%) | 0.155 | n/a | n/a | - |
| mean abs height error (%) | 3.033 | n/a | n/a | - |
| mean footprint IoU | 0.688 | n/a | n/a | - |
| median footprint IoU | 0.738 | n/a | n/a | - |

## Per building

| building | score model 0 (massing) | score model 1 (studio) | h err % model 0 (massing) | h err % model 1 (studio) | IoU model 0 (massing) | IoU model 1 (studio) |
|---|---|---|---|---|---|---|
| arc | 93 | 89 | 0.09 | n/a | 0.35 | n/a |
| burj | 92 | 85 | -4.78 | n/a | 0.697 | n/a |
| cctv | 92 | 84 | 0.37 | n/a | 0.388 | n/a |
| citic | 92 | 85 | 0.21 | n/a | 0.778 | n/a |
| esb | 92 | 91 | 0.17 | n/a | 0.938 | n/a |
| giza | 94 | 88 | 4.98 | n/a | 0.947 | n/a |
| lowell | 92 | n/a | n/a | n/a | n/a | n/a |
| patneff | 90 | 85 | -25.5 | n/a | 0.409 | n/a |
| petronas | 92 | 82 | 0.02 | n/a | 0.661 | n/a |
| shanghai | 95 | 86 | 0.06 | n/a | 0.442 | n/a |
| taipei | 91 | 80 | 0.14 | n/a | 0.886 | n/a |
| washington | 95 | 65 | -0.1 | n/a | 0.871 | n/a |
| willis | 95 | 83 | -0.01 | n/a | 0.886 | n/a |

![compare_rates](compare_rates.png)

![compare_score](compare_score.png)

![compare_height_error](compare_height_error.png)

![compare_iou](compare_iou.png)
