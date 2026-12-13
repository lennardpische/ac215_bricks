// The visitor's generations left today (GET /api/v1/limits). null when the API has no limits (404) or can't say
// (503 without Redis, network trouble): the page then just doesn't show the line.
import { useCallback, useEffect, useState } from "react";
import { getLimits } from "./api.js";
import { withLimitHit } from "./limits.js";

export default function useLimits(active) {
  const [limits, setLimits] = useState(null);
  const refresh = useCallback(() => {
    // Promise.resolve().then: a getLimits that throws or returns no promise also ends as null (a refresh can land
    // after a test has cleared its mocks: the page refreshes once more when a generation finishes).
    Promise.resolve().then(getLimits).then(l => setLimits(l ?? null), () => setLimits(null));
  }, []);
  useEffect(() => { if (active) refresh(); }, [active, refresh]);
  const noteLimitHit = useCallback(hit => setLimits(l => withLimitHit(l, hit)), []);
  return { limits, refresh, noteLimitHit };
}
