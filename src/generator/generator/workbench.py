"""The designer agent's workbench: one program file it edits, the compiler, the renderer and the inspector.

Everything the designer's tools do happens here, so the loop (designer.py) only routes calls:
  write / edit / read      the program file, with every change saved as a numbered version
  compile                  `python -m compiler.cli pipeline --engine studio --program FILE` (compile.py), then a
                           report the model can act on: errors with the program's line numbers, weak joints and
                           floating parts named by sub-build with their cells, size, pieces, liveliness
  render                   node src/compiler/js/render_png.js on the last model.json -> PNG bytes
  inspect                  sub-builds, bill of materials, warnings in detail, cells of a sub-build
"""

from __future__ import annotations

import json
import subprocess
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from . import compile as compiler

PLATE_MM, STUD_MM = 3.2, 8.0


def render_script() -> Path | None:
    """render_png.js next to the installed compiler's js/run.js (editable install from ../compiler)."""
    try:
        import compiler.cli as ccli                                  # the compiler package
        p = Path(ccli.__file__).resolve().parent.parent / "js" / "render_png.js"
        return p if p.exists() else None
    except Exception:
        return None


@dataclass
class Version:
    n: int
    program: str
    notes: str
    path: str
    ok: bool = False
    valid: bool = False
    score: float = 0.0
    pieces: int = 0
    out_dir: str = ""


class Workbench:
    def __init__(self, key: str, out: Path, runner=subprocess.run, compile_timeout: float = 180.0):
        self.key, self.out = key, Path(out)
        self.runner, self.compile_timeout = runner, compile_timeout
        self.program: str | None = None
        self.versions: list[Version] = []
        self.last: compiler.CompileResult | None = None
        self.model: dict | None = None
        self.data_dir = self.out / f"{key}.compile"

    # ------------------------------------------------------------ program file
    def write(self, program: str, notes: str = "") -> Version:
        self.program = program
        n = len(self.versions) + 1
        vdir = self.out / f"{self.key}.versions" / f"v{n:02d}"
        vdir.mkdir(parents=True, exist_ok=True)
        f = vdir / f"{self.key}.js"
        f.write_text(program)
        v = Version(n, program, notes, str(f))
        self.versions.append(v)
        return v

    def edit(self, old: str, new: str, replace_all: bool = False) -> tuple[bool, str]:
        if self.program is None:
            return False, "there is no program yet: call write_program first"
        k = self.program.count(old)
        if not old:
            return False, "old_string is empty"
        if k == 0:
            return False, "old_string not found in the program (it must match exactly, whitespace included; read_program shows the current text)"
        if k > 1 and not replace_all:
            return False, f"old_string appears {k} times: add surrounding lines to make it unique, or set replace_all"
        return True, self.program.replace(old, new) if replace_all else self.program.replace(old, new, 1)

    def read(self, start: int | None = None, end: int | None = None) -> str:
        if self.program is None:
            return "(no program yet)"
        lines = self.program.splitlines()
        s = max(1, start or 1)
        e = min(len(lines), end or len(lines))
        return "\n".join(f"{i:5d}  {lines[i - 1]}" for i in range(s, e + 1))

    # ------------------------------------------------------------ compile
    def compile(self, v: Version) -> str:
        res = compiler.run("studio", Path(v.path), self.data_dir, f"v{v.n:02d}", 1500, self.compile_timeout, "0", runner=self.runner)
        self.last = res
        v.ok, v.valid, v.score, v.pieces, v.out_dir = res.ok, res.valid, res.score, res.pieces, res.out_dir
        mf = Path(res.out_dir) / "model.json" if res.out_dir else None
        self.model = json.loads(mf.read_text()) if res.ok and mf and mf.exists() else None
        return self.report(res, Path(v.path))

    def report(self, res: compiler.CompileResult, program: Path) -> str:
        if not res.ok:
            return ("COMPILE FAILED. The compiler's output (line numbers refer to your program):\n"
                    + compiler.tail(compiler.clean_log(res.log, program), 30))
        m = self.model or {}
        st = m.get("stats") or {}
        prev = next((v for v in reversed(self.versions[:-1]) if v.ok), None)
        lines = [f"Compiled: valid={res.valid}  score={res.score:.0f}/100  pieces={res.pieces}"
                 + (f" ({res.pieces - prev.pieces:+d} vs v{prev.n})" if prev else "")
                 + f"  steps={st.get('steps')}  sub-builds={st.get('subBuilds')}  colours={st.get('colors')}"]
        size = self.size()
        if size:
            lines.append(f"size: {size['studs_x']} x {size['studs_z']} studs, {size['plates_y']} plates tall "
                         f"({size['cm'][0]} x {size['cm'][1]} x {size['cm'][2]} cm)")
        lines.append("checker: " + ", ".join(f"{k}={v}" for k, v in res.counts.items()))
        if res.errors:
            lines.append("ERRORS (the model is not buildable until these are fixed):\n- " + "\n- ".join(res.errors[:10]))
        for w in self.warning_details(limit_groups=6):
            lines.append(w)
        if res.lively:
            lv = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in res.lively.items() if not isinstance(v, (dict, list))}
            lines.append("liveliness: " + json.dumps(lv))
        notes = (m.get("notes") or [])[:5]
        if notes:
            lines.append("engine notes:\n- " + "\n- ".join(str(n) for n in notes))
        return "\n".join(lines)

    # ------------------------------------------------------------ model facts
    def size(self) -> dict | None:
        parts = (self.model or {}).get("parts") or []
        if not parts:
            return None
        x0 = min(p["x0"] for p in parts); x1 = max(p["x0"] + p["rw"] for p in parts)
        z0 = min(p["z0"] for p in parts); z1 = max(p["z0"] + p["rd"] for p in parts)
        y1 = max(p["y"] for p in parts) + 3
        return {"studs_x": x1 - x0, "studs_z": z1 - z0, "plates_y": y1,
                "cm": [round((x1 - x0) * STUD_MM / 10, 1), round((z1 - z0) * STUD_MM / 10, 1), round(y1 * PLATE_MM / 10, 1)]}

    def groups(self) -> list[dict]:
        return [g for g in (self.model or {}).get("groups") or []]

    def group_index(self, name: str | None) -> int | None:
        if not name:
            return None
        for g in self.groups():
            if g.get("name", "").lower() == name.lower():
                return g["index"]
        for g in self.groups():
            if name.lower() in g.get("name", "").lower():
                return g["index"]
        return None

    def warning_details(self, limit_groups: int = 6) -> list[str]:
        m = self.model or {}
        parts, groups = m.get("parts") or [], {g["index"]: g["name"] for g in self.groups()}
        out = []
        for w in (m.get("stats") or {}).get("warnings") or []:
            ids = [i for i in (w.get("parts") or []) if i < len(parts)]
            if not ids:
                out.append(f"warning: {w.get('msg')}")
                continue
            by = defaultdict(list)
            for i in ids:
                p = parts[i]
                by[groups.get(p.get("g"), "?")].append(f"{p['t']} {p['c']} at x={p['x0']} z={p['z0']} y={p['y']}")
            items = sorted(by.items(), key=lambda kv: -len(kv[1]))
            lines = [f"warning: {w.get('msg')}. By sub-build:"]
            for name, cells in items[:limit_groups]:
                lines.append(f"  - {name}: {len(cells)} (e.g. {'; '.join(cells[:3])})")
            if len(items) > limit_groups:
                lines.append(f"  - ... and {len(items) - limit_groups} more sub-builds")
            out.append("\n".join(lines))
        return out

    def inspect(self, what: str, group: str | None = None) -> str:
        m = self.model
        if m is None:
            return "nothing compiled yet (or the last compile failed): write or fix the program first"
        parts = m.get("parts") or []
        if what == "groups":
            rows = [f"{g['index']:3d}  {g['name']}  ({g.get('size', 0)} parts{', separate' if g.get('separate') else ''})" for g in self.groups()]
            return "sub-builds in build order:\n" + "\n".join(rows)
        if what == "bom":
            c = Counter((p["t"], p["c"]) for p in parts)
            rows = [f"{n:5d}  {t}  {col}" for (t, col), n in c.most_common(60)]
            return f"{len(parts)} parts, {len(c)} lots (top 60 by count):\n" + "\n".join(rows)
        if what == "warnings":
            return "\n".join(self.warning_details(limit_groups=50)) or "no warnings"
        if what == "group":
            gi = self.group_index(group)
            if gi is None:
                return f"no sub-build named {group!r}; inspect what=groups lists them"
            ps = [p for p in parts if p.get("g") == gi]
            if not ps:
                return "that sub-build has no parts"
            x0 = min(p["x0"] for p in ps); x1 = max(p["x0"] + p["rw"] for p in ps)
            z0 = min(p["z0"] for p in ps); z1 = max(p["z0"] + p["rd"] for p in ps)
            y0 = min(p["y"] for p in ps); y1 = max(p["y"] for p in ps)
            c = Counter((p["t"], p["c"]) for p in ps)
            return (f"{group}: {len(ps)} parts, x {x0}..{x1}, z {z0}..{z1}, y {y0}..{y1} plates\n"
                    + "\n".join(f"{n:5d}  {t}  {col}" for (t, col), n in c.most_common(25)))
        return "what must be one of: groups, bom, warnings, group"

    # ------------------------------------------------------------ render
    def render(self, view: str, size: str = "900x640", highlight: str | None = None) -> bytes:
        if not self.last or not self.last.ok:
            raise RuntimeError("nothing to render: the last compile failed or nothing was compiled yet")
        script = render_script()
        if script is None:
            raise RuntimeError("the renderer (compiler js/render_png.js) is not installed in this image")
        model_json = Path(self.last.out_dir) / "model.json"
        png = Path(self.last.out_dir) / f"render-{abs(hash((view, highlight))) % 10**8}.png"
        cmd = ["node", str(script), str(model_json), str(png), "--view", view, "--size", size]
        gi = self.group_index(highlight)
        if gi is not None:
            cmd += ["--highlight-group", str(gi)]
        p = self.runner(cmd, capture_output=True, text=True, timeout=120)
        if p.returncode != 0 or not png.exists():
            raise RuntimeError(f"render failed: {(p.stdout or '') + (p.stderr or '')}".strip()[:500])
        return png.read_bytes()
