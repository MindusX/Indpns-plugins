"""Stockage des fichiers générés : identifiants aléatoires, propriétaire, expiration, quotas, liens signés."""
import hashlib
import hmac
import json
import os
import re
import secrets
import time

from .errors import StudioError

ID_RE = re.compile(r"^[A-Za-z0-9_-]{16,40}$")


def safe_filename(name, ext, default="file"):
    base = os.path.basename(str(name or "")).strip()
    base = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", base)
    base = re.sub(r"[^\w\- .()]+", "", base, flags=re.UNICODE).strip(" .")[:80] or default
    return f"{base}.{ext}"


class FileStore:
    def __init__(self, settings):
        self.s = settings
        self.dir = os.path.abspath(settings.storage_dir)
        os.makedirs(self.dir, exist_ok=True)

    # --- chemins ---
    def _data(self, fid):
        return os.path.join(self.dir, f"{fid}.bin")

    def _meta(self, fid):
        return os.path.join(self.dir, f"{fid}.json")

    # --- écriture ---
    def save(self, owner, data, filename, mime, kind="file"):
        if len(data) > self.s.max_file_mb * 1024 * 1024:
            raise StudioError(f"The file is too large (limit {self.s.max_file_mb} MB). Reduce the content.", "too_large")
        self.cleanup()
        mine = self.list(owner)
        if len(mine) >= self.s.max_files_per_owner:
            raise StudioError(f"File limit reached ({self.s.max_files_per_owner}). Delete old files first.", "quota")
        if sum(m["size"] for m in mine) + len(data) > self.s.max_total_mb_per_owner * 1024 * 1024:
            raise StudioError("Storage quota reached. Delete old files first.", "quota")
        fid = secrets.token_urlsafe(16)
        now = time.time()
        meta = {"id": fid, "owner": owner, "filename": filename, "mime": mime, "size": len(data), "kind": kind,
                "created": now, "expires": now + self.s.ttl_hours * 3600}
        with open(self._data(fid), "wb") as f:
            f.write(data)
        with open(self._meta(fid), "w", encoding="utf-8") as f:
            json.dump(meta, f)
        return meta

    # --- lecture ---
    def meta(self, fid, owner=None):
        if not isinstance(fid, str) or not ID_RE.match(fid):
            raise StudioError("Unknown file id.", "not_found")
        try:
            with open(self._meta(fid), encoding="utf-8") as f:
                m = json.load(f)
        except (OSError, ValueError):
            raise StudioError("File not found or expired.", "not_found")
        if m["expires"] < time.time() or (owner is not None and m["owner"] != owner):
            raise StudioError("File not found or expired.", "not_found")
        return m

    def read(self, fid, owner=None):
        m = self.meta(fid, owner)
        with open(self._data(fid), "rb") as f:
            return m, f.read()

    def path(self, fid, owner=None):
        self.meta(fid, owner)
        return self._data(fid)

    def list(self, owner):
        out = []
        for n in os.listdir(self.dir):
            if n.endswith(".json"):
                try:
                    with open(os.path.join(self.dir, n), encoding="utf-8") as f:
                        m = json.load(f)
                except (OSError, ValueError):
                    continue
                if m.get("owner") == owner and m["expires"] >= time.time():
                    out.append(m)
        return sorted(out, key=lambda m: -m["created"])

    def delete(self, fid, owner):
        self.meta(fid, owner)
        for p in (self._data(fid), self._meta(fid)):
            try:
                os.remove(p)
            except OSError:
                pass

    def cleanup(self):
        now = time.time()
        for n in os.listdir(self.dir):
            if not n.endswith(".json"):
                continue
            p = os.path.join(self.dir, n)
            try:
                with open(p, encoding="utf-8") as f:
                    m = json.load(f)
                if m["expires"] < now:
                    os.remove(p)
                    os.remove(self._data(m["id"]))
            except (OSError, ValueError, KeyError):
                continue

    # --- liens signés ---
    def sign(self, fid, expires):
        return hmac.new(self.s.signing_secret.encode(), f"{fid}.{int(expires)}".encode(), hashlib.sha256).hexdigest()[:32]

    def url(self, meta):
        if not self.s.public_url:
            return None
        exp = int(meta["expires"])
        return f"{self.s.public_url}{self.s.file_route}/{meta['id']}?exp={exp}&sig={self.sign(meta['id'], exp)}"

    def verify(self, fid, exp, sig):
        try:
            exp = int(exp)
        except (TypeError, ValueError):
            return False
        return exp >= time.time() and hmac.compare_digest(self.sign(fid, exp), str(sig or ""))
