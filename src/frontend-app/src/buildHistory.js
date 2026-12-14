// "Your builds": the summaries of this browser's last generated buildings, kept in localStorage so a refresh can
// reopen one without generating it again. Only the summary is stored (name, scores, file links); the files
// themselves stay on the API, which keeps a shared copy for 7 days (api_service/outputs.py, `share`). Nothing
// leaves the browser: the list is per browser, like the anonymous user id (userId.js).

export const BUILDS_KEY = "brickedup.builds";
export const MAX_BUILDS = 20;
// Large or per-run fields the list does not need to reopen a build.
const DROP = ["log", "agent", "generator", "brickspec"];

function defaultStorage() {
  try {
    return globalThis.localStorage ?? null;
  } catch {
    return null;   // reading localStorage itself throws when the browser blocks site data
  }
}

const usable = b => b && typeof b.run_id === "string" && typeof b.files?.model === "string";

export function loadBuilds(storage = defaultStorage()) {
  try {
    const list = JSON.parse(storage?.getItem(BUILDS_KEY) ?? "[]");
    return Array.isArray(list) ? list.filter(usable).slice(0, MAX_BUILDS) : [];
  } catch {
    return [];      // missing, blocked or not JSON: start a new list
  }
}

// Put a finished build first (once: rebuilding the same run moves it up) and return the new list.
export function addBuild(summary, storage = defaultStorage(), now = Date.now()) {
  if (!usable(summary)) return loadBuilds(storage);
  const entry = { ...summary, savedAt: now };
  for (const k of DROP) delete entry[k];
  const list = [entry, ...loadBuilds(storage).filter(b => b.run_id !== entry.run_id)].slice(0, MAX_BUILDS);
  try {
    storage?.setItem(BUILDS_KEY, JSON.stringify(list));
  } catch {
    // storage full or blocked: the list still shows for this page load
  }
  return list;
}
