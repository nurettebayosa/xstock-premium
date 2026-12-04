from fastapi.testclient import TestClient

from api.index import app


def test_home_and_unknown_symbol():
    c = TestClient(app)
    r = c.get("/")
    assert r.status_code == 200 and "xStock Premium" in r.text
    assert c.get("/api/history/NOPE").status_code == 404
