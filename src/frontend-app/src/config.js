// Where the API lives. Set at runtime by /config.js (see public/config.js); a build-time VITE_API_BASE_URL wins
// for one-off builds. No trailing slash, so paths join cleanly.
const runtime = (typeof window !== "undefined" && window.BRICKEDUP_CONFIG) || {};

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || runtime.apiBaseUrl || "http://localhost:8000").replace(/\/+$/, "");
