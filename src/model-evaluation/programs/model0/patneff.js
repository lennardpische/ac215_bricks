// Model-0 program for `patneff`: the hand-written entry in src/compiler/js/massing.js, as a program file.
// Written by `model-evaluation export-programs`.
module.exports = (api) => {
  const entry = api.BUILDINGS['patneff'];
  if (!entry) throw new Error('massing.js has no building patneff');
  return entry;
};
