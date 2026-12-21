import json, re
from filestudio.mcp import McpHandler

H = {"Authorization": "Bearer KEYA"}


def test_health_landing_manifest(client):
    assert client.get("/healthz").json["status"] == "ok"
    assert b"create_document" in client.get("/").data
    m = client.get("/manifest.json").json
    assert {t["function"]["name"] for t in m["tools"]} >= {"create_document", "read_file", "create_chart"}
    assert "/tools/create_spreadsheet" in client.get("/openapi.json").json["paths"]


def test_auth(client):
    assert client.post("/tools/list_files").status_code == 401
    assert client.post("/tools/list_files", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.post("/tools/list_files", headers=H).status_code == 200
    assert client.post("/tools/list_files", headers={"X-API-Key": "KEYB"}).status_code == 200


def test_no_keys_means_closed(settings):
    from filestudio.server import create_app
    settings.api_keys = {}
    assert create_app(settings).test_client().post("/tools/list_files").status_code == 503


def test_create_and_download(client):
    r = client.post("/tools/create_document", headers=H, json={"title": "Doc", "content": "# Hi", "format": "pdf"})
    assert r.status_code == 200
    url = r.json["result"]["download_url"].replace("https://x.test", "")
    d = client.get(url)
    assert d.status_code == 200 and d.data[:4] == b"%PDF" and "attachment" in d.headers["Content-Disposition"]
    assert d.headers["X-Content-Type-Options"] == "nosniff"
    assert client.get(re.sub(r"sig=\w+", "sig=" + "0" * 32, url)).status_code == 403
    assert client.get("/files/abc").status_code == 403


def test_errors_are_400_and_isolated(client):
    assert client.post("/tools/create_document", headers=H, json={"content": ""}).status_code == 400
    assert client.post("/tools/nope", headers=H, json={}).status_code == 404
    fid = client.post("/tools/create_document", headers=H, json={"content": "a", "format": "md"}).json["result"]["file_id"]
    r = client.post("/tools/get_file_link", headers={"Authorization": "Bearer KEYB"}, json={"file_id": fid})
    assert r.status_code == 404


def test_rate_limit(settings):
    from filestudio.server import create_app
    settings.max_requests_per_minute = 2
    c = create_app(settings).test_client()
    codes = [c.post("/tools/list_files", headers=H).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def mcp(client, msg, headers=H):
    return client.post("/mcp", headers=headers, json=msg)


def test_mcp_http_flow(client):
    r = mcp(client, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}})
    assert r.json["result"]["protocolVersion"] == "2025-06-18" and "tools" in r.json["result"]["capabilities"]
    assert mcp(client, {"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202
    tl = mcp(client, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}).json["result"]["tools"]
    assert "inputSchema" in tl[0] and len(tl) == 8
    c = mcp(client, {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "create_document",
            "arguments": {"content": "# x", "format": "docx"}}}).json["result"]
    assert c["isError"] is False and json.loads(c["content"][0]["text"])["filename"].endswith(".docx")
    e = mcp(client, {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "create_document", "arguments": {}}}).json["result"]
    assert e["isError"] is True
    assert mcp(client, {"jsonrpc": "2.0", "id": 5, "method": "x"}).json["error"]["code"] == -32601
    assert client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "ping"}).status_code == 401


def test_mcp_stdio_local_path(studio):
    h = McpHandler(studio, local=True)
    out = h.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "create_chart", "arguments": {"series": [{"values": [1, 2]}]}}})
    d = json.loads(out["result"]["content"][0]["text"])
    assert d["local_path"].endswith(".bin") or "/" in d["local_path"]


def test_stdio_process(tmp_path):
    import subprocess, sys, os
    root = os.path.dirname(os.path.dirname(__file__))
    inp = "\n".join(json.dumps(m) for m in [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]) + "\n"
    p = subprocess.run([sys.executable, "-m", "filestudio"], input=inp, capture_output=True, text=True, cwd=root,
                       env={**os.environ, "STORAGE_DIR": str(tmp_path)}, timeout=60)
    lines = [json.loads(l) for l in p.stdout.splitlines()]
    assert len(lines) == 2 and lines[1]["result"]["tools"]


def test_mindus_adapter(tmp_path, monkeypatch):
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "mindus"))
    monkeypatch.setenv("FILESTUDIO_DIR", str(tmp_path)); monkeypatch.setenv("PUBLIC_URL", "https://m.test")
    import filestudio_tools as ft
    ft._studio = None
    assert ft.tools_definition()[0]["type"] == "function" and "create_document" in ft.TOOL_NAMES
    r = ft.execute("create_document", {"content": "# a"}, 7)
    assert r["success"] and r["download_url"].startswith("https://m.test/filestudio/")
    assert ft.execute("create_document", {}, 7)["success"] is False
    assert ft.execute("list_files", {}, 8)["files"] == []
    from flask import Flask
    app = Flask(__name__); ft.register_download_route(app)
    url = r["download_url"].replace("https://m.test", "")
    assert app.test_client().get(url).data[:4] == b"%PDF"


def test_public_url_autodetected_behind_proxy(tmp_path):
    from filestudio.config import Settings
    from filestudio.server import create_app
    s = Settings(storage_dir=str(tmp_path), api_keys="a:K", signing_secret="x")
    c = create_app(s).test_client()
    r = c.post("/tools/create_document", headers={"Authorization": "Bearer K", "X-Forwarded-Proto": "https",
               "X-Forwarded-Host": "me-filestudio.hf.space"}, base_url="http://internal:7860",
               json={"content": "a", "format": "md"})
    assert r.json["result"]["download_url"].startswith("https://me-filestudio.hf.space/files/")
