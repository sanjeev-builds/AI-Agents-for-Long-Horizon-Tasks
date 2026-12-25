"""Host-specific, one-off offline packaging. Only four identified runtime layers are retained."""
import subprocess as sp, io, tarfile, hashlib, json, gzip, importlib.metadata as md, pathlib, contextlib
base = ["f2ec4de84f559f5c7be4233b589cdbdbb5507807e05621b77320edd55a1f2a0f",
        "1d1e59fb358647027ab521a60f44f87f158376fd9477b6542ef8e88992301dd1",
        "99ab40bce873c6bc2ef49d1441dcbd1752681c34a02f4655fb3f68f8f2b34523",
        "fc95983f78e7d6f0a6a727cef3214722721b65d6d2710fc433fc381cac671ec2"]
tag = "aaflht-runner:offline-311"
if sp.run(["docker","image","inspect",tag],capture_output=True).returncode==0:
    raise SystemExit("Local tag exists. Refusing replacement.")
@contextlib.contextmanager
def cached():
    with sp.Popen(["docker","image","save","dae9b4c6e2d5"],stdout=sp.PIPE) as p:
        with tarfile.open(fileobj=p.stdout,mode="r|") as stream:
            yield stream
        if p.wait()!=0: raise RuntimeError("Cache read failed")
with cached() as stream:
    for info in stream:
        if info.name=="manifest.json":
            names=json.load(stream.extractfile(info))[0]["Layers"][:4]
assert len(names)==4
def add(tar, name, data):
    item=tarfile.TarInfo(name)
    item.size=len(data)
    tar.addfile(item,io.BytesIO(data))
def sha(data):
    return hashlib.sha256(data).hexdigest()
def js(data):
    return json.dumps(data).encode()
buf=io.BytesIO()
with tarfile.open(fileobj=buf,mode="w") as tar:
    for pkg in ["pytest","pluggy","pygments","iniconfig","packaging"]:
        dist=md.distribution(pkg)
        print(pkg,dist.version)
        for f in dist.files:
            if ".." in f.parts or f.is_absolute() or f.suffix not in [".py",".txt"] and f.name!="METADATA": continue
            add(tar,"usr/local/lib/python3.11/site-packages/"+f.as_posix(),f.read_binary())
extra=buf.getvalue()
layers=[*base,sha(extra)]
config=js(dict(architecture="amd64",os="linux",rootfs=dict(type="layers",diff_ids=["sha256:"+h for h in layers]),
               config=dict(Env=["PATH=/usr/local/bin:/usr/bin:/bin","LANG=C.UTF-8"],Cmd=["python3"])))
out=io.BytesIO()
with tarfile.open(fileobj=out,mode="w") as tar:
    found=set()
    with cached() as stream:
        for entry in stream:
            if entry.name in names:
                raw=stream.extractfile(entry).read()
                if raw.startswith(b"\x1f\x8b"): raw=gzip.decompress(raw)
                h=sha(raw)
                if h!=base[names.index(entry.name)]: raise ValueError("Runtime layer identity mismatch")
                add(tar,h+"/layer.tar",raw)
                found.add(h)
    assert found==set(base)
    add(tar,sha(extra)+"/layer.tar",extra)
    add(tar,sha(config)+".json",config)
    add(tar,"manifest.json",js([dict(Config=sha(config)+".json",RepoTags=[tag],Layers=[h+"/layer.tar" for h in layers])]))
sp.run(["docker","load"],input=out.getvalue(),check=True)
sp.run(["docker","run","--rm","--pull=never","--network=none","--cap-drop=ALL","--read-only","--user","65534:65534","--memory=256m","--cpus=1","--pids-limit=48","--security-opt=no-new-privileges","--tmpfs","/tmp:size=16m",tag,"python","-IB","-c","import sys,pytest; print(sys.version,pytest.__version__)"],check=True)
