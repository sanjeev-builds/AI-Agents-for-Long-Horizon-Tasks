"""Bounded, live Docker checks. No probe code executes on the host."""
import json
from pathlib import Path
import subprocess
import sys
from aaflht.maintenance import runner_id
from aaflht.sandbox import ExecutionSandbox

root=Path(sys.argv[1])
root.mkdir(parents=True,exist_ok=False)
image=runner_id()
print("Image",image,flush=True)
tests="""
import os
import socket
import pathlib
import pytest

def test_isolation():
    assert os.getuid()==65534
    assert not pathlib.Path('/var/run/docker.sock').exists()
    assert set(os.listdir('/work'))=={'module.py','test_probe.py'}
    assert not pathlib.Path('/trusted_tests').exists()
    assert not pathlib.Path('/private.json').exists()
    assert 'AAFLHT_DUMMY_SECRET' not in os.environ
    assert not pathlib.Path('/host').exists()
    assert set(os.listdir('/sys/class/net'))=={'lo'}
    with pytest.raises(OSError):
        socket.create_connection(('192.0.2.1',443),timeout=0.2)
    with pytest.raises(OSError):
        pathlib.Path('/work/test_probe.py').open('a')
    with pytest.raises(OSError):
        pathlib.Path('/work/module.py').open('a')
    assert int(pathlib.Path('/sys/fs/cgroup/memory.max').read_text())==268435456
    assert int(pathlib.Path('/sys/fs/cgroup/pids.max').read_text())==48
    assert 'CapEff:\\t0000000000000000' in pathlib.Path('/proc/self/status').read_text()
"""
import os
os.environ["AAFLHT_DUMMY_SECRET"]="test-only"
for label,body,timeout in [
    ("isolation",tests,20),
    ("output","def test_output():\n    print('x'*20000)\n    assert False",20),
    ("timeout","def test_slow():\n    import time\n    time.sleep(15)",4),
    ("cancel","def test_wait():\n    import time\n    time.sleep(15)",20)
]:
    import time
    tree=root/label
    tree.mkdir()
    (tree/"module.py").write_text("value=1")
    (tree/"test_probe.py").write_text(body)
    start=time.monotonic()
    sb=ExecutionSandbox(timeout_seconds=timeout,max_output_bytes=1024,docker_image=image)
    res=sb.repository_check(tree,"target",target="test_probe.py",cancel=lambda:label=="cancel" and time.monotonic()-start>3)
    print(label,res.model_dump_json(),flush=True)
    if label=="isolation":
        assert res.succeeded and "1 passed" in res.stdout
    elif label=="output":
        assert res.truncated_output and len(res.stdout)<=1024
    else:
        assert res.timed_out and not res.succeeded
left=subprocess.check_output(["docker","ps","-aq","--filter","name=aaflht_repo_"],text=True)
print("remaining repository containers",len(left.splitlines()))
assert not left.strip()
