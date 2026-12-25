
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
    assert 'CapEff:\t0000000000000000' in pathlib.Path('/proc/self/status').read_text()
