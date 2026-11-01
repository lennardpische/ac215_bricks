// Loads the vendored Brick Studio engine in Node. parts.js and compile.js are browser-style IIFEs that attach
// `Parts` and `Compiler` to `window` when it exists, else to globalThis; in Node they land on globalThis. Only the
// voxel compiler, validator and exporters run here: the THREE.js geometry in parts.js is built lazily and is never
// called, and kits.js is required by compile.js only when a design asks for B.options({ kit }).
"use strict";
require("./parts.js");
require("./compile.js");
module.exports = { Parts: globalThis.Parts, Compiler: globalThis.Compiler };
