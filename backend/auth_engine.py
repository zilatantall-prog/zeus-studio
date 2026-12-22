import json, os, secrets, threading
from datetime import datetime
from pathlib import Path

STORAGE = Path(__file__).resolve().parent.parent / "storage"
CODES_FILE = STORAGE / "access_codes.json"
LOCK = threading.Lock()


def _load():
    if not CODES_FILE.exists():
        return {"codes": {}}
    try:
        return json.loads(CODES_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"codes": {}}


def _save(data):
    CODES_FILE.parent.mkdir(parents=True, exist_ok=True)
    CODES_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def admin_code():
    return os.environ.get("ZEUS_ADMIN_CODE", "ZEUS-ADMIN-0000")


def is_admin(code):
    return bool(code) and code == admin_code()


def _gen_code():
    return "ZEUS-" + secrets.token_hex(2).upper() + "-" + secrets.token_hex(2).upper()


def generate_codes_batch(count, level="video", owner_prefix="user"):
    with LOCK:
        data = _load()
        created = []
        for i in range(count):
            c = _gen_code()
            while c in data["codes"]:
                c = _gen_code()
            data["codes"][c] = {
                "owner": f"{owner_prefix}{i+1}",
                "level": level,
                "devices": [],
                "active": True,
                "created": datetime.utcnow().isoformat(timespec="seconds") + "Z",
            }
            created.append(c)
        _save(data)
        return created


def verify_code_request(code, device_id):
    if not code:
        return False
    if is_admin(code):
        return True
    with LOCK:
        data = _load()
        entry = data["codes"].get(code)
        if not entry or not entry.get("active", True):
            return False
        devices = entry.get("devices", [])
        if not device_id:
            return False
        if not devices:
            entry["devices"].append(device_id)
            _save(data)
            return True
        return device_id in devices


def list_codes():
    with LOCK:
        return _load()["codes"]


def revoke_code(code):
    with LOCK:
        data = _load()
        if code in data["codes"]:
            data["codes"][code]["active"] = False
            _save(data)
            return True
        return False


def reset_device(code):
    with LOCK:
        data = _load()
        if code in data["codes"]:
            data["codes"][code]["devices"] = []
            _save(data)
            return True
        return False
