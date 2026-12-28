"""The installed package is the one imported, and it does not depend on Colab or a model stack."""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from pathlib import Path

REPOSITORY = Path(__file__).parents[3]
SOURCE = REPOSITORY / "scisum" / "src" / "scisum"

IMPORT_ALL = """
import importlib, json, pkgutil, sys
import scisum
names = [m.name for m in pkgutil.walk_packages(scisum.__path__, "scisum.")]
for name in names:
    importlib.import_module(name)
print(json.dumps({"file": scisum.__file__, "names": names, "loaded": sorted(sys.modules)}))
"""


def import_all(cwd: Path) -> dict:
    """Import every module in a fresh process, without tokens or path overrides."""
    removed = {"PYTHONPATH", "PYTHONSTARTUP", "HUGGINGFACE_ACCESS_TOKEN", "OPENAI_KEY", "HF_TOKEN"}
    env = {key: value for key, value in os.environ.items() if key.upper() not in removed}
    done = subprocess.run(
        [sys.executable, "-B", "-c", IMPORT_ALL],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_import_from_the_repository_root_finds_the_installed_package() -> None:
    # The outer scisum/ directory looks like an empty namespace package from here.
    # A namespace package has no __file__, and none of the modules below.
    result = import_all(REPOSITORY)
    assert result["file"] is not None
    assert Path(result["file"]).name == "__init__.py"
    expected = {
        ".".join(["scisum", *path.relative_to(SOURCE).with_suffix("").parts])
        for path in SOURCE.rglob("*.py")
        if path.name != "__init__.py"
    }
    assert expected
    assert expected <= set(result["names"])


def test_import_needs_no_model_stack_or_env_file(tmp_path: Path) -> None:
    loaded = set(import_all(tmp_path)["loaded"])
    assert not loaded & {"torch", "transformers", "dotenv", "pandas", "google.colab"}


def test_source_does_not_mention_colab() -> None:
    files = list(SOURCE.rglob("*.py"))
    assert files
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert "/content" not in text, path
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [f"{node.module}.{alias.name}" for alias in node.names]
            else:
                continue
            assert not any(name.startswith("google.colab") for name in names), path
