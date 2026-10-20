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
