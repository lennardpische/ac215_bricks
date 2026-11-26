// Small, realistic API responses for component tests: the shapes GET /api/v1/models, GET /api/v1/health and
// POST /api/v1/predict return (api-service main.py and predict.py), cut down to a few buildings.

export const models = (over = {}) => ({
  engines: {
    massing: {
      available: true, reason: null,
      programs: [
        { key: "giza", name: "Pyramids of Giza", city: "Giza" },
        { key: "washington", name: "Washington Monument", city: "Washington, D.C." },
      ],
    },
    studio: {
      available: true, reason: null,
      programs: [
        { key: "harvard-hall", name: "Harvard Hall", city: "Cambridge" },
        { key: "cctv", name: "CCTV Headquarters" },
      ],
    },
  },
  modes: { catalogue: true, program: true, generate: false },
  limits: { program_max_bytes: 200000, program_timeout_s: 120, target_min: 60, target_max: 20000 },
  ...over,
});

export const health = (over = {}) => ({
  status: "ok", node: "v20.18.1", data_dir: "/data", generate: false, generate_reason: "mode=generate is turned off",
  revision: null, service: null, ...over,
});

export const result = (over = {}) => ({
  run_id: "v1-massing-giza-t1500-v0", key: "giza", name: "Pyramids of Giza", engine: "massing", mode: "catalogue",
  cached: false, pieces: 1487, score: 95, valid: true, scale: "1:650", colours: 4, dropped_cells: 0, target: 1500,
  validation: { valid: true, score: 95, collisions: 0, floating: 0, disconnected: 0, weak: 3, errors: [], warnings: [] },
  files: {
    model: "/outputs/v1-massing-giza-t1500-v0/model.json",
    ldr: "/outputs/v1-massing-giza-t1500-v0/model.ldr",
    parts: "/outputs/v1-massing-giza-t1500-v0/parts.csv",
  },
  compile_seconds: 2.345, request_id: "req-123", generator: null,
  ...over,
});
