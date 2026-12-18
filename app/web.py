import json, os, time, uuid
from flask import abort, jsonify, request, send_file, session
from flask_socketio import SocketIO, join_room
from werkzeug.security import check_password_hash, generate_password_hash
from . import repo, tasks

socketio = SocketIO()
attempts = {}

def register(app, folder, source):
    root = app.config["DATA_DIR"]; repo.init(root)
    socketio.init_app(app, message_queue=None if app.testing else tasks.REDIS, async_mode="threading")

    def user():
        return session.get("uid") or abort(401, "Log in first.")
    def job(jid):
        rows = repo.q(root, "select * from jobs where id=? and uid=?", jid, user())
        return rows[0] if rows else abort(404, "Job not found.")
    def login_as(uid, remember):
        session.clear(); session["uid"] = uid; session.permanent = bool(remember)

    @app.post("/api/auth/<action>")
    def auth(action):
        if action == "logout": session.clear(); return jsonify(ok=True)
        d = request.get_json(silent=True) or {}
        email, pw = str(d.get("email", "")).strip().lower(), str(d.get("password", ""))
        if "@" not in email or len(pw) < 8: abort(400, "Enter a valid email and 8+ character password.")
        recent = [t for t in attempts.get(request.remote_addr, []) if time.time() - t < 60]
        if len(recent) >= 10: abort(429, "Too many attempts. Wait a minute.")
        attempts[request.remote_addr] = recent + [time.time()]
        found = repo.q(root, "select * from users where email=?", email)
        if action == "signup":
            if found: abort(409, "That email is already registered.")
            uid = uuid.uuid4().hex
            repo.q(root, "insert into users values(?,?,?,?)", uid, str(d.get("name", ""))[:80], email, generate_password_hash(pw))
        elif action == "login":
            if not found or not check_password_hash(found[0]["pw"], pw): abort(401, "Wrong email or password.")
            uid = found[0]["id"]
        else: abort(404)
        login_as(uid, d.get("remember")); return jsonify(ok=True)

    @app.get("/api/auth/me")
    def me():
        rows = repo.q(root, "select name,email from users where id=?", session.get("uid"))
        return jsonify(user=rows[0] if rows else None)

    @app.post("/api/datasets/<did>/preprocess")
    def preprocess(did):
        uid = user(); path, src = folder(did), source(did)
        ids = (request.get_json(silent=True) or {}).get("ids")
        if not isinstance(ids, list) or len(ids) > 1000: abort(400, "Send a list of recommendation ids.")
        jid = uuid.uuid4().hex
        with open(os.path.join(path, "name.txt")) as fh: name = fh.read()
        repo.q(root, "insert into jobs values(?,?,?,?, 'queued',0,'Waiting for worker',null,0,0,?)", jid, uid, did, name, time.time())
        args = (jid, path, src, root, ids)
        if app.testing: tasks.run_job(*args, socketio)
        elif tasks.REDIS: tasks.clean_task.delay(*args)
        else: socketio.start_background_task(tasks.run_job, *args, socketio)
        return jsonify(job_id=jid), 202

    @app.get("/api/jobs")
    def jobs():
        return jsonify(repo.q(root, "select * from jobs where uid=? order by created desc limit 50", user()))

    @app.get("/api/jobs/<jid>")
    def status(jid): return jsonify(job(jid))

    @app.post("/api/jobs/<jid>/cancel")
    def cancel(jid):
        job(jid)
        repo.q(root, "update jobs set status='cancelled',stage='Cancelled' where id=? and status in ('queued','running')", jid)
        socketio.emit("job", job(jid), to=jid)
        return jsonify(job(jid))

    @app.get("/api/jobs/<jid>/results")
    def results(jid):
        j = job(jid)
        if j["status"] != "completed": abort(409, "Job is not complete.")
        return send_file(os.path.join(folder(j["did"]), "report.json"))

    @socketio.on("watch")
    def watch(jid):
        rows = repo.q(root, "select * from jobs where id=? and uid=?", str(jid), session.get("uid"))
        if rows:
            join_room(rows[0]["id"]); socketio.emit("job", rows[0], to=request.sid)
