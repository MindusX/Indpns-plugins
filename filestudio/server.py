"""API HTTP (Flask) : outils, MCP streamable-HTTP, téléchargements signés, OpenAPI."""
import hmac
import re
import json
import time
from collections import defaultdict, deque

from werkzeug.middleware.proxy_fix import ProxyFix
from flask import Flask, Response, jsonify, render_template_string, request, send_file

from . import __version__
from .config import Settings
from .errors import StudioError
from .mcp import McpHandler
from .tools import TOOL_NAMES, TOOLS, Studio, openai_functions

LANDING = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>{{brand}}</title><style>body{font:16px/1.6 system-ui;max-width:720px;margin:3rem auto;padding:0 1rem;color:#0f172a}
code,pre{background:#f1f5f9;padding:.15rem .4rem;border-radius:6px}pre{padding:1rem;overflow:auto}h1{margin-bottom:0}.s{color:#64748b}</style>
<h1>{{brand}}</h1><p class=s>Files for AI models: PDF, Word, Excel, PowerPoint, charts. v{{v}}</p>
<ul>{% for t in tools %}<li><code>{{t.name}}</code> — {{t.description[:110]}}…</li>{% endfor %}</ul>
<p>MCP endpoint: <code>POST /mcp</code> · OpenAPI: <code>/openapi.json</code> · Function manifest: <code>/manifest.json</code></p>
<pre>curl -X POST {{base}}/tools/create_document \\
  -H "Authorization: Bearer YOUR_KEY" -H "Content-Type: application/json" \\
  -d '{"title":"Hello","content":"# Hi\\n\\nIt works."}'</pre>"""


def create_app(settings=None):
    s = settings or Settings()
    studio = Studio(s)
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = (s.max_file_mb + 10) * 1024 * 1024
    app.studio = studio
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)  # derrière le proxy HF : https correct
    hits = defaultdict(deque)

    def auth():
        if not s.api_keys:
            return None, (jsonify(error="Server has no API_KEYS configured."), 503)
        h = request.headers.get("Authorization", "")
        tok = h[7:].strip() if h.lower().startswith("bearer ") else request.headers.get("X-API-Key", "")
        for key, label in s.api_keys.items():
            if tok and hmac.compare_digest(tok, key):
                q = hits[label]; now = time.time()
                while q and q[0] < now - 60:
                    q.popleft()
                if len(q) >= s.max_requests_per_minute:
                    return None, (jsonify(error="Rate limit exceeded."), 429)
                q.append(now)
                # Une même clé (ex. Mindus) peut servir plusieurs utilisateurs finaux : fichiers isolés par X-End-User.
                eu = re.sub(r"[^\w.@-]", "", request.headers.get("X-End-User", ""))[:64]
                return (f"{label}:{eu}" if eu else label), None
        return None, (jsonify(error="Invalid or missing API key."), 401)

    @app.before_request
    def autodetect_public_url():
        # Si PUBLIC_URL n'est pas défini, on utilise l'adresse réellement appelée (https grâce à ProxyFix).
        if not s.public_url and request.host and not request.host.startswith(("127.", "localhost")):
            s.public_url = request.host_url.rstrip("/")

    @app.after_request
    def sec(r):
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["Referrer-Policy"] = "no-referrer"
        return r

    @app.get("/")
    def home():
        return render_template_string(LANDING, brand=s.brand, v=__version__, tools=TOOLS, base=s.public_url or request.host_url.rstrip("/"))

    @app.get("/healthz")
    def health():
        return jsonify(status="ok", version=__version__)

    @app.get("/manifest.json")
    def manifest():
        return jsonify(name="file-studio", version=__version__, tools=openai_functions())

    @app.get("/openapi.json")
    def openapi():
        paths = {f"/tools/{t['name']}": {"post": {"operationId": t["name"], "summary": t["description"],
                 "security": [{"bearer": []}],
                 "requestBody": {"required": True, "content": {"application/json": {"schema": t["parameters"]}}},
                 "responses": {"200": {"description": "Result"}, "400": {"description": "Invalid input"}}}} for t in TOOLS}
        return jsonify(openapi="3.0.3", info={"title": s.brand, "version": __version__}, paths=paths,
                       components={"securitySchemes": {"bearer": {"type": "http", "scheme": "bearer"}}})

    @app.post("/tools/<name>")
    def tool(name):
        owner, err = auth()
        if err:
            return err
        if name not in TOOL_NAMES:
            return jsonify(error="Unknown tool."), 404
        args = request.get_json(silent=True)
        if args is None:
            args = {}
        try:
            return jsonify(ok=True, result=studio.call(name, args, owner))
        except StudioError as e:
            return jsonify(ok=False, error=e.message, code=e.code), (404 if e.code == "not_found" else 400)
        except Exception:
            app.logger.exception("tool failed")
            return jsonify(ok=False, error="Internal error."), 500

    @app.post("/mcp")
    def mcp():
        owner, err = auth()
        if err:
            return err
        msg = request.get_json(silent=True)
        h = McpHandler(studio, owner=owner)
        if isinstance(msg, list):
            outs = [r for r in (h.handle(m) for m in msg) if r]
            return (jsonify(outs), 200) if outs else ("", 202)
        out = h.handle(msg)
        return (jsonify(out), 200) if out else ("", 202)

    @app.get("/mcp")
    def mcp_get():
        return Response(status=405, headers={"Allow": "POST"})

    @app.get("/files/<fid>")
    def download(fid):
        if not studio.store.verify(fid, request.args.get("exp"), request.args.get("sig")):
            return jsonify(error="Invalid or expired link."), 403
        try:
            m = studio.store.meta(fid)
        except StudioError:
            return jsonify(error="File not found or expired."), 404
        return send_file(studio.store.path(fid), mimetype=m["mime"], as_attachment=True, download_name=m["filename"])

    @app.errorhandler(413)
    def too_big(_):
        return jsonify(error="Request too large."), 413

    return app


app = None


def get_app():
    global app
    if app is None:
        app = create_app()
    return app
