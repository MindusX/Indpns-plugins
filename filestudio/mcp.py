"""Serveur MCP minimal (JSON-RPC 2.0) : stdio + HTTP. Sans dépendance au SDK MCP (dont l'API change)."""
import json
import sys

from .errors import StudioError
from .tools import TOOLS, Studio

PROTOCOL = "2025-03-26"
SUPPORTED = {"2024-11-05", "2025-03-26", "2025-06-18"}


class McpHandler:
    def __init__(self, studio, owner="default", local=False, name="file-studio", version="1.0.0"):
        self.studio, self.owner, self.local = studio, owner, local
        self.info = {"name": name, "version": version}

    def handle(self, msg):
        """Retourne la réponse (dict) ou None pour une notification."""
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid request"}}
        mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
        if "id" not in msg:
            return None
        try:
            if method == "initialize":
                v = params.get("protocolVersion")
                res = {"protocolVersion": v if v in SUPPORTED else PROTOCOL, "capabilities": {"tools": {"listChanged": False}},
                       "serverInfo": self.info,
                       "instructions": "Create and read real files (PDF, Word, Excel, PowerPoint, charts). Create charts first, then embed them."}
            elif method == "ping":
                res = {}
            elif method == "tools/list":
                res = {"tools": [{"name": t["name"], "description": t["description"], "inputSchema": t["parameters"]} for t in TOOLS]}
            elif method == "tools/call":
                res = self._call(params.get("name"), params.get("arguments") or {})
            else:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
        except Exception:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": "Internal error"}}
        return {"jsonrpc": "2.0", "id": mid, "result": res}

    def _call(self, name, args):
        try:
            out = self.studio.call(name, args, self.owner, self.local)
            return {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}], "isError": False}
        except StudioError as e:
            return {"content": [{"type": "text", "text": e.message}], "isError": True}
        except Exception:
            return {"content": [{"type": "text", "text": "Unexpected error while running the tool."}], "isError": True}


def run_stdio(studio=None):
    studio = studio or Studio()
    h = McpHandler(studio, local=True)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            out = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            if isinstance(msg, list):
                outs = [r for r in (h.handle(m) for m in msg) if r]
                out = outs or None
            else:
                out = h.handle(msg)
        if out is not None:
            sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
            sys.stdout.flush()
