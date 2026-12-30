"""The Colab notebook, executed cell by cell with scripted commands. Nothing real is started."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

NOTEBOOK = Path(__file__).parents[2] / "notebooks" / "phase2_bertscore.ipynb"
COMMIT = "0123456789abcdef0123456789abcdef01234567"
TORCH = "2.14.1+cu130 CUDA 13.0 Tesla T4"
ALL = ["gpu", "clone", "checkout", "commit", "install", "packages", "gpu", "smoke", "comparison"]


def code_cells() -> list[str]:
    cells = json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]
    return ["".join(cell["source"]) for cell in cells if cell["cell_type"] == "code"]


class Colab:
    """``fail`` maps a step to its exit status, ``output`` a step to its successive outputs."""

    def __init__(self, work: Path, monkeypatch, commit=COMMIT, fail=None, output=None) -> None:
        self.work, self.fail = work, fail or {}
        self.output = {"gpu": [TORCH, TORCH], "commit": [COMMIT], **(output or {})}
        self.steps: list[str] = []
        self.commands: dict[str, list[str]] = {}
        self.downloads: list[str] = []
        self.names: dict = {}
        self.cells = [
            cell.replace("SET-ME", commit).replace('"/content"', repr(str(work)))
            for cell in code_cells()
        ]
        monkeypatch.setattr(subprocess, "Popen", self.popen)
        files = SimpleNamespace(download=self.downloads.append)
        monkeypatch.setitem(sys.modules, "google", SimpleNamespace())
        monkeypatch.setitem(sys.modules, "google.colab", SimpleNamespace(files=files))

    def step(self, command: list[str]) -> str:
        if command[0] == "git":
            return "commit" if command[1] == "rev-parse" else command[1]
        if command[1] == "-c":
            return "gpu"
        if command[1:3] == ["-m", "pip"]:
            return "packages" if command[3] == "freeze" else command[3]
        return "smoke" if "--smoke-only" in command else "comparison"

    def popen(self, command: list[str], **options):
        step = self.step(command)
        self.steps.append(step)
        self.commands[step] = command
        assert options["stderr"] == subprocess.STDOUT
        status = self.fail.get(step, 0)
        if "--output-dir" in command and status != 2:
            target = Path(command[command.index("--output-dir") + 1])
            target.mkdir()
            (target / "report.json").write_text("{}")
        text = self.output[step].pop(0) if step in self.output else f"output of {step}"

        class Process:
            stdout = [text + "\n"]
            returncode = status

            def __enter__(self):
                return self

            def __exit__(self, *_: object) -> None:
                pass

        return Process()

    def cell(self, number: int) -> None:
        exec(self.cells[number], self.names)

    def run_all(self) -> int:
        """Like *Run all*: the number of cells that finished before the first error."""
        for number in range(len(self.cells)):
            try:
                self.cell(number)
            except Exception as error:
                self.error = str(error)
                return number
        return len(self.cells)


# Cells: 0 COMMIT, 1 setup, 2 preflight, 3 smoke, 4 comparison, 5 download, 6 verdict.


def test_the_approved_path(tmp_path: Path, monkeypatch) -> None:
    colab = Colab(tmp_path, monkeypatch)
    assert colab.run_all() == 7
    assert colab.steps == ALL
    assert colab.commands["checkout"][-1] == COMMIT
    for step in ("smoke", "comparison"):
        command = colab.commands[step]
        assert command[1] == "scripts/verify_bertscore.py"
        assert command[command.index("--device") + 1] == "cuda"
        assert command[command.index("--expected-commit") + 1] == COMMIT
    assert colab.commands["install"][3:] == ["install", "--quiet", ".[metrics,bertscore]"]
    assert len(colab.downloads) == 1


@pytest.mark.parametrize("commit", ["SET-ME", COMMIT[:12], COMMIT.upper(), "main"])
def test_only_a_full_commit_id_is_accepted(tmp_path: Path, monkeypatch, commit: str) -> None:
    colab = Colab(tmp_path, monkeypatch, commit=commit)
    assert colab.run_all() == 1
    assert colab.steps == []


@pytest.mark.parametrize("step", ["gpu", "clone", "checkout", "commit", "install", "smoke"])
def test_a_failed_step_stops_everything_after_it(tmp_path: Path, monkeypatch, step: str) -> None:
    colab = Colab(tmp_path, monkeypatch, fail={step: 1})
    assert colab.run_all() == (3 if step == "smoke" else 2)
    assert colab.steps == ALL[: ALL.index(step) + 1]
    assert f"{step} failed with exit status 1" in colab.error
    # Going on by hand does not get past it either.
    for number in (3, 4) if step != "smoke" else (4,):
        with pytest.raises(RuntimeError):
            colab.cell(number)
    assert "comparison" not in colab.steps
    colab.cell(5)  # the logs can still be downloaded
    assert f"{step}.log" in zipfile.ZipFile(colab.downloads[0]).namelist()


@pytest.mark.parametrize(
    ("output", "message"),
    [
        ({"commit": ["f" * 40]}, "The checkout is at ffff"),
        ({"gpu": [TORCH, "2.15.0+cpu CUDA None"]}, "The installation changed torch"),
    ],
)
def test_wrong_commit_or_torch_stops(tmp_path: Path, monkeypatch, output, message: str) -> None:
    colab = Colab(tmp_path, monkeypatch, output=output)
    assert colab.run_all() == 2
    assert message in colab.error
    assert "smoke" not in colab.steps


def test_a_new_commit_needs_a_new_preflight(tmp_path: Path, monkeypatch) -> None:
    colab = Colab(tmp_path, monkeypatch)
    assert colab.run_all() == 7
    colab.names["COMMIT"] = "f" * 40
    for number in (3, 4):
        with pytest.raises(RuntimeError):
            colab.cell(number)
    assert colab.steps == ALL


@pytest.mark.parametrize("status", [1, 2])
def test_a_failed_comparison_is_downloaded_and_then_reported(
    tmp_path: Path, monkeypatch, status: int
) -> None:
    colab = Colab(tmp_path, monkeypatch, fail={"comparison": status})
    assert colab.run_all() == 6  # only the verdict cell fails
    assert colab.error == f"Not accepted: the comparison ended with status {status}"
    names = zipfile.ZipFile(colab.downloads[0]).namelist()
    assert {"comparison.log", "smoke.log", "packages.log"} <= set(names)
    reports = [name for name in names if re.fullmatch(r"comparison-.*/report\.json", name)]
    assert len(reports) == (1 if status == 1 else 0)


def test_the_notebook_stays_thin() -> None:
    cells = json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]
    assert all(not cell.get("outputs") for cell in cells)
    text = "\n".join(code_cells())
    assert text.count("def ") == 1  # only the helper that logs and checks a command
    assert not re.search(r"\b[0-9a-f]{40}\b", text)  # no commit is built in
    assert not re.search(r"^\s*[!%]", text, re.MULTILINE)  # shell lines would hide failures
    assert not any(word in text for word in ("import scisum", "from scisum", "HF_TOKEN", "mount"))
