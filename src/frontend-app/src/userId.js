// The anonymous user id: there are no accounts, so the API counts each browser's daily generations by this id
// (X-User-Id). It is made once and kept in localStorage. The API accepts 8-64 characters of A-Z a-z 0-9 _ -;
// anything else stored under the key (an old format, a hand edit) is replaced. Without storage (a private window,
// storage blocked) the id lasts for this page load only, and the API falls back to counting by IP if it never
// arrives. Contract: docs/milestone5/JOBS-AND-LIMITS.md.

export const USER_ID_KEY = "brickedup.userId";
export const USER_ID_PATTERN = /^[A-Za-z0-9_-]{8,64}$/;

function newId(cryptoApi = globalThis.crypto) {
  if (cryptoApi?.randomUUID) return cryptoApi.randomUUID();
  const bytes = new Uint8Array(16);
  if (cryptoApi?.getRandomValues) cryptoApi.getRandomValues(bytes);
  else for (let i = 0; i < bytes.length; i++) bytes[i] = Math.floor(Math.random() * 256);
  return [...bytes].map(b => b.toString(16).padStart(2, "0")).join("");
}

function defaultStorage() {
  try {
    return globalThis.localStorage ?? null;
  } catch {
    return null;   // reading localStorage itself throws when the browser blocks site data
  }
}

let pageId = null;   // used when nothing can be stored

export function getUserId(storage = defaultStorage(), cryptoApi = globalThis.crypto) {
  try {
    const kept = storage?.getItem(USER_ID_KEY);
    if (kept && USER_ID_PATTERN.test(kept)) return kept;
    const id = newId(cryptoApi);
    storage?.setItem(USER_ID_KEY, id);
    if (storage) return id;
  } catch {
    // storage full or blocked: fall through to a per-page id
  }
  pageId ??= newId(cryptoApi);
  return pageId;
}

// For tests: forget the per-page id.
export function resetPageUserId() {
  pageId = null;
}
