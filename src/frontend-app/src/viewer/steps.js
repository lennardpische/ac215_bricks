// Build steps: which parts each step adds, and where the model's named sections start. Plain data, no three.js, so
// it is easy to test.
//
// model.json (studio engine) has steps[i] = {parts: [part index, ...], label, group, sub, focus} in build order,
// and groups[g] = {name, ...}: the manual's sections ("Base and the Mall", "Shaft stage 1", ...). Every part is in
// exactly one step.
//
// The player's position is k = how many steps are done: 0 = empty baseplate area, steps.length = finished model.
// Step k (1-based for people) is steps[k - 1], the one just placed.

// stepOf[part index] = the index of the step that places it (-1 if no step does: always shown).
export function stepOfParts(model) {
  const stepOf = new Int32Array(model.parts.length).fill(-1);
  model.steps.forEach((s, i) => s.parts.forEach(p => { stepOf[p] = i; }));
  return stepOf;
}

// Part indices ordered by step (stable within a step), so "everything up to step k" is a prefix of the list.
export function orderByStep(partIndices, stepOf) {
  return [...partIndices].sort((a, b) => stepOf[a] - stepOf[b]);
}

// How many of `ordered` (sorted by step) are placed once k steps are done: all with step < k, and the step -1 ones.
export function countDone(ordered, stepOf, k) {
  let lo = 0, hi = ordered.length;
  while (lo < hi) {                       // first index whose step is >= k
    const mid = (lo + hi) >> 1;
    if (stepOf[ordered[mid]] < k) lo = mid + 1; else hi = mid;
  }
  return lo;
}

// The sections of the build, in order: [{name, start}] where start is the k at which the section begins.
export function sections(model) {
  const out = [];
  model.steps.forEach((s, i) => {
    const name = model.groups?.[s.group]?.name ?? s.label ?? "Build";
    if (!out.length || out[out.length - 1].name !== name || out[out.length - 1].group !== s.group) {
      out.push({ name, group: s.group, start: i });
    }
  });
  return out;
}

// The section a position k is in (the one containing the step just placed); null before the first step.
export function sectionAt(secs, k) {
  if (k <= 0) return null;
  let found = null;
  for (const s of secs) if (s.start <= k - 1) found = s; else break;
  return found;
}

// Section boundaries are the positions where a section starts (its steps all still to come), plus the end.
// "Next section" goes to the next boundary after k (finishing the current section); "previous" to the one before.
export function nextBoundary(secs, k, total) {
  const b = secs.map(s => s.start).find(start => start > k);
  return b ?? total;
}
export function prevBoundary(secs, k) {
  const before = secs.map(s => s.start).filter(start => start < k);
  return before.length ? before[before.length - 1] : 0;
}

// What step k places, as a parts list: [{type, colour, count}], most numerous first.
export function partsOfStep(model, k) {
  return k >= 1 && k <= model.steps.length ? partsInRange(model, k - 1, k) : [];
}

// What steps from..to-1 (0-based) place together, as a parts list: one manual page's parts.
export function partsInRange(model, from, to) {
  return countParts(model, model.steps.slice(from, to).flatMap(s => s.parts));
}

// Every part of the model (including any no step places), as a parts list: the manual's inventory.
export function inventory(model) {
  return countParts(model, model.parts.map((_, i) => i));
}

function countParts(model, indices) {
  const counts = new Map();
  for (const pi of indices) {
    const p = model.parts[pi];
    const key = `${p.t}|${p.c}`;
    if (!counts.has(key)) counts.set(key, { type: p.t, colour: p.c, count: 0 });
    counts.get(key).count += 1;
  }
  return [...counts.values()].sort((a, b) => b.count - a.count || a.type.localeCompare(b.type));
}

// The instruction manual's pages: one per section, [{n, name, start, end}] where the page covers positions
// start..end (its steps are start..end-1, 0-based) and shows the model after `end` steps.
export function manualPages(model) {
  const secs = sections(model);
  return secs.map((s, i) => ({ n: i + 1, name: s.name, start: s.start, end: secs[i + 1]?.start ?? model.steps.length }));
}
