# Comparison: model 0 (massing) vs model 1 (studio)

- **model 0 (massing)**: `docs/milestone3/eval/model0` (engine massing, target 1500)
- **model 1 (studio)**: `docs/milestone3/eval/studio` (engine studio, no piece target)

**Engines differ** (model 0 (massing): massing, model 1 (studio): studio). The validator score is engine-specific and **not comparable** across engines; piece-target error applies to massing only; totals depend on model size (use weak joints per 1000 pieces). Compare on validity, shape IoU and aspect-ratio error, which are scale-invariant and computed the same way for both engines.

## Aggregate

| metric | model 0 (massing) | model 1 (studio) | delta (b - a) | better |
|---|---|---|---|---|
| programs | 13 | 12 | -1 | - |
| compile rate | 1 | 1 | 0 | - |
| validity rate | 1 | 1 | 0 | - |
| mean validator score (engine-specific) | 92.7 | 83.6 | -9.109 | not comparable (engine-specific) |
| mean pieces | 1485.5 | 5889.8 | 4404.2 | - |
| mean abs(pieces - target) (%), massing only | 1.847 | n/a | n/a | - |
| weak joints per 1000 pieces (mean) | 1.755 | 7.927 | 6.172 | model 0 (massing) |
| mean colours | 2.923 | 20.8 | 17.8 | model 1 (studio) |
| collisions (total) | 0 | 0 | 0 | - |
| floating (total) | 0 | 0 | 0 | - |
| weak joints (total) | 34 | 534 | 500 | - |
| programs with a spec | 12 | 12 | 0 | - |
| mean shape IoU (scale-invariant) | 0.877 | 0.775 | -0.102 | model 0 (massing) |
| median shape IoU (scale-invariant) | 0.982 | 0.851 | -0.131 | model 0 (massing) |
| median abs aspect-ratio error (%) | 4.365 | 7.37 | 3.005 | model 0 (massing) |
| mean abs aspect-ratio error (%) | 10.5 | 13.0 | 2.549 | model 0 (massing) |
| programs with a known scale | 13 | 1 | -12 | - |
| median abs height error (%), scale needed | 0.155 | 13.5 | 13.3 | not comparable (scale known for few studio models) |
| mean abs height error (%), scale needed | 3.033 | 13.5 | 10.4 | not comparable (scale known for few studio models) |
| mean ground-plate IoU at true scale, massing only | 0.706 | n/a | n/a | - |
| median ground-plate IoU at true scale, massing only | 0.742 | n/a | n/a | - |

## Per building

| building | valid model 0 (massing) | valid model 1 (studio) | score model 0 (massing) | score model 1 (studio) | pieces model 0 (massing) | pieces model 1 (studio) | weak/1k model 0 (massing) | weak/1k model 1 (studio) | shape IoU model 0 (massing) | shape IoU model 1 (studio) | aspect err % model 0 (massing) | aspect err % model 1 (studio) | h err % model 0 (massing) | h err % model 1 (studio) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arc | yes | yes | 93 | 89 | 1482 | 4203 | 0 | 2.62 | 0.971 | 0.897 | 2.55 | -6.25 | 0.09 | n/a |
| burj | yes | yes | 92 | 85 | 1463 | 4154 | 0 | 15.2 | 0.719 | 0.756 | -8.88 | -9.45 | -4.78 | n/a |
| cctv | yes | yes | 92 | 84 | 1503 | 10172 | 2.66 | 4.52 | 0.656 | 0.762 | -1.54 | 7.96 | 0.37 | n/a |
| citic | yes | yes | 92 | 85 | 1461 | 4740 | 0 | 7.59 | 1 | 0.877 | 12.8 | -11.7 | 0.21 | n/a |
| esb | yes | yes | 92 | 91 | 1497 | 6984 | 0 | 4.01 | 1 | 0.83 | 1.97 | 18.8 | 0.17 | 13.5 |
| giza | yes | yes | 94 | 88 | 1534 | 4042 | 0 | 2.97 | 0.994 | 0.39 | 4.26 | -59.9 | 4.98 | n/a |
| lowell | yes | n/a | 92 | n/a | 1503 | n/a | 1.33 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| patneff | yes | yes | 90 | 85 | 1492 | 4920 | 11.4 | 4.88 | 0.614 | 0.545 | -25.8 | -1.65 | -25.5 | n/a |
| petronas | yes | yes | 92 | 82 | 1377 | 8943 | 1.45 | 9.73 | 0.658 | 0.485 | -15.2 | -23.6 | 0.02 | n/a |
| shanghai | yes | yes | 95 | 86 | 1543 | 7955 | 0 | 7.29 | 0.914 | 0.903 | 42.4 | -4.01 | 0.06 | n/a |
| taipei | yes | yes | 91 | 80 | 1503 | 4731 | 5.99 | 9.93 | 1 | 0.982 | 4.47 | 5.12 | 0.14 | n/a |
| washington | yes | yes | 95 | 65 | 1455 | 4030 | 0 | 17.6 | 1 | 1 | -2.88 | 1.22 | -0.1 | n/a |
| willis | yes | yes | 95 | 83 | 1499 | 5803 | 0 | 8.79 | 1 | 0.873 | -3.23 | 6.78 | -0.01 | n/a |

![compare_rates](compare_rates.png)

![compare_shape_iou](compare_shape_iou.png)

![compare_aspect_error](compare_aspect_error.png)

![compare_weak](compare_weak.png)

![compare_height_error](compare_height_error.png)

![compare_score](compare_score.png)
