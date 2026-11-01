// Model-0 program for `burj`: the hand-written entry in src/compiler/js/massing.js, as a program file.
// Written by `model-evaluation export-programs`.
module.exports = (api) => {
  const entry = api.BUILDINGS['burj'];
  if (!entry) throw new Error('massing.js has no building burj');
  return entry;
};
