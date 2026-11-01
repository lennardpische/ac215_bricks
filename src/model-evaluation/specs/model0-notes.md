## Caveats for this run (read before quoting the numbers)

- **The spec is approximate.** `specs/landmarks.jsonl` is hand-entered from published (roof) heights and simple
  footprint shapes (rectangles, circles, a Y plan, two circles for Petronas), not surveyed and not from OSM. Each
  entry has a `confidence` and a `note`. CCTV, Burj, Petronas, Shanghai, Taipei and Pat Neff footprints are low
  confidence; Pat Neff's height (48 m) is a rough guess. Workstream E's OSM-based `buildings.jsonl` replaces it.
- **Absolute heights are nearly circular for model 0.** The 12 massing programs were written from these same
  published heights, so ~0% height error mostly checks that the compiler keeps the program's height at its scale.
  Informative cases: Burj (-4.8%: the spire is too thin to survive tiling), Giza (+5%: the program uses the as-built
  146.6 m, the spec today's 138.5 m), Pat Neff (-25%: program vs a rough spec).
- **Shape IoU and aspect-ratio error are the cross-engine metrics** (scale-invariant). Ground-plate IoU at true
  scale is massing only: Arc (four piers), CCTV (two leaning tower bases) and Shanghai score low on it by design.
- `lowell` (the 13th program, added after the M1 benchmark) has no spec entry, so its geometry is n/a.
- Pieces, scale, score and weak-joint counts reproduce `milestone1/baseline/metrics.csv` exactly at version 0.
