"""A prediction store that survives an interrupted run.

A run is a directory with ``run.json`` (settings and data hashes, published atomically before any
prediction) and ``predictions.jsonl``. **A prediction is committed once its complete JSON line,
including the newline, is in the file.** On resume:

- an unterminated last line is an interrupted write: it is removed and that prediction is redone;
- anything else that is wrong (a malformed complete line, an unknown or repeated ID, different
  settings) is an error, and nothing is changed.

One writer per run: the operating system locks ``writer.lock`` and releases it when the process
ends, even after a crash. This holds between processes on one machine; it is not verified on
network or Google Drive mounts. Each batch is flushed to the operating system but not forced to
disk, so it survives a killed process, not necessarily a power loss.
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import IO, Any, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError

from scisum.data.records import require_unique, sha256_hex
from scisum.evaluation.metrics import require_batch_size

SCHEMA_VERSION = 1
MANIFEST, PREDICTIONS, LOCK = "run.json", "predictions.jsonl", "writer.lock"


class StoreError(RuntimeError):
    """The run directory cannot be used as it is."""


class Prediction(BaseModel):
    """One line of ``predictions.jsonl``. An empty prediction is valid; a missing one is not."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True, allow_inf_nan=False)

    id: str = Field(min_length=1)
    prediction: str
    metadata: dict[str, JsonValue] = {}  # for example latency or attempts


def _manifest(settings: Mapping[str, Any], data: Mapping[str, str], ids: Sequence[str]) -> dict:
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "settings": dict(settings),
        "data_sha256": dict(data),
        "expected_ids": {"count": len(ids), "sha256": sha256_hex("\n".join(sorted(ids)).encode())},
    }
    # As it will read back, so that tuples and lists compare equal.
    return json.loads(json.dumps(manifest, allow_nan=False))


def _check_manifest(directory: Path, expected: dict) -> None:
    path = directory / MANIFEST
    try:
        found = json.loads(path.read_bytes())
    except (OSError, ValueError) as error:
        raise StoreError(f"Cannot read {path}: {error}") from error
    if found != expected:
        found = found if isinstance(found, dict) else {}
        keys = [key for key in expected if found.get(key) != expected[key]]
        raise StoreError(f"{path} belongs to a different run: {', '.join(keys) or 'extra'} differ")


def _parse(data: bytes, path: Path, expected: set[str]) -> tuple[dict[str, Prediction], int]:
    """The committed records, and the length in bytes of the committed part."""
    committed = data.rfind(b"\n") + 1
    records: dict[str, Prediction] = {}
    for number, line in enumerate(data[:committed].split(b"\n")[:-1], start=1):
        try:
            record = Prediction.model_validate_json(line)
        except ValidationError as error:
            raise StoreError(f"{path}: line {number} is damaged: {error}") from error
        if record.id not in expected:
            raise StoreError(f"{path}: line {number} has an unknown ID {record.id}")
        if record.id in records:
            raise StoreError(f"{path}: line {number} repeats ID {record.id}")
        records[record.id] = record
    return records, committed


def _lock(handle: IO[bytes]) -> None:
    if sys.platform == "win32":
        import msvcrt

        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)


class PredictionStore:
    """The single writer of one run directory. Use it as a context manager."""

    def __init__(
        self,
        directory: Path,
        settings: Mapping[str, Any],
        data_sha256: Mapping[str, str],
        expected_ids: Sequence[str],
    ) -> None:
        """Start the run, or resume it if the settings, data and expected IDs are the same."""
        require_unique(expected_ids, "expected IDs")
        self.directory = directory
        self._expected = tuple(expected_ids)
        self._known = set(expected_ids)
        manifest = _manifest(settings, data_sha256, expected_ids)
        directory.mkdir(parents=True, exist_ok=True)
        self._file: IO[bytes] | None = None
        self._lock_file = (directory / LOCK).open("ab")
        try:
            try:
                _lock(self._lock_file)
            except OSError as error:
                raise StoreError(f"{directory} is in use by another writer: {error}") from error
            self._records = self._open(manifest)
        except BaseException:
            self.close()
            raise

    def _open(self, manifest: dict) -> dict[str, Prediction]:
        path = self.directory / PREDICTIONS
        if not (self.directory / MANIFEST).exists():
            if path.exists():
                raise StoreError(f"{path} exists without {MANIFEST}")
            temporary = self.directory / f"{MANIFEST}.tmp"
            temporary.write_bytes((json.dumps(manifest, indent=2) + "\n").encode())
            os.replace(temporary, self.directory / MANIFEST)
        _check_manifest(self.directory, manifest)
        data = path.read_bytes() if path.exists() else b""
        records, committed = _parse(data, path, self._known)
        self._file = path.open("ab")
        if committed < len(data):
            self._file.truncate(committed)
        return records

    @property
    def records(self) -> dict[str, Prediction]:
        return dict(self._records)

    @property
    def pending(self) -> tuple[str, ...]:
        """Expected IDs without a committed prediction, in the expected order."""
        return tuple(value for value in self._expected if value not in self._records)

    def append(self, batch: Iterable[Prediction]) -> None:
        """Commit a batch. Everything is validated before the first byte is written."""
        if self._file is None:
            raise StoreError("The store is closed")
        batch = list(batch)
        require_unique([record.id for record in batch], "batch")
        for record in batch:
            if record.id not in self._known or record.id in self._records:
                raise StoreError(f"{record.id} is not a pending prediction")
        data = b"".join(record.model_dump_json().encode() + b"\n" for record in batch)
        try:
            self._file.write(data)
            self._file.flush()
        except BaseException:
            # Part of the batch may be on disk. Only reopening can tell which part.
            self.close()
            raise
        self._records.update((record.id, record) for record in batch)

    def close(self) -> None:
        handles, self._file = (self._file, self._lock_file), None
        for handle in handles:
            if handle is not None:
                handle.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def _checked_batch(texts: Any, ids: Sequence[str]) -> list[Prediction]:
    """The whole generated batch as records, or an error before any of it is written."""
    # A single string is a sequence too: "xy" would pass as two predictions.
    if isinstance(texts, str | bytes | bytearray) or not isinstance(texts, Sequence):
        raise StoreError(
            f"generate() must return a list of strings, not {type(texts).__name__}, from {ids[0]}"
        )
    if len(texts) != len(ids):
        raise StoreError(f"{len(texts)} predictions for {len(ids)} inputs, from {ids[0]}")
    for value, text in zip(ids, texts, strict=True):
        if not isinstance(text, str):
            raise StoreError(f"The prediction for {value} is {type(text).__name__}, not a string")
    return [Prediction(id=i, prediction=t) for i, t in zip(ids, texts, strict=True)]


def run_predictions(
    store: PredictionStore,
    inputs: Mapping[str, Any],
    generate: Callable[[list[Any]], Sequence[str]],
    batch_size: int,
) -> None:
    """Generate every pending prediction, committing after each batch.

    A batch that is not one string per input raises ``StoreError`` and commits nothing.
    """
    require_batch_size(batch_size)
    pending = store.pending
    if missing := [value for value in pending if value not in inputs]:
        raise StoreError(f"No input for {len(missing)} expected IDs, first {missing[0]}")
    for start in range(0, len(pending), batch_size):
        ids = pending[start : start + batch_size]
        store.append(_checked_batch(generate([inputs[value] for value in ids]), ids))


def read_predictions(directory: Path, expected_ids: Sequence[str]) -> dict[str, str]:
    """The predictions of a finished run, for scoring. Changes nothing; gaps are an error."""
    path = directory / PREDICTIONS
    try:
        data = path.read_bytes()
    except OSError as error:
        raise StoreError(f"Cannot read {path}: {error}") from error
    records, committed = _parse(data, path, set(expected_ids))
    missing = [value for value in expected_ids if value not in records]
    if missing or committed < len(data):
        raise StoreError(f"{path}: the run is not finished, {len(missing)} predictions are missing")
    return {value: records[value].prediction for value in expected_ids}
