"""A dedicated test worker exits after publication. Run with PYTHONPATH=src;. from project root."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from fastapi.testclient import TestClient
from api.main import create_app
from api.run_manager import _RunChannel
from aaflht.repository import atomic, digest, encode


def main():
    root=Path(sys.argv[1]).resolve()
    if len(sys.argv)==2:
        root.mkdir(parents=True,exist_ok=False)
        cmd=[sys.executable,"-B","-m","scripts.repository_crash",str(root)]
        result=subprocess.run(cmd+["worker"])
        assert result.returncode==74, result.returncode
        subprocess.run(cmd+["recover"],check=True)
        return

    with TestClient(create_app(root/"runs")) as client:
        if sys.argv[2]=="worker":
            original=_RunChannel.publish
            def interrupt(channel, event):
                original(channel,event)
                if event.event_type=="candidate_published":
                    atomic(root/"process.json",encode(dict(run=event.run_id,pid=os.getpid())))
                    os._exit(74)
            _RunChannel.publish=interrupt
            item=next(i for i in client.get("/api/v1/repositories").json()["items"] if i["key"]=="discount")
            response=client.post("/api/v1/repositories",json=dict(key=item["key"],issue=item["issue"]))
            assert response.status_code==201,response.text
            for _ in range(240):
                time.sleep(1)
                if not client.app.state.run_manager.active_count:
                    raise RuntimeError("No candidate was published")
            raise RuntimeError("No crash point reached")

        before=json.loads((root/"process.json").read_bytes())
        run=root/"runs"/before["run"]
        url="/api/v1/runs/"+run.name
        assert client.get(url).json()["meta"]["run_status"]=="interrupted"
        pointer=run/"workspace"/"candidate.json"
        baseline=digest(pointer.read_bytes())
        response=client.post(url+"/resume",json={})
        assert response.status_code==200,response.text[:400]
        assert response.json()["meta"]["run_status"]=="completed"
        assert baseline==digest(pointer.read_bytes())
        assert client.get(url+"/repository").json()["verified"]
        assert client.post(url+"/resume",json={}).status_code==400
        events=[json.loads(s) for s in (run/"events.jsonl").read_bytes().splitlines()]
        count=sum(e["event_type"]=="tool_call_completed" for e in events)
        assert response.json()["meta"]["total_tool_calls"]==count
        assert sum(e["event_type"]=="repair_attempt" for e in events)==1
        assert sum(e["event_type"]=="candidate_published" for e in events)==1
        assert any(e["event_type"]=="journal_reconciled_verified" for e in events)
        summary=dict(before=before,after=os.getpid(),exit_code=74,manifest=baseline,mode="live qwen2.5:7b",
                     status="completed",publications=1,model_responses=1,duplicate_refused=True,tools=count)
        atomic(root/"result.json",encode(summary))
        print(encode(summary))


if __name__=="__main__":
    main()
