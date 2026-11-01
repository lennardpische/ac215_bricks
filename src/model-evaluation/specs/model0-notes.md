## Caveats for this run (read before quoting the numbers)

- **The spec is approximate.** `specs/landmarks.jsonl` is hand-entered from published heights and simple footprint
  shapes (rectangles, circles, a Y plan, two circles for Petronas), not surveyed and not from OSM. Each entry has a
  `confidence` and a `note`. CCTV, Burj, Petronas, Shanghai, Taipei and Pat Neff footprints are low confidence; Pat
  Neff's height (48 m) is a rough guess. Workstream E's OSM-based `buildings.jsonl` replaces it with the same loader.
- **Heights are nearly circular for model 0.** The 12 massing programs were written by hand from these same published
  heights, so ~0% height error mostly checks that the compiler reproduces the program's height at the chosen scale.
  The informative cases: Burj (-4.8%: the spire is too thin to survive tiling at 1:768), Giza (+5%: the program uses
  the as-built 146.6 m, the spec the current 138.5 m) and Pat Neff (-25%: program vs a rough spec). For generated
  programs (fine-tuned, Claude) height error is a real test.
- **IoU is measured at the ground plate.** Arc de Triomphe (0.35) stands on four piers, CCTV (0.39) on two leaning
  tower bases, and Shanghai (0.44) on a smaller ground plate than the 83 m circle: low ground IoU there is correct
  for the model but partly a property of the building. Programs whose ground plate fills the plan (ESB, Giza,
  Willis, Taipei, Washington) score 0.87-0.95.
- `lowell` (the 13th program, added after the M1 benchmark) has no spec entry, so its geometry is n/a.
- Pieces, scale, score and weak-joint counts reproduce `milestone1/baseline/metrics.csv` exactly at version 0.
