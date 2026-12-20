import os
import secrets


def _int(name, default):
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


class Settings:
    def __init__(self, **over):
        e = os.environ.get
        self.storage_dir = over.get("storage_dir") or e("STORAGE_DIR", "./data/files")
        self.public_url = (over.get("public_url") or e("PUBLIC_URL", "")).rstrip("/")
        self.signing_secret = over.get("signing_secret") or e("SIGNING_SECRET") or secrets.token_hex(32)
        keys = over.get("api_keys") if "api_keys" in over else e("API_KEYS", "")
        self.api_keys = _parse_keys(keys)
        self.ttl_hours = over.get("ttl_hours") or _int("FILE_TTL_HOURS", 24)
        self.max_files_per_owner = over.get("max_files_per_owner") or _int("MAX_FILES_PER_KEY", 200)
        self.max_file_mb = over.get("max_file_mb") or _int("MAX_FILE_MB", 25)
        self.max_total_mb_per_owner = over.get("max_total_mb_per_owner") or _int("MAX_TOTAL_MB_PER_KEY", 500)
        self.max_requests_per_minute = over.get("max_requests_per_minute") or _int("RATE_LIMIT_PER_MINUTE", 60)
        self.file_route = over.get("file_route") or e("FILE_ROUTE", "/files")
        self.brand = over.get("brand") or e("BRAND_NAME", "File Studio")


def _parse_keys(raw):
    """« label:clé,label2:clé2 » ou simplement « clé1,clé2 »."""
    out = {}
    for i, part in enumerate(p.strip() for p in (raw or "").split(",") if p.strip()):
        label, sep, key = part.partition(":")
        if not sep:
            label, key = f"key{i + 1}", part
        out[key] = label
    return out
