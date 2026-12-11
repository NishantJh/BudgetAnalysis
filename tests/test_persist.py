import base64
import json
from budget import persist


class R:
    def __init__(s, code, js=None): s.status_code, s._j = code, js or {}
    def json(s): return s._j
    def raise_for_status(s): pass


class FakeSession:
    def __init__(s): s.headers, s.files, s.refs = {}, {}, set()
    def get(s, url, params=None, timeout=0):
        if "git/ref/heads/parsed-data" in url:
            return R(200 if s.refs else 404)
        if "git/ref/heads/main" in url:
            return R(200, {"object": {"sha": "x"}})
        name = url.split("/contents/")[1]
        if name == "data/parsed":
            return R(200, [{"name": n.split("/")[-1]} for n in s.files])
        if name in s.files:
            return R(200, {"content": base64.b64encode(s.files[name]).decode(), "sha": "s"})
        return R(404)
    def post(s, url, json=None, timeout=0): s.refs.add(json["ref"]); return R(201)
    def put(s, url, json=None, timeout=0):
        s.files[url.split("/contents/")[1]] = base64.b64decode(json["content"]); return R(200)


def test_roundtrip(tmp_path):
    st = persist.Store("t", session=FakeSession())
    src, dst = tmp_path / "a", tmp_path / "b"
    src.mkdir()
    (src / "2026.json").write_text(json.dumps({"k": 1}))
    (src / "2026_detail.json").write_text("{}")
    (src / "2025.json").write_text("{}")
    assert persist.push(st, 2026, src) == ["2026.json", "2026_detail.json"]
    assert persist.push(st, 2026, src) == []  # unchanged
    assert persist.pull(st, 2026, dst) == ["2026.json", "2026_detail.json"]
    assert json.loads((dst / "2026.json").read_text()) == {"k": 1}


def test_no_token():
    assert persist.make("") is None
