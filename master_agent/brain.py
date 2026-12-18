"""The company brain: plain files the business owns.

The master agent reads these before every run. Nothing here belongs to a model,
so the model underneath can be replaced and nothing the business has learned is lost.
"""
from __future__ import annotations

import shutil
from pathlib import Path

SEED = Path(__file__).resolve().parent.parent / "brain"
FILES = [("business.md", "How the business works"), ("rules.md", "The rules"),
         ("decisions.md", "The history"), ("examples", "What good looks like")]


class Brain:
    def __init__(self, data_dir: str | Path):
        self.dir = Path(data_dir) / "brain"
        if not self.dir.exists():
            shutil.copytree(SEED, self.dir)

    def read(self, name: str) -> str:
        return (self.dir / name).read_text()

    # -- the history -----------------------------------------------------------
    def decisions(self) -> list[str]:
        return [line[2:].strip() for line in self.read("decisions.md").splitlines() if line.startswith("- ")]

    def find_decision(self, starts_with: str) -> str | None:
        return next((d for d in self.decisions() if d.startswith(starts_with)), None)

    def record(self, decision: str) -> None:
        with open(self.dir / "decisions.md", "a") as f:
            f.write(f"- {decision}\n")

    # -- what good looks like ----------------------------------------------------
    def example(self, name: str) -> str | None:
        path = self.dir / "examples" / name
        return path.read_text() if path.exists() else None

    def add_example(self, name: str, text: str) -> None:
        (self.dir / "examples" / name).write_text(text)

    # -- for the UI: each file, and what has been added since the start ----------
    def view(self) -> list[dict]:
        out = []
        for name, title in FILES:
            if name == "examples":
                seed = {p.name for p in (SEED / "examples").iterdir()}
                files = sorted(p.name for p in (self.dir / "examples").iterdir())
                text = "Approved work the master agent compares results with: " + ", ".join(f for f in files if f in seed) + "."
                new = [f for f in files if f not in seed]
                out.append({"file": "examples/", "title": title, "text": text, "new": new})
            else:
                body = [l for l in self.read(name).splitlines() if l and not l.startswith("#")]
                seed_lines = set((SEED / name).read_text().splitlines())
                new = [l[2:] for l in body if l not in seed_lines and l.startswith("- ")]
                text = " ".join(l[2:] if l.startswith("- ") else l for l in body if l in seed_lines)
                out.append({"file": name, "title": title, "text": text, "new": new})
        return out

    def fingerprint(self) -> dict:
        """Every brain file and its content, to show a model swap changes none of it."""
        return {str(p.relative_to(self.dir)): p.read_text() for p in sorted(self.dir.rglob("*")) if p.is_file()}
