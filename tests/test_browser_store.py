from budget import browser_store as b


def test_roundtrip_and_bad():
    s = {"provider": "openai", "key": "k", "base_url": "", "model": "m"}
    assert b.loads(b.dumps(s)) == {"provider": "openai", "key": "k", "model": "m"}
    assert b.loads("") == {} and b.loads("{bad") == {} and b.loads("[1]") == {} and b.loads(None) == {}


def test_key_per_email_and_js_escape():
    assert b.storage_key("A@x.com") == b.storage_key(" a@x.com ") != b.storage_key("b@x.com")
    assert '"' not in b.js_get('a"b').split("getItem(")[1].split(")")[0][1:-1].replace('\\"', "")
