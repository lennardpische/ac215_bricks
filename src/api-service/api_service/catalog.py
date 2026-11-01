"""The building catalogue, read from the compiler's own massing.js.

Asking the compiler instead of keeping a list here means the dropdown can never offer a building the compiler
does not know, and new entries (lowell today, LLM-written programs later) show up without touching this service.
"""

import functools
import json
import shutil
import subprocess
from pathlib import Path

from compiler import cli

MASSING_JS = cli.JS_ENTRY.parent / "massing.js"

# Prints [{key, name, city}, ...] for every entry in BUILDINGS. argv[1] is the path to massing.js.
_LIST_BUILDINGS = (
    "const M = require(process.argv[1]);"
    "console.log(JSON.stringify(Object.entries(M.BUILDINGS).map(([key, b]) => ({key, name: b.name, city: b.city || ''}))));"
)


# Returns every building the compiler knows, once per process (massing.js does not change while we run).
@functools.cache
def buildings() -> tuple[dict, ...]:
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("`node` not found on PATH; the compiler is JavaScript and needs Node 18+")
    out = subprocess.run([node, "-e", _LIST_BUILDINGS, str(Path(MASSING_JS))], capture_output=True, text=True, check=True, timeout=30)
    return tuple(json.loads(out.stdout))


def keys() -> set[str]:
    return {b["key"] for b in buildings()}


# ---------------------------------------------------------------- studio engine (M3 contract)

# Known studio programs live in src/compiler/studio/programs/<key>.js (workstream A); in the image, /compiler/studio.
STUDIO_PROGRAMS = cli.JS_ENTRY.parent.parent / "studio" / "programs"

# Prints [{key, name, city}] for the studio program files given as argv[1:]. Each exports {key, title, design()};
# the key is the file name, which is what `compiler --engine studio --buildings <key>` resolves.
# These are the repo's own programs (trusted), not user input.
_LIST_STUDIO = (
    "const path = require('path');"
    "const out = process.argv.slice(1).map(f => { let m = {}; try { m = require(f); } catch (e) {}"
    " const file = path.basename(f, '.js'); return {key: file, name: m.title || m.name || file, city: m.city || ''}; });"
    "console.log(JSON.stringify(out));"
)


@functools.cache
def studio_programs() -> tuple[dict, ...]:
    """Every studio program in the compiler's studio/programs folder; () before the studio engine is installed."""
    if not STUDIO_PROGRAMS.is_dir():
        return ()
    files = sorted(str(p) for p in STUDIO_PROGRAMS.glob("*.js"))
    if not files:
        return ()
    node = shutil.which("node")
    if node is None:
        return tuple({"key": Path(f).stem, "name": Path(f).stem, "city": ""} for f in files)
    out = subprocess.run([node, "-e", _LIST_STUDIO, *files], capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        return tuple({"key": Path(f).stem, "name": Path(f).stem, "city": ""} for f in files)
    return tuple(json.loads(out.stdout))


def programs(engine: str) -> tuple[dict, ...]:
    return buildings() if engine == "massing" else studio_programs()


def program_keys(engine: str) -> set[str]:
    return {b["key"] for b in programs(engine)}
