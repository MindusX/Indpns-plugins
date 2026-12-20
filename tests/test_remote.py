import os, sys, threading
import pytest
from werkzeug.serving import make_server
from filestudio.server import create_app

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "mindus"))


@pytest.fixture
def live(settings):
    srv = make_server("127.0.0.1", 0, create_app(settings), threaded=True)
    t = threading.Thread(target=srv.serve_forever, daemon=True); t.start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def fresh(monkeypatch, **env):
    for k in ("FILESTUDIO_URL", "FILESTUDIO_KEY", "FILESTUDIO_TIMEOUT"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    import filestudio_remote as r
    return r


def test_remote_ok_and_user_isolation(live, monkeypatch):
    r = fresh(monkeypatch, FILESTUDIO_URL=live, FILESTUDIO_KEY="KEYA")
    a = r.execute("create_document", {"content": "# hi", "format": "md"}, 1)
    assert a["success"] and a["download_url"].startswith("https://x.test/files/")
    assert len(r.execute("list_files", {}, 1)["files"]) == 1
    assert r.execute("list_files", {}, 2)["files"] == []          # autre utilisateur Mindus
    assert r.execute("get_file_link", {"file_id": a["file_id"]}, 2)["success"] is False


def test_remote_errors_are_clear(live, monkeypatch):
    r = fresh(monkeypatch, FILESTUDIO_URL=live, FILESTUDIO_KEY="WRONG")
    e = r.execute("list_files", {}, 1)
    assert e["success"] is False and "FILESTUDIO_KEY" in e["error"]
    r = fresh(monkeypatch, FILESTUDIO_URL=live, FILESTUDIO_KEY="KEYA")
    e = r.execute("create_document", {"content": ""}, 1)
    assert e["success"] is False and e["code"] == "invalid_input"


def test_down_space_falls_back_locally(tmp_path, monkeypatch):
    monkeypatch.setenv("FILESTUDIO_DIR", str(tmp_path)); monkeypatch.setenv("PUBLIC_URL", "https://m.test")
    import filestudio_tools; filestudio_tools._studio = None
    r = fresh(monkeypatch, FILESTUDIO_URL="http://127.0.0.1:9", FILESTUDIO_KEY="k", FILESTUDIO_TIMEOUT="2")
    out = r.execute("create_document", {"content": "# a", "format": "md"}, 5)
    assert out["success"] and out["download_url"].startswith("https://m.test/filestudio/")


def test_unconfigured_and_tools(monkeypatch, tmp_path):
    monkeypatch.setenv("FILESTUDIO_DIR", str(tmp_path))
    import filestudio_tools; filestudio_tools._studio = None
    r = fresh(monkeypatch)
    assert r.execute("create_document", {"content": "x", "format": "md"}, 1)["success"]  # secours local
    assert r.tools_definition()[0]["type"] == "function" and "read_file" in r.TOOL_NAMES
