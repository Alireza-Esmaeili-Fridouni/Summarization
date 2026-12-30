from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scisum.data.records import DataError
from scisum.evaluation.predictions import (
    Prediction,
    PredictionStore,
    StoreError,
    read_predictions,
    run_predictions,
)

IDS = ("a", "b", "c", "d", "e")
INPUTS = {key: f"text {key}" for key in IDS}
SETTINGS = {"model": "m", "max_new_tokens": 60, "stop": ["\n"]}
DATA = {"train_data.csv": "0" * 64}


def open_store(path: Path, **changes) -> PredictionStore:
    options = {"settings": SETTINGS, "data_sha256": DATA, "expected_ids": IDS, **changes}
    return PredictionStore(path, **options)


def lines(path: Path) -> list[bytes]:
    return (path / "predictions.jsonl").read_bytes().splitlines(keepends=True)


class Model:
    def __init__(self, fail_at: int | None = None) -> None:
        self.seen: list[str] = []
        self.fail_at = fail_at

    def __call__(self, batch: list[str]) -> list[str]:
        if self.fail_at is not None and len(self.seen) >= self.fail_at:
            raise KeyboardInterrupt
        self.seen += batch
        return [f"r\u00e9sum\u00e9 \u2014 {text}\nline two" for text in batch]


def test_a_stopped_run_resumes_after_the_last_batch(tmp_path: Path) -> None:
    with pytest.raises(KeyboardInterrupt), open_store(tmp_path) as store:
        run_predictions(store, INPUTS, Model(fail_at=4), batch_size=2)
    before = lines(tmp_path)
    assert len(before) == 4
    model = Model()
    with open_store(tmp_path) as store:
        assert store.pending == ("e",)
        run_predictions(store, INPUTS, model, batch_size=2)
        assert store.pending == ()
    assert model.seen == ["text e"]
    assert lines(tmp_path)[:4] == before
    assert list(read_predictions(tmp_path, IDS)) == list(IDS)


def test_a_cut_at_any_byte_of_the_last_record_is_repaired(tmp_path: Path) -> None:
    with open_store(tmp_path) as store:
        run_predictions(store, INPUTS, Model(), batch_size=5)
    complete = (tmp_path / "predictions.jsonl").read_bytes()
    last = lines(tmp_path)[-1]
    assert "\u00e9".encode() in last  # so some cuts fall inside a character
    start = len(complete) - len(last)
    for cut in range(start, len(complete)):
        (tmp_path / "predictions.jsonl").write_bytes(complete[:cut])
        with open_store(tmp_path) as store:
            assert store.pending == ("e",)
            assert (tmp_path / "predictions.jsonl").stat().st_size == start
            run_predictions(store, INPUTS, Model(), batch_size=1)
        assert (tmp_path / "predictions.jsonl").read_bytes() == complete


def test_reading_an_unfinished_run_fails_and_changes_nothing(tmp_path: Path) -> None:
    with open_store(tmp_path) as store:
        run_predictions(store, INPUTS, Model(), batch_size=5)
    path = tmp_path / "predictions.jsonl"
    path.write_bytes(path.read_bytes()[:-3])
    before = path.read_bytes()
    with pytest.raises(StoreError, match="not finished, 1"):
        read_predictions(tmp_path, IDS)
    assert path.read_bytes() == before


@pytest.mark.parametrize(
    ("line", "message"),
    [
        (b'{"id": "b", "pred\n', "line 2 is damaged"),
        (b"\n", "line 2 is damaged"),
        (b'{"id": "b", "prediction": "\xc3"}\n', "line 2 is damaged"),
        (b'{"id": "b"}\n', "line 2 is damaged"),
        (b'{"id": "b", "prediction": null}\n', "line 2 is damaged"),
        (b'{"id": "b", "prediction": "x", "extra": 1}\n', "line 2 is damaged"),
        (b'{"id": "zzz", "prediction": "x"}\n', "unknown ID zzz"),
        (b'{"id": "a", "prediction": "x"}\n', "repeats ID a"),
    ],
)
def test_other_damage_is_an_error_and_is_left_alone(
    tmp_path: Path, line: bytes, message: str
) -> None:
    with open_store(tmp_path) as store:
        store.append([Prediction(id="a", prediction="x")])
    path = tmp_path / "predictions.jsonl"
    data = path.read_bytes() + line + b'{"id": "c", "unfinished'
    path.write_bytes(data)
    with pytest.raises(StoreError, match=message):
        open_store(tmp_path)
    assert path.read_bytes() == data


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"settings": {**SETTINGS, "max_new_tokens": 61}}, "settings"),
        ({"data_sha256": {"train_data.csv": "1" * 64}}, "data_sha256"),
        ({"expected_ids": IDS[:-1]}, "expected_ids"),
    ],
)
def test_a_different_run_cannot_resume(tmp_path: Path, change: dict, message: str) -> None:
    open_store(tmp_path).close()
    with pytest.raises(StoreError, match=f"different run: {message} differ"):
        open_store(tmp_path, **change)
    open_store(tmp_path).close()


def test_predictions_without_a_manifest_are_not_adopted(tmp_path: Path) -> None:
    (tmp_path / "predictions.jsonl").write_bytes(b"")
    with pytest.raises(StoreError, match=r"without run\.json"):
        open_store(tmp_path)


def test_a_crash_before_the_manifest_is_published_starts_fresh(tmp_path: Path) -> None:
    (tmp_path / "run.json.tmp").write_bytes(b'{"half')
    open_store(tmp_path).close()
    assert json.loads((tmp_path / "run.json").read_bytes())["settings"] == SETTINGS
    assert not (tmp_path / "run.json.tmp").exists()


def test_a_damaged_manifest_is_an_error(tmp_path: Path) -> None:
    open_store(tmp_path).close()
    (tmp_path / "run.json").write_bytes(b"{")
    with pytest.raises(StoreError, match="Cannot read"):
        open_store(tmp_path)


def test_invalid_batches_write_nothing(tmp_path: Path) -> None:
    with open_store(tmp_path) as store:
        good = Prediction(id="a", prediction="")
        with pytest.raises(StoreError, match="zzz is not a pending"):
            store.append([good, Prediction(id="zzz", prediction="x")])
        with pytest.raises(DataError, match="duplicate ID a"):
            store.append([good, good])
        assert lines(tmp_path) == []
        store.append([good])
        with pytest.raises(StoreError, match="a is not a pending"):
            store.append([good])
        assert len(lines(tmp_path)) == 1


def test_a_missing_prediction_is_not_an_empty_one() -> None:
    assert Prediction(id="a", prediction="").prediction == ""
    with pytest.raises(ValueError):
        Prediction(id="a", prediction=None)


def test_wrong_output_count_stops_the_run(tmp_path: Path) -> None:
    with open_store(tmp_path) as store:
        with pytest.raises(StoreError, match="1 predictions for 2 inputs"):
            run_predictions(store, INPUTS, lambda batch: ["x"], batch_size=2)
        with pytest.raises(StoreError, match="No input for 1 expected"):
            run_predictions(store, {k: v for k, v in INPUTS.items() if k != "c"}, Model(), 2)


@pytest.mark.parametrize(
    ("output", "message"),
    [
        ("xy", "must return a list of strings, not str, from c"),
        (b"xy", "not bytes"),
        (bytearray(b"xy"), "not bytearray"),
        ({"x": 1, "y": 2}, "not dict"),
        (iter(["x", "y"]), "must return a list of strings"),
        (None, "not NoneType"),
        ([], "0 predictions for 2 inputs"),
        (["x"], "1 predictions for 2 inputs"),
        (["x", "y", "z"], "3 predictions for 2 inputs"),
        (["x", None], "prediction for d is NoneType, not a string"),
        (["x", 7], "prediction for d is int"),
        ([b"x", "y"], "prediction for c is bytes"),
        (["x", ["y"]], "prediction for d is list"),
    ],
)
def test_an_invalid_batch_leaves_the_file_unchanged(
    tmp_path: Path, output: object, message: str
) -> None:
    with open_store(tmp_path) as store:
        store.append([Prediction(id="a", prediction="x"), Prediction(id="b", prediction="")])
        before = (tmp_path / "predictions.jsonl").read_bytes()
        with pytest.raises(StoreError, match=message):
            run_predictions(store, INPUTS, lambda batch: output, batch_size=2)
        assert (tmp_path / "predictions.jsonl").read_bytes() == before
        assert store.pending == ("c", "d", "e")
    with open_store(tmp_path) as store:  # and the run can still be finished
        run_predictions(store, INPUTS, lambda batch: tuple("" for _ in batch), batch_size=2)
    assert (tmp_path / "predictions.jsonl").read_bytes().startswith(before)
    assert read_predictions(tmp_path, IDS) == {"a": "x", "b": "", "c": "", "d": "", "e": ""}


def test_text_that_cannot_be_stored_leaves_the_file_unchanged(tmp_path: Path) -> None:
    with open_store(tmp_path) as store:
        with pytest.raises(ValueError):
            run_predictions(store, INPUTS, lambda batch: ["x", "\ud800"], batch_size=2)
        assert lines(tmp_path) == []
        assert store.pending == IDS


@pytest.mark.parametrize("size", [-1, 0, 2.0, True, "2", None])
def test_batch_size_must_be_a_positive_integer(tmp_path: Path, size: object) -> None:
    model = Model()
    with open_store(tmp_path) as store:
        with pytest.raises(ValueError, match="batch size must be a positive integer"):
            run_predictions(store, INPUTS, model, batch_size=size)
        assert (model.seen, lines(tmp_path), store.pending) == ([], [], IDS)


OTHER_WRITER = """
import sys
from pathlib import Path
from scisum.evaluation.predictions import Prediction, PredictionStore
store = PredictionStore(Path(sys.argv[1]), {}, {}, ["a", "b"])
store.append([Prediction(id="a", prediction="x")])
print("ready", flush=True)
sys.stdin.read()
"""


def test_one_writer_and_a_killed_writer_releases_the_run(tmp_path: Path) -> None:
    other = subprocess.Popen(
        [sys.executable, "-B", "-c", OTHER_WRITER, str(tmp_path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env={k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONSTARTUP")},
    )
    try:
        assert other.stdout.readline().strip() == "ready"
        with pytest.raises(StoreError, match="in use by another writer"):
            PredictionStore(tmp_path, {}, {}, ["a", "b"])
    finally:
        other.kill()
        other.communicate(timeout=30)
    with PredictionStore(tmp_path, {}, {}, ["a", "b"]) as store:
        assert store.pending == ("b",)  # the flushed batch survived the kill
