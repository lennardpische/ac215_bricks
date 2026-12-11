// The api-service client: every request the frontend makes goes through here.
// Endpoints and shapes are documented in src/api-service/docs/API.md (and live at <API>/docs).
import { API_BASE_URL } from "./config.js";
import { getUserId } from "./userId.js";

export class ApiError extends Error {
  constructor(message, status, log, requestId) {
    super(message);
    this.status = status;
    this.log = log;               // compiler output, when the API sends one (detail.log)
    this.requestId = requestId;   // X-Request-ID: the key to this request's lines in Cloud Logging
  }
}

// The API reports errors as {detail}, where detail is a message, {error, log} for compiler failures, or a list of
// validation problems (FastAPI's 422). Turn all three into one readable message.
function errorMessage(detail, status) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map(d => `${(d.loc || []).slice(1).join(".")}: ${d.msg}`).join("; ");
  if (detail && typeof detail === "object") return detail.error || JSON.stringify(detail);
  return `HTTP ${status}`;
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(apiUrl(path), options);
  } catch (err) {
    if (err.name === "AbortError") throw err;   // the caller cancelled: not an API problem
    // fetch only rejects when no response arrived: API down, wrong address, or blocked by CORS.
    throw new ApiError(`Cannot reach the API at ${API_BASE_URL} (${err.message})`, 0);
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = body.detail ?? body;
    throw new ApiError(errorMessage(detail, response.status), response.status, detail?.log,
                       response.headers.get("X-Request-ID"));
  }
  return body;
}

// The API returns file links relative to itself (/api/outputs/...): make them absolute.
export function apiUrl(path) {
  return /^https?:\/\//.test(path) ? path : `${API_BASE_URL}${path.startsWith("/") ? "" : "/"}${path}`;
}

export const getHealth = () => request("/api/v1/health");
export const getModels = () => request("/api/v1/models");
// Requests that spend the user's daily generations carry the anonymous user id (X-User-Id); the API counts by it.
// Only those: catalogue builds and file downloads cost nothing, and leaving the header off keeps them working
// against an API whose CORS rules predate it.
const userHeader = () => ({ "X-User-Id": getUserId() });
const post = (path, body, signal, headers = {}) => request(path, {
  method: "POST",
  headers: { "Content-Type": "application/json", ...headers },
  body: JSON.stringify(body),
  signal,
});
export const predict = (body, signal) =>
  post("/api/v1/predict", body, signal, body?.mode === "generate" ? userHeader() : {});
// model.json can be several MB for studio buildings; fetched separately from the summary.
export const getFile = path => request(path);

// Generating a building that is not in the catalogue takes tens of seconds, so it runs as a job on the API:
// POST /api/v1/jobs starts it, GET /api/v1/jobs/{id} reports status and stage, DELETE cancels it.
// Contract: docs/milestone4/GENERATE-JOBS.md.
export const startJob = (body, signal) => post("/api/v1/jobs", body, signal, userHeader());
export const getJob = id => request(`/api/v1/jobs/${encodeURIComponent(id)}`);
export const cancelJob = id => request(`/api/v1/jobs/${encodeURIComponent(id)}`, { method: "DELETE" });

export const POLL_MS = 1500;
const FINAL = new Set(["succeeded", "failed", "cancelled"]);
const MISSED_POLLS = 3;   // polls in a row that may fail (a network blip) before giving up

// The error a cancelled generation rejects with; check with isCancelled(err).
const cancelled = () => Object.assign(new Error("Generation cancelled"), { name: "AbortError" });
export const isCancelled = err => err?.name === "AbortError";

function wait(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(cancelled());
    const timer = setTimeout(resolve, ms);
    signal?.addEventListener("abort", () => { clearTimeout(timer); reject(cancelled()); }, { once: true });
  });
}

// Generate a building and resolve with the same body /predict returns. onUpdate(job) is called with every new
// job state ({status, stage, message, elapsed_s, ...}) for the progress display. Aborting `signal` cancels the job
// on the API too. An API without the jobs endpoints (404/405) gets the blocking POST /predict instead.
export async function generate(body, { onUpdate = () => {}, signal, pollMs = POLL_MS } = {}) {
  const req = { ...body, mode: "generate" };
  let job;
  try {
    job = await startJob(req, signal);
  } catch (err) {
    if (err.status !== 404 && err.status !== 405) throw err;
    onUpdate({ status: "running", stage: "generating", blocking: true });
    return predict(req, signal);
  }
  onUpdate(job);
  let missed = 0;
  while (!FINAL.has(job.status)) {
    try {
      await wait(pollMs, signal);
    } catch (err) {
      cancelJob(job.id).catch(() => {});      // best effort: stop the paid LLM run as well
      throw err;
    }
    try {
      job = await getJob(job.id);
      missed = 0;
    } catch (err) {
      if (err.status === 404) throw new ApiError("The API no longer knows this generation (it may have restarted).", 404);
      if (err.status !== 0 || ++missed >= MISSED_POLLS) throw err;
      continue;
    }
    onUpdate(job);
  }
  if (job.status === "succeeded") return job.result;
  if (job.status === "cancelled") throw cancelled();
  const { status = 500, detail } = job.error ?? {};
  throw new ApiError(errorMessage(detail, status), status, detail?.log);
}
