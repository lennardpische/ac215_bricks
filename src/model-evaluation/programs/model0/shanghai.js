// Model-0 program for `shanghai`: the hand-written entry in src/compiler/js/massing.js, as a program file.
// Written by `model-evaluation export-programs`.
module.exports = (api) => {
  const entry = api.BUILDINGS['shanghai'];
  if (!entry) throw new Error('massing.js has no building shanghai');
  return entry;
};
