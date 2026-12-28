"""Verification and anonymous download of metric code. No network, no real metric files."""

from __future__ import annotations

import hashlib
import io
import sys
from pathlib import Path
from typing import Any

import pytest

import metric_code as mc
import rescore_predictions as rp

REVISION = "a" * 40
SOURCE = b"VALUE = 1\n"


def pin(sources: dict[str, bytes]) -> rp.MetricPin:
    return rp.MetricPin(REVISION, {n: hashlib.sha256(b).hexdigest() for n, b in sources.items()})


def cache(root: Path, name: str, sources: dict[str, bytes]) -> Path:
    folder = root / name / REVISION
    folder.mkdir(parents=True)
    for file_name, content in sources.items():
        (folder / file_name).write_bytes(content)
    return folder


@pytest.mark.parametrize(
    "hashes",
    [
        {},
        {"bleu.py": "0" * 64},
        {"bleu.py": "0" * 64, "nmt_bleu.py": "0" * 64, "tokenizer_13a.py": "0" * 64, "x.py": "0" * 64},
    ],
)
def test_file_list_must_be_complete(tmp_path: Path, hashes: dict[str, str]) -> None:
    with pytest.raises(rp.RescoreError, match="file list"):
        mc.load_metric("bleu", rp.MetricPin(REVISION, hashes), cache_dir=tmp_path)


def test_revision_must_be_a_commit_id(tmp_path: Path) -> None:
    bad = rp.MetricPin("main", {"rouge.py": "0" * 64})
    with pytest.raises(rp.RescoreError, match="revision"):
        mc.load_metric("rouge", bad, cache_dir=tmp_path)


def test_altered_code_is_rejected_without_running(tmp_path: Path) -> None:
    sentinel = tmp_path / "executed"
    altered = f"open({str(sentinel)!r}, 'w').close()\n".encode()
    cache(tmp_path, "rouge", {"rouge.py": altered})
    with pytest.raises(rp.RescoreError, match="pinned hash"):
        mc.load_metric("rouge", pin({"rouge.py": SOURCE}), cache_dir=tmp_path, download=False)
    assert not sentinel.exists()
    assert not [name for name in sys.modules if name.startswith("scisum_metric_")]


def test_crlf_cache_file_verifies(tmp_path: Path) -> None:
    cache(tmp_path, "rouge", {"rouge.py": b"VALUE = 1\r\n"})
    found = mc.verified_sources("rouge", pin({"rouge.py": SOURCE}), tmp_path, download=False)
    assert found == {"rouge.py": SOURCE}


def test_missing_file_fails_clearly_when_downloads_are_off(tmp_path: Path) -> None:
    with pytest.raises(rp.RescoreError, match="--fetch-metrics"):
        mc.verified_sources("rouge", pin({"rouge.py": SOURCE}), tmp_path, download=False)


def test_download_sends_no_credentials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HF_TOKEN", "hf_fake_token_for_test")
    monkeypatch.setenv("HF_HUB_DISABLE_IMPLICIT_TOKEN", "0")
    requests: list[Any] = []

    def fake_urlopen(request: Any, timeout: float) -> io.BytesIO:
        requests.append(request)
        return io.BytesIO(SOURCE)

    monkeypatch.setattr(mc, "urlopen", fake_urlopen)
    mc.verified_sources("rouge", pin({"rouge.py": SOURCE}), tmp_path, download=True)
    (request,) = requests
    headers = {key.lower(): value for key, value in request.header_items()}
    assert set(headers) == {"user-agent"}
    assert "hf_fake" not in request.full_url and REVISION in request.full_url
    assert (tmp_path / "rouge" / REVISION / "rouge.py").read_bytes() == SOURCE


def test_bad_download_is_not_cached(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mc, "urlopen", lambda request, timeout: io.BytesIO(b"other"))
    with pytest.raises(rp.RescoreError, match="pinned hash"):
        mc.verified_sources("rouge", pin({"rouge.py": SOURCE}), tmp_path, download=True)
    assert not list(tmp_path.rglob("*.py"))


def test_external_file_comes_from_a_fixed_commit() -> None:
    url = mc.EXTERNAL_URLS[("bleu", "nmt_bleu.py")]
    assert url.startswith("https://raw.githubusercontent.com/tensorflow/nmt/")
    assert len(url.split("/")[5]) == 40


def test_download_failure_is_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def offline(request: Any, timeout: float) -> None:
        raise OSError("no route")

    monkeypatch.setattr(mc, "urlopen", offline)
    with pytest.raises(rp.RescoreError, match="download"):
        mc.verified_sources("rouge", pin({"rouge.py": SOURCE}), tmp_path, download=True)
