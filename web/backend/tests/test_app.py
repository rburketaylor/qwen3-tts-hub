import json

from fastapi.testclient import TestClient

from web.backend import app as app_module
from web.backend import files
from web.backend.runner import CliResult


def make_client(monkeypatch, tmp_path):
    outputs = tmp_path / "outputs"
    outputs.mkdir()
    monkeypatch.setattr(files, "OUTPUTS_DIR", outputs)
    return TestClient(app_module.app), outputs


def test_outputs_streams_audio_bytes(monkeypatch, tmp_path):
    client, outputs = make_client(monkeypatch, tmp_path)
    payload = b"RIFF\x00\x00\x00\x00WAVEfmt "
    (outputs / "sample.wav").write_bytes(payload)

    resp = client.get("/api/outputs/sample.wav")

    assert resp.status_code == 200
    assert resp.content == payload
    assert resp.headers["content-type"].startswith("audio/")


def test_outputs_blocks_path_traversal(monkeypatch, tmp_path):
    client, outputs = make_client(monkeypatch, tmp_path)
    (tmp_path / "README.md").write_text("secret")

    for encoded in ("..%2FREADME.md", "%2e%2e%2fREADME.md"):
        resp = client.get(f"/api/outputs/{encoded}")
        assert resp.status_code in (403, 404)
        assert b"secret" not in resp.content


def test_benchmark_accepts_string_device_summary(monkeypatch, tmp_path):
    client, outputs = make_client(monkeypatch, tmp_path)

    def fake_run_cli(args, timeout=1200, cwd=None):
        (outputs / "benchmark-summary.json").write_text(
            json.dumps({"avg_inference_seconds": 1.5, "runs": 2, "device": "cuda:0"})
        )
        return CliResult(exit_code=0, stdout="", duration_sec=0.1)

    monkeypatch.setattr(app_module, "run_cli", fake_run_cli)

    resp = client.post("/api/benchmark", json={"text": "hello", "runs": 2})

    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["summary"]["device"] == "cuda:0"
    assert body["summary"]["runs"] == 2


def test_save_temp_file_strips_path_components(monkeypatch, tmp_path):
    uploads = tmp_path / "tmp_uploads"
    monkeypatch.setattr(files, "TEMP_UPLOADS_DIR", uploads)

    saved = files.save_temp_file("../../evil.wav", b"data")

    assert saved.parent == uploads
    assert saved.name == "evil.wav"
    assert saved.read_bytes() == b"data"


def test_clone_rejects_output_outside_outputs(monkeypatch, tmp_path):
    client, outputs = make_client(monkeypatch, tmp_path)
    monkeypatch.setattr(files, "TEMP_UPLOADS_DIR", outputs / "tmp_uploads")
    called = []
    monkeypatch.setattr(app_module, "run_cli", lambda *a, **k: called.append(1))

    resp = client.post(
        "/api/generate/clone",
        data={"text": "hi", "output": "../escape.wav"},
        files={"reference_audio_file": ("ref.wav", b"RIFF....", "audio/wav")},
    )

    assert resp.status_code == 400
    assert not called
