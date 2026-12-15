"""Minimal Mattermost REST client for stack setup and hooks."""
import json
import time
import urllib.error
import urllib.request


class MMError(RuntimeError):
    pass


class Session:
    def __init__(self, base: str, user: str, password: str):
        self.base = base
        self.user = user
        req = urllib.request.Request(base + "/api/v4/users/login", method="POST",
                                     data=json.dumps({"login_id": user, "password": password}).encode())
        try:
            with urllib.request.urlopen(req) as r:
                self.token = r.headers["Token"]
                self.uid = json.loads(r.read())["id"]
        except urllib.error.HTTPError as e:
            raise MMError(f"login {user} at {base}: HTTP {e.code}") from None

    def call(self, method: str, path: str, body=None, ok=()):
        req = urllib.request.Request(self.base + path, method=method,
                                     data=json.dumps(body).encode() if body is not None else None)
        req.add_header("Authorization", f"Bearer {self.token}")
        req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req) as r:
                raw = r.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            if e.code in ok:
                return None
            raise MMError(f"{method} {path} as {self.user}: HTTP {e.code} {e.read()[:300]!r}") from None

    def get(self, path):
        return self.call("GET", path)

    def post(self, path, body=None, **kw):
        return self.call("POST", path, body, **kw)

    def put(self, path, body=None, **kw):
        return self.call("PUT", path, body, **kw)


def wait_ping(base: str, timeout_s=180):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(base + "/api/v4/system/ping", timeout=3):
                return
        except (urllib.error.URLError, OSError):
            time.sleep(2)
    raise MMError(f"{base} did not answer /system/ping within {timeout_s}s")


def retry(fn, attempts=15, delay=2.0):
    """Calls fn until it stops raising MMError: plugin APIs answer 404 for a moment after enable."""
    for i in range(attempts):
        try:
            return fn()
        except MMError:
            if i == attempts - 1:
                raise
            time.sleep(delay)
