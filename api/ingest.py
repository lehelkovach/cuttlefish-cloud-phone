"""Who may publish to this phone's camera, and whether a stream is arriving.

nginx-rtmp asks `POST /ingest/publish` before it accepts a publisher. The right
key is answered with a redirect to `cam`, so everything behind nginx (the camera
feed, the status page) knows the stream by that name and never by the key.
Only a SHA-256 of the key is kept.

No key ever set: the documented name `cam` publishes (a phone used by hand).
A key set: only that key. A key of `null`: nobody.
"""

import hashlib
import hmac
import os
import re
import tempfile
import time
import urllib.request
import xml.etree.ElementTree as ET

KEY_FILE = os.environ.get("INGEST_KEY_FILE", "/etc/cloud-phone/ingest-key")
NGINX_URL = os.environ.get("INGEST_NGINX_URL", "http://127.0.0.1:8081")
STREAM = "cam"
KEY_RE = re.compile(r"[A-Za-z0-9_-]{16,128}")


def _hash(key):
    return hashlib.sha256(key.encode()).hexdigest()


def set_key(key):
    """Replace the accepted key (`None`: accept nobody) and end the stream of whoever is publishing."""
    if key is not None and not (isinstance(key, str) and KEY_RE.fullmatch(key)):
        raise ValueError("stream_key must be 16 to 128 letters, digits, - or _, or null")
    folder = os.path.dirname(KEY_FILE)
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder)  # mode 0600
    with os.fdopen(fd, "w") as f:
        f.write(_hash(key) if key else "none")
    os.replace(tmp, KEY_FILE)
    drop_publisher()


def may_publish(name):
    """`None` (no), `STREAM` (yes, under that name)."""
    try:
        with open(KEY_FILE) as f:
            want = f.read().strip()
    except FileNotFoundError:
        return STREAM if name == STREAM else None
    return STREAM if hmac.compare_digest(want, _hash(name or "")) else None


def _get(path):
    with urllib.request.urlopen(NGINX_URL + path, timeout=3) as r:
        return r.read().decode("utf-8", "replace")


def drop_publisher():
    try:
        _get(f"/control/drop/publisher?app=live&name={STREAM}")
    except OSError:
        return False  # nginx is down or nobody is publishing: nothing to end
    return True


def read_stat():
    try:
        return _get("/stat")
    except OSError:
        return None


def status():
    """{"publishing", "since"}, or None when nginx's status page cannot be read."""
    xml = read_stat()
    try:
        root = ET.fromstring(xml or "")
    except ET.ParseError:
        return None
    for s in root.iter("stream"):
        if (s.findtext("name") or "").strip() == STREAM and s.find("publishing") is not None:
            began = time.time() - float(s.findtext("time") or 0) / 1000
            return {"publishing": True, "since": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(began))}
    return {"publishing": False, "since": None}
