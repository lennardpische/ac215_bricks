"""The fine-tuned student behind one call: `sample(prompt, n) -> n completions`.

    student = HFStudent(base="Qwen/Qwen2.5-Coder-0.5B-Instruct", adapter="$DATA_DIR/models/<run>/adapter")
    texts = student.sample(prompt, n=8)          # N sampled BrickSpec JSON completions
    student = RemoteStudent("http://qwen.brickedup.svc.cluster.local")   # the same, from src/model-deploy over HTTP
    student = FakeStudent([[bad, good], [fixed]])   # scripted rounds, for tests and offline runs

The student is a plain completion model (no tools, no conversation): every call is one prompt in the exact
training format, so a repair round is a new prompt that carries the previous best and its defects.

HFStudent reuses the training code instead of copying it: `trainer.infer.load_model` (base + LoRA adapter, device
pick) and `trainer.best_of_n.sample_completions` (batched sampling, the trainer's chat template), imported from an
installed `brickedup-model-training` or, failing that, from the sibling `src/model-training` folder
(`$BRICKEDUP_MODEL_TRAINING` overrides the path). Sampling needs torch / transformers / peft, which are NOT
dependencies of the generator: install them with `uv pip install -e ../model-training` (see README).

RemoteStudent is the same call against the Qwen server (src/model-deploy, `POST /v1/spec`), for images without torch
(the API on GKE): the CLI picks it when `--student-url` / `$QWEN_URL` is set.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Iterable, Protocol


def import_trainer():
    """(trainer.best_of_n, trainer.infer). Installed package first, then the sibling source folder."""
    try:
        from trainer import best_of_n, infer  # type: ignore
    except ImportError:
        root = Path(os.environ.get("BRICKEDUP_MODEL_TRAINING") or Path(__file__).resolve().parents[2] / "model-training")
        if not (root / "trainer" / "best_of_n.py").exists():
            raise ImportError(f"trainer (src/model-training) not found: install brickedup-model-training or set "
                              f"BRICKEDUP_MODEL_TRAINING (looked in {root})") from None
        sys.path.insert(0, str(root))
        from trainer import best_of_n, infer  # type: ignore
    return best_of_n, infer


class StudentClient(Protocol):
    name: str
    model: str
    def sample(self, prompt: str, n: int) -> list[str]: ...


class HFStudent:
    """Local Hugging Face model + LoRA adapter. The model loads on the first sample() and stays loaded across
    repair rounds (that is why this is in-process and not a `brickedup-best-of-n` subprocess per round)."""

    name = "student"

    def __init__(self, base: str | None = None, adapter: str | None = None, device: str = "auto", dtype: str = "auto",
                 temperature: float = 0.8, top_p: float = 0.95, max_new_tokens: int = 512):
        self.base = base or os.environ.get("STUDENT_BASE") or None
        self.adapter = adapter or os.environ.get("STUDENT_ADAPTER") or None
        if not self.base and not self.adapter:
            raise ValueError("student: give --student-adapter / $STUDENT_ADAPTER (and/or --student-base / $STUDENT_BASE)")
        self.model = f"{self.base or '(from run card)'}+{Path(self.adapter).parent.name if self.adapter else 'no-adapter'}"
        self.device, self.dtype = device, dtype
        self.temperature, self.top_p, self.max_new_tokens = temperature, top_p, max_new_tokens
        self._m = self._tok = None
        self.calls = 0

    def _load(self):
        if self._m is None:
            _, infer = import_trainer()
            self._m, self._tok = infer.load_model(self.adapter, self.base, self.device, self.dtype)
        return self._m, self._tok

    def sample(self, prompt: str, n: int) -> list[str]:
        bon, _ = import_trainer()
        model, tok = self._load()
        self.calls += 1
        return bon.sample_completions(model, tok, [prompt], n=n, temperature=self.temperature, top_p=self.top_p,
                                      max_new_tokens=self.max_new_tokens, batch_size=1)[0]


class RemoteStudent:
    """The Qwen server (src/model-deploy): POST {prompt, n, max_new_tokens, temperature, top_p} to URL/v1/spec,
    get {"samples": [...]}. max_new_tokens None = the server's default. The timeout is per call and generous: the
    server samples one request at a time, so a call may wait behind other users' generations."""

    name = "student"

    def __init__(self, url: str, temperature: float = 0.8, top_p: float = 0.95, max_new_tokens: int | None = None,
                 timeout: float = 600, http=None):
        import httpx

        self.url = url.rstrip("/")
        self.temperature, self.top_p, self.max_new_tokens = temperature, top_p, max_new_tokens
        self.http = http or httpx.Client(timeout=timeout)
        self.model = f"remote:{self.url}"
        self.calls = 0

    def sample(self, prompt: str, n: int) -> list[str]:
        self.calls += 1
        body = {"prompt": prompt, "n": n, "temperature": self.temperature, "top_p": self.top_p}
        if self.max_new_tokens:
            body["max_new_tokens"] = self.max_new_tokens
        r = self.http.post(f"{self.url}/v1/spec", json=body)
        if r.status_code != 200:
            raise RuntimeError(f"student server {self.url} answered {r.status_code}: {r.text[:300]}")
        return list(r.json()["samples"])


class FakeStudent:
    """Scripted rounds: `rounds[k]` is the list of completions returned by the k-th sample() call (truncated to n).
    Items are strings (returned as is, so broken JSON can be scripted) or objects (json.dumps'd). An exhausted
    script returns []. `prompts` records every prompt the student was sent."""

    name = "fake-student"

    def __init__(self, rounds: Iterable[Iterable[Any]], model: str = "fake-student"):
        self.rounds = [list(r) for r in rounds]
        self.model = model
        self.prompts: list[str] = []
        self.calls = 0

    def sample(self, prompt: str, n: int) -> list[str]:
        self.prompts.append(prompt)
        k = self.calls
        self.calls += 1
        if k >= len(self.rounds):
            return []
        return [x if isinstance(x, str) else json.dumps(x) for x in self.rounds[k][:n]]

    @staticmethod
    def from_file(path: Path) -> "FakeStudent":
        """A JSON file: a list of rounds (each a list of completions), or {"rounds": [...]}."""
        data = json.loads(Path(path).read_text())
        return FakeStudent(data["rounds"] if isinstance(data, dict) else data)
