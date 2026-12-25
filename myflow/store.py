import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

from .schema import Graph


class Store:
    def __init__(self, path):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS workflows (
                owner TEXT, id TEXT, revision INTEGER, graph TEXT, published INTEGER,
                PRIMARY KEY (owner,id,revision))""")
            db.execute("""CREATE TABLE IF NOT EXISTS runs (
                owner TEXT, id TEXT, state TEXT, PRIMARY KEY (owner,id))""")
            db.execute("""CREATE TABLE IF NOT EXISTS credits (
                id TEXT PRIMARY KEY, model TEXT, amount REAL, status TEXT,
                created REAL, evidence TEXT)""")

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def save(self, owner, graph, workflow_id, base, publish):
        with self.transaction() as db:
            workflow_id = workflow_id or uuid4().hex
            revision = db.execute(
                "SELECT coalesce(max(revision),0) FROM workflows WHERE owner=? AND id=?",
                (owner, workflow_id),
            ).fetchone()[0]
            if revision != base:
                raise HTTPException(409, "Workflow changed. Reload before saving.")
            db.execute("INSERT INTO workflows VALUES(?,?,?,?,?)",
                       (owner, workflow_id, revision + 1, graph.model_dump_json(), publish))
            return dict(id=workflow_id, revision=revision + 1, published=publish, graph=graph)

    def workflows(self, owner):
        with self.transaction() as db:
            rows = db.execute("""SELECT * FROM workflows w WHERE owner=? AND revision=(
                SELECT max(revision) FROM workflows WHERE owner=w.owner AND id=w.id)
                ORDER BY rowid DESC""", (owner,)).fetchall()
            return [dict(id=r["id"], revision=r["revision"], published=bool(r["published"]),
                         graph=json.loads(r["graph"])) for r in rows]

    def start(self, owner, graph, request, request_id, score=None):
        if score is None and any(node.kind == "score_check" for node in graph.nodes):
            raise HTTPException(422, "Enter a score percentage to test this workflow")
        run_id = request_id or uuid4().hex
        with self.transaction() as db:
            existing = db.execute("SELECT state FROM runs WHERE owner=? AND id=?",
                                  (owner, run_id)).fetchone()
            if existing:
                return json.loads(existing[0])
            trigger = next(node.id for node in graph.nodes if node.kind in ("form", "manual"))
            run = dict(id=run_id, title=graph.title, graph=graph.model_dump(), request=request,
                       cursor=trigger, status="running", timeline=[], outbox=[], decision=None,
                       score=score)
            advance(run)
            db.execute("INSERT INTO runs VALUES(?,?,?)", (owner, run_id, json.dumps(run)))
            return run

    def runs(self, owner):
        with self.transaction() as db:
            rows = db.execute("SELECT state FROM runs WHERE owner=? ORDER BY rowid DESC",
                              (owner,)).fetchall()
            return [self.refresh(db, owner, json.loads(row[0])) for row in rows]

    def refresh(self, db, owner, run):
        if run["status"] == "delayed" and run["due"] <= time.time():
            run["status"] = "running"
            advance(run)
            self.update(db, owner, run)
        return run

    def update(self, db, owner, run):
        db.execute("UPDATE runs SET state=? WHERE owner=? AND id=?",
                   (json.dumps(run), owner, run["id"]))

    def act(self, owner, run_id, choice):
        with self.transaction() as db:
            row = db.execute("SELECT state FROM runs WHERE owner=? AND id=?",
                             (owner, run_id)).fetchone()
            if not row:
                raise HTTPException(404, "Run unavailable")
            run = self.refresh(db, owner, json.loads(row[0]))
            if choice == "cancel" and run["status"] in ("waiting", "delayed"):
                run["status"] = "cancelled"
            elif choice in ("yes", "no") and run["status"] == "waiting":
                run["decision"] = choice
                run["timeline"].append(dict(label="Approval decision", state=choice, at=time.time()))
                run["status"] = "running"
                advance(run)
            else:
                raise HTTPException(409, "This action is no longer available")
            self.update(db, owner, run)
            return run


def advance(run):
    graph = Graph.model_validate(run["graph"])
    nodes = {node.id: node for node in graph.nodes}
    while run["cursor"]:
        node = nodes[run["cursor"]]
        branch = run["decision"] if node.kind == "decision" else None
        if node.kind == "score_check":
            branch = "yes" if run["score"] >= node.threshold else "no"
        edge = next((e for e in graph.edges if e.source == node.id and e.branch == branch), None)
        run["cursor"] = edge.target if edge else None
        state = "completed"
        if node.kind == "approval":
            run["status"] = state = "waiting"
        if node.kind in ("notify", "record"):
            run["outbox"].append(dict(node=node.id, message=node.label, request=run["request"]))
        if node.kind == "delay" and node.seconds:
            run["status"] = state = "delayed"
            run["due"] = time.time() + node.seconds
        run["timeline"].append(dict(node=node.id, label=node.label, state=state, at=time.time()))
        if run["status"] != "running":
            return
    run["status"] = "completed"
    visited = {event.get("node") for event in run["timeline"]}
    for node in graph.nodes:
        if node.id not in visited:
            run["timeline"].append(dict(node=node.id, label=node.label, state="skipped", at=time.time()))
