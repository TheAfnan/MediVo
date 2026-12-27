"""Reopen the same database across two independent API and PostgreSQL lifetimes."""

import subprocess
import sys

from server.db import ROOT

SAVE = """
from fastapi.testclient import TestClient
from server.api import make_app
from server.db import Store, ROOT
from pathlib import Path
import json

db=Store(ROOT/'.test-restart')
here='http://localhost:3000'
headers={'x-medivo':'1','origin':here}
p=TestClient(make_app(db),base_url=here,headers=headers)
session_path=db.folder/'test.session'
if first:
    db.setup(reset=True)
    op=TestClient(make_app(db),base_url=here,headers=headers)
    assert op.post('/api/inbox/unlock',json={'pin':db.pin.decode()}).status_code==200
    assert p.post('/api/code',json={'patient':'MV-1042'}).status_code==200
    code=op.get('/api/inbox').json()[0]['code']
    assert p.post('/api/verify',json={'code':code}).status_code==200
    from uuid import uuid4
    for text in ["12 se pehle review chahiye","What should I bring for my scan?"]:
        assert p.post("/api/voice/turn",json={"text":text,"request_id":str(uuid4())}).status_code==200
    with session_path.open('w') as file:
        session_path.chmod(0o600)
        file.write(p.cookies.get('mv_patient'))
else:
    p.cookies.set('mv_patient',session_path.read_text())
    session_path.unlink()
r=p.get('/api/me')
assert r.status_code==200
rows=r.json()
assert len(rows['visits'])==len(rows['history'])==3
tasks=p.get("/api/voice/tasks").json()
assert len(tasks)==2
current=p.get("/api/voice").json()
assert current["answer"]["guide"]["service"]=="scan"
events=p.get("/api/voice/tasks/"+current["task_id"]+"/trace").json()
assert events[0]["events"][2]==["guide","current"]
print(json.dumps([rows["visits"],rows["history"],tasks,current,events],sort_keys=True))
"""


def test_full_restart():
    def snapshot(first):
        return subprocess.check_output(
            [sys.executable, "-c", f"first={first!r}\n" + SAVE], cwd=ROOT, timeout=160
        )

    initial = snapshot(True)
    assert not (ROOT / ".test-restart/pg/postmaster.pid").exists()
    assert initial == snapshot(False)
