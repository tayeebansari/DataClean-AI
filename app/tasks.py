import json, os
import joblib
from celery import Celery
from flask_socketio import SocketIO
from . import engine, repo

REDIS = os.getenv("REDIS_URL")
celery = Celery("dataclean", broker=REDIS)

class Cancelled(Exception): pass

@celery.task(name="clean")
def clean_task(*args):
    run_job(*args, SocketIO(message_queue=REDIS))

def run_job(jid, folder, src, root, ids, emitter):
    done, total = 0, len(ids) + 4
    def update(status, stage, progress):
        repo.q(root, "update jobs set status=?,stage=?,progress=? where id=? and status!='cancelled'", status, stage, progress, jid)
        job = repo.q(root, "select * from jobs where id=?", jid)[0]
        emitter.emit("job", job, to=jid)
        if job["status"] == "cancelled": raise Cancelled
    def step(label):
        nonlocal done
        update("running", label, int(100 * done / total)); done += 1
    try:
        step("Loading dataset"); df = engine.load(src)
        step("Profiling"); before = engine.profile(df)
        out, log = engine.clean(df, ids, step)
        step("Validating"); after = engine.profile(out)
        step("Saving files and fitting pipeline")
        out.to_pickle(os.path.join(folder, "clean.pkl"))
        try:
            pipe = engine.pipeline(df.copy())
            if pipe is not None: joblib.dump(pipe, os.path.join(folder, "pipeline.joblib"))
        except (TypeError, ValueError) as e: log.append(f"pipeline not created: {e}")
        report = {"before": before, "after": after, "operations": log, "preview": engine.preview(out)}
        with open(os.path.join(folder, "report.json"), "w") as fh: json.dump(report, fh)
        issues = before["missing"] + before["duplicates"]
        repo.q(root, "update jobs set score=?,rows=?,issues=? where id=?", after["score"], before["rows"], issues, jid)
        update("completed", "Finished", 100)
    except Cancelled: pass
    except Exception as e:
        update("failed", f"Failed: {e}", 100)
