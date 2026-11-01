## Caveats for this run (read before quoting the numbers)

- **No scale in studio models.** Studio designs are built by eye at a scale the author describes; model.json stores
  no metres per stud. Absolute height error is reported only where the description states "1 stud = X m" (ESB:
  2.8 m), and that height includes the mooring mast while the spec gives the 381 m roof. Use shape IoU and
  aspect-ratio error, which need no scale, to compare with model 0.
- **Studio scenes are sites, not single buildings.** They include streets, plazas, trees, people and neighbours
  (other Loop towers, the Suria KLCC mall, the lesser Giza pyramids). Setting parts are ignored and only connected
  masses that reach half the building height count as the building, but tall neighbours stay: Giza's "building" is
  Khufu plus Khafre, which lowers its shape IoU and aspect against a single-pyramid spec.
- **Studio designs exaggerate or compress proportions on purpose** (readability at brick scale), so aspect error
  partly measures design choice, not compiler error.
- **The validator score is engine-specific.** Studio's score adds liveliness credits and penalises weak joints
  differently; do not compare it with model 0's. Piece targets do not apply: pieces are reported only.
- The spec is the same approximate hand-entered `specs/landmarks.jsonl` as model 0 (see its notes).
