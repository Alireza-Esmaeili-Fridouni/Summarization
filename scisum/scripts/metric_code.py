"""Fetch, verify and import the pinned BLEU and ROUGE metric code.

The code is downloaded anonymously and every file is checked against its pinned
hash before anything is imported. ``evaluate.load`` is not used: it imports the
code before the caller can inspect it, and may pick another cached copy.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import os
import re
import sys
import tempfile
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from http.client import HTTPException
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

CACHE_DIR = Path(__file__).resolve().parents[1] / ".cache" / "metrics"
HUB_URL = "https://huggingface.co/spaces/evaluate-metric/{name}/resolve/{revision}/{file}"
# bleu.py imports this file "From:" tensorflow/nmt, so it is not in the Hub space.
# evaluate took it from the master branch; here the commit is fixed.
EXTERNAL_URLS = {
    ("bleu", "nmt_bleu.py"): (
        "https://raw.githubusercontent.com/tensorflow/nmt/"
        "afd0dfcaa8d57a6a3a4ab84959cfe1721a56b1fd/nmt/scripts/bleu.py"
    ),
}
# Every file that is imported. A pin must list exactly these.
REQUIRED_FILES = {
    "bleu": frozenset({"bleu.py", "nmt_bleu.py", "tokenizer_13a.py"}),
    "rouge": frozenset({"rouge.py"}),
}


class RescoreError(Exception):
    """The inputs, settings or metric code do not allow a trustworthy run."""


@dataclass(frozen=True)
class MetricPin:
    revision: str
    sha256: Mapping[str, str]


def check_pin(name: str, pin: MetricPin) -> None:
    required = REQUIRED_FILES.get(name)
    if required is None:
        raise RescoreError(f"Unknown metric '{name}'")
    if not isinstance(pin.sha256, Mapping) or set(pin.sha256) != required:
        raise RescoreError(f"Metric {name}: the pinned file list must be {sorted(required)}")
    if not re.fullmatch(r"[0-9a-f]{40}", str(pin.revision)):
        raise RescoreError(f"Metric {name}: revision must be a full commit id")


def _download(url: str) -> bytes:
    """Anonymous GET. No token, cookie or Hugging Face client is involved."""
    request = Request(url, headers={"User-Agent": "scisum-rescore"})
    try:
        with urlopen(request, timeout=60) as response:
            return response.read()
    except (OSError, HTTPException) as error:
        raise RescoreError(f"Metric download failed for {url}: {error}") from error


def verified_sources(
    name: str, pin: MetricPin, cache_dir: Path, *, download: bool
) -> dict[str, bytes]:
    """The LF-normalized bytes of every pinned file, all of them hash-checked."""
    check_pin(name, pin)
    folder = cache_dir / name / pin.revision
    sources: dict[str, bytes] = {}
    fetched: list[str] = []
    for file_name in sorted(pin.sha256):
        path = folder / file_name
        try:
            if path.is_file():
                content = path.read_bytes()
            elif download:
                url = EXTERNAL_URLS.get((name, file_name)) or HUB_URL.format(
                    name=name, revision=pin.revision, file=file_name
                )
                content = _download(url)
                fetched.append(file_name)
            else:
                raise RescoreError(
                    f"Metric file {name}/{file_name} is not cached. "
                    "Run: python scripts/rescore_predictions.py --fetch-metrics"
                )
        except OSError as error:
            raise RescoreError(f"Cannot read metric file {path}: {error}") from error
        content = content.replace(b"\r\n", b"\n")
        if hashlib.sha256(content).hexdigest() != pin.sha256[file_name]:
            raise RescoreError(f"Metric code {name}/{file_name} does not match the pinned hash")
        sources[file_name] = content

    # Cache only after the whole set verified.
    try:
        for file_name in fetched:
            folder.mkdir(parents=True, exist_ok=True)
            partial = folder / f"{file_name}.{uuid.uuid4().hex}.tmp"
            partial.write_bytes(sources[file_name])
            os.replace(partial, folder / file_name)
    except OSError as error:
        raise RescoreError(f"Cannot write the metric cache {folder}: {error}") from error
    return sources


def _import_verified(name: str, sources: Mapping[str, bytes]) -> Any:
    """Import the verified bytes from a new private directory, never from the cache."""
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    package = f"scisum_metric_{name}_{uuid.uuid4().hex}"
    write_bytecode = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        import evaluate

        with tempfile.TemporaryDirectory() as directory:
            for file_name, content in {"__init__.py": b"", **sources}.items():
                (Path(directory) / file_name).write_bytes(content)
            spec = importlib.util.spec_from_file_location(
                package,
                Path(directory) / "__init__.py",
                submodule_search_locations=[directory],
            )
            assert spec is not None and spec.loader is not None
            parent = importlib.util.module_from_spec(spec)
            sys.modules[package] = parent
            spec.loader.exec_module(parent)
            module = importlib.import_module(f"{package}.{name}")
            (metric_class,) = [
                value
                for value in vars(module).values()
                if isinstance(value, type)
                and issubclass(value, evaluate.EvaluationModule)
                and value.__module__ == module.__name__
            ]
            return metric_class()
    except Exception as error:
        raise RescoreError(
            f"Metric {name} could not be loaded: {type(error).__name__}: {error}"
        ) from error
    finally:
        sys.dont_write_bytecode = write_bytecode


def load_metric(
    name: str, pin: MetricPin, *, cache_dir: Path = CACHE_DIR, download: bool = True
) -> Any:
    return _import_verified(name, verified_sources(name, pin, cache_dir, download=download))
