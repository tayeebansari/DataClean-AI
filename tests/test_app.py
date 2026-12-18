import io
import pytest
from app import create_app
from app.web import socketio, attempts
from config import Config
H = {"X-Requested-With": "fetch"}
CSV = ("name,age,pay\n" + "".join(f"p{i},{20+i},{100+i*3}\n" for i in range(30)) + "q,,500\np1,21,103\n").encode()

@pytest.fixture
def app(tmp_path):
    attempts.clear(); Config.DATA_DIR = str(tmp_path)
    a = create_app(); a.testing = True; return a

def signup(app, email):
    c = app.test_client()
    assert c.post("/api/auth/signup", headers=H, json={"email": email, "password": "password1"}).status_code == 200
    return c

def send(c, data, name):
    return c.post("/api/datasets/upload", headers=H, data={"file": (io.BytesIO(data), name)})

def test_flow(app):
    c = signup(app, "a@x.com"); d = send(c, CSV, "a.csv").get_json()
    ids = [r["id"] for r in d["recommendations"] if r["op"] in ("knn", "flag_anomalies", "drop_duplicates")]
    assert len(ids) >= 3
    jid = c.post(f"/api/datasets/{d['id']}/preprocess", headers=H, json={"ids": ids}).get_json()["job_id"]
    res = c.get(f"/api/jobs/{jid}/results").get_json()
    assert res["after"]["missing"] == 0 and res["after"]["duplicates"] == 0
    s = socketio.test_client(app, flask_test_client=c); s.emit("watch", jid)
    assert s.get_received()[0]["args"][0]["status"] == "completed"
    for k in ("csv", "xlsx", "json", "report", "pipeline"):
        assert c.get(f"/api/datasets/{d['id']}/download/{k}").status_code == 200
    assert signup(app, "b@x.com").get(f"/api/jobs/{jid}").status_code == 404

def test_rejects(app):
    assert send(app.test_client(), CSV, "a.csv").status_code == 401
    c = signup(app, "a@x.com")
    assert send(c, b"x", "a.exe").status_code == 400
