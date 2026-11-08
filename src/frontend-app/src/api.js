// The api-service client: every request the frontend makes goes through here.
// Endpoints and shapes are documented in src/api-service/docs/API.md (and live at <API>/docs).
import { API_BASE_URL } from "./config.js";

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
export const predict = body => request("/api/v1/predict", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});
// model.json can be several MB for studio buildings; fetched separately from the summary.
export const getFile = path => request(path);
