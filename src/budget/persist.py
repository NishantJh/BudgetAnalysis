"""Persist small parsed JSON to a GitHub data branch (not main: avoids redeploys/CI).

Needs GITHUB_TOKEN (fine-grained, contents:write on the repo). No token = silent no-op.
"""
import base64
import json
from pathlib import Path

import requests

API = "https://api.github.com"
DIR = "data/parsed"


class Store:
    def __init__(self, token, repo="NishantJh/BudgetAnalysis", branch="parsed-data", base="main", session=None):
        self.token, self.repo, self.branch, self.base = token, repo, branch, base
        self.s = session or requests.Session()
        self.s.headers.update({"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})

    @property
    def ok(self):
        return bool(self.token)

    def _url(self, path):
        return f"{API}/repos/{self.repo}/{path}"

    def _ensure_branch(self):
        r = self.s.get(self._url(f"git/ref/heads/{self.branch}"), timeout=20)
        if r.status_code == 200:
            return
        sha = self.s.get(self._url(f"git/ref/heads/{self.base}"), timeout=20).json()["object"]["sha"]
        self.s.post(self._url("git/refs"), json={"ref": f"refs/heads/{self.branch}", "sha": sha}, timeout=20).raise_for_status()

    def list(self, prefix=""):
        r = self.s.get(self._url(f"contents/{DIR}"), params={"ref": self.branch}, timeout=20)
        if r.status_code != 200:
            return []
        return [f["name"] for f in r.json() if f["name"].startswith(prefix) and f["name"].endswith(".json")]

    def get(self, name, dir=DIR):
        r = self.s.get(self._url(f"contents/{dir}/{name}"), params={"ref": self.branch}, timeout=20)
        if r.status_code != 200:
            return None
        return base64.b64decode(r.json()["content"])

    def put(self, name, data: bytes, dir=DIR):
        """Create/update file. Skips if unchanged."""
        self._ensure_branch()
        path = self._url(f"contents/{dir}/{name}")
        cur = self.s.get(path, params={"ref": self.branch}, timeout=20)
        body = {"message": f"data: parsed {name} [skip ci]", "branch": self.branch,
                "content": base64.b64encode(data).decode()}
        if cur.status_code == 200:
            if base64.b64decode(cur.json()["content"]) == data:
                return False
            body["sha"] = cur.json()["sha"]
        self.s.put(path, json=body, timeout=30).raise_for_status()
        return True


def make(token):
    return Store(token) if token else None


def pull(store, year, dest: Path):
    """Copy saved {year}*.json from the data branch into dest. Returns names pulled."""
    got = []
    try:
        for n in store.list(str(year)):
            if not (dest / n).exists():
                b = store.get(n)
                if b:
                    dest.mkdir(parents=True, exist_ok=True)
                    (dest / n).write_bytes(b)
                    got.append(n)
    except Exception:
        pass
    return got


def push(store, year, src: Path):
    """Save {year}*.json from src to the data branch. Never raises. Returns names saved."""
    done = []
    try:
        for p in sorted(src.glob(f"{year}*.json")):
            json.loads(p.read_text())  # sanity
            if store.put(p.name, p.read_bytes()):
                done.append(p.name)
    except Exception:
        pass
    return done


def pull_speech(store, year, data: Path) -> bool:
    """Fetch speech text saved by the auto-fetch job (data/speech/<year>.txt on the data branch)."""
    dest = data / "speech" / f"{year}.txt"
    if dest.exists():
        return True
    try:
        b = store.get(f"{year}.txt", dir="data/speech")
        if b:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(b)
            return True
    except Exception:
        pass
    return False
