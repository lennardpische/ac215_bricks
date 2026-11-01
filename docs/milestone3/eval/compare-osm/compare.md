# Comparison: model 0 (massing) vs model 1 (studio)

- **model 0 (massing)**: `../../docs/milestone3/eval/model0-osm` (engine massing, target 1500)
- **model 1 (studio)**: `../../docs/milestone3/eval/studio-osm` (engine studio, no piece target)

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
| mean shape IoU (scale-invariant) | 0.667 | 0.614 | -0.053 | model 0 (massing) |
| median shape IoU (scale-invariant) | 0.716 | 0.677 | -0.039 | model 0 (massing) |
| median abs aspect-ratio error (%) | 16.5 | 18.6 | 2.05 | model 0 (massing) |
| mean abs aspect-ratio error (%) | 32.5 | 34.4 | 1.858 | model 0 (massing) |
| programs with a known scale | 13 | 1 | -12 | - |
| median abs height error (%), scale needed | 0.21 | 2.45 | 2.24 | not comparable (scale known for few studio models) |
| mean abs height error (%), scale needed | 4.028 | 2.45 | -1.578 | not comparable (scale known for few studio models) |
| mean ground-plate IoU at true scale, massing only | 0.501 | n/a | n/a | - |
| median ground-plate IoU at true scale, massing only | 0.421 | n/a | n/a | - |

## Per building

| building | valid model 0 (massing) | valid model 1 (studio) | score model 0 (massing) | score model 1 (studio) | pieces model 0 (massing) | pieces model 1 (studio) | weak/1k model 0 (massing) | weak/1k model 1 (studio) | shape IoU model 0 (massing) | shape IoU model 1 (studio) | aspect err % model 0 (massing) | aspect err % model 1 (studio) | h err % model 0 (massing) | h err % model 1 (studio) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arc | yes | yes | 93 | 89 | 1482 | 4203 | 0 | 2.62 | 0.49 | 0.517 | 30.8 | 19.6 | 0.09 | n/a |
| burj | yes | yes | 92 | 85 | 1463 | 4154 | 0 | 15.2 | 0.647 | 0.591 | 16.8 | 16.0 | -4.78 | n/a |
| cctv | yes | yes | 92 | 84 | 1503 | 10172 | 2.66 | 4.52 | 0.678 | 0.779 | -1.12 | 8.43 | -4.13 | n/a |
| citic | yes | yes | 92 | 85 | 1461 | 4740 | 0 | 7.59 | 1 | 0.877 | 16.5 | -8.74 | 0.21 | n/a |
| esb | yes | yes | 92 | 91 | 1497 | 6984 | 0 | 4.01 | 0.424 | 0.451 | -3.57 | 12.4 | -13.9 | -2.45 |
| giza | yes | yes | 94 | 88 | 1534 | 4042 | 0 | 2.97 | 0.964 | 0.392 | 4.8 | -59.7 | 4.76 | n/a |
| lowell | yes | n/a | 92 | n/a | 1503 | n/a | 1.33 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| patneff | yes | yes | 90 | 85 | 1492 | 4920 | 11.4 | 4.88 | 0.272 | 0.216 | n/a | n/a | n/a | n/a |
| petronas | yes | yes | 92 | 82 | 1377 | 8943 | 1.45 | 9.73 | 0.129 | 0.157 | -15.1 | -23.5 | 0.02 | n/a |
| shanghai | yes | yes | 95 | 86 | 1543 | 7955 | 0 | 7.29 | 0.868 | 0.857 | 75.9 | 18.6 | 0.06 | n/a |
| taipei | yes | yes | 91 | 80 | 1503 | 4731 | 5.99 | 9.93 | 0.754 | 0.768 | 149.2 | 150.7 | 0.14 | n/a |
| washington | yes | yes | 95 | 65 | 1455 | 4030 | 0 | 17.6 | 1 | 1 | -1.21 | 2.96 | -0.1 | n/a |
| willis | yes | yes | 95 | 83 | 1499 | 5803 | 0 | 8.79 | 0.782 | 0.763 | 42.7 | 57.4 | -16.1 | n/a |

![compare_rates](compare_rates.png)

![compare_shape_iou](compare_shape_iou.png)

![compare_aspect_error](compare_aspect_error.png)

![compare_weak](compare_weak.png)

![compare_height_error](compare_height_error.png)

![compare_score](compare_score.png)
