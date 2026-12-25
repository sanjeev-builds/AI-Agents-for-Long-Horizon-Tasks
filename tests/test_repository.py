import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from aaflht.memory import ContextBuilder
from aaflht.repository import Index, Repository, digest, manifest, scan, Proposal


def sample(tmp_path):
    src = tmp_path / "source"
    src.mkdir()
    (src / "price.py").write_bytes(b"from rates import factor\ndef discount(n): return n + factor\n")
    (src / "rates.py").write_bytes(b"factor = 3\n")
    (src / "unrelated.py").write_text("unrelated = True")
    (src / "test_price.py").write_text("from price import discount\nassert discount(5)==2")
    (src / ".env").write_text("private")
    (src / ".git").mkdir()
    (src / ".git" / "config").write_text("never read")
    repo = Repository(tmp_path / "ws")
    return src, repo, repo.ingest(src)


def test_index(tmp_path):
    _, _, files = sample(tmp_path)
    assert len(files) == 4
    idx = Index(files)
    assert idx.graph["price.py"]["dependencies"] == ["rates.py"]
    assert idx.graph["price.py"]["definitions"]["discount"] == 2
    assert idx.rank("discount price")[0][0] == "price.py"
    assert idx.rank("discount price")[1] == ["test_price.py"]
    assert idx.search("factor")[0][0] == "price.py"
    assert idx.search("rates", True)[0][0] == "rates.py"
    assert idx.read("price.py", 2, 2).startswith("def discount")
    with pytest.raises(ValueError):
        idx.read("../.env")
    result = ContextBuilder(max_chars=1000).repository_context(
        idx, "discount price", ("price.py",), "test_price.py", "", "", [])
    assert len(result) <= 1000 and "unrelated" not in result and "price.py" in result


def test_atomic_generation(tmp_path, monkeypatch):
    src, repo, files = sample(tmp_path)
    changes = Proposal(edits=[dict(path="price.py", old="+ factor", new="- factor"),
                              dict(path="rates.py", old="3", new="4")])
    allowed = ("price.py", "rates.py")
    with pytest.raises(ValueError):
        repo.apply(changes, allowed, {})
    with pytest.raises(ValueError):
        repo.apply(changes, allowed[:1], manifest(files))
    assert not (repo.root / "candidate.json").exists()
    diff = repo.apply(changes, allowed, manifest(files))
    assert "a/price.py" in diff and "b/rates.py" in diff
    assert scan(src) == files == repo.load(True)[1]
    contract = SimpleNamespace(workspace_root=repo.root, allowed=allowed,
                               source_sha256=digest((repo.root / "baseline.json").read_bytes()))
    tree, candidate, _ = repo.validate(contract)
    monkeypatch.setattr(os, "replace", lambda *_: (_ for _ in ()).throw(OSError()))
    with pytest.raises(OSError):
        repo.apply(changes, allowed, manifest(files))
    assert repo.load()[0] == tree
    (tree / "rates.py").write_text("factor = 0")
    with pytest.raises(ValueError):
        repo.validate(contract)


@pytest.mark.parametrize("name", ["../price.py", "C:/price.py", "test_price.py", ".env", "price.py:evil"])
def test_denied(tmp_path, name):
    _, repo, files = sample(tmp_path)
    with pytest.raises(ValueError, match="denied"):
        repo.apply(Proposal(edits=[dict(path=name, old="price", new="x")]), [name], manifest(files))


def test_credentials_and_budgets(tmp_path):
    src, _, _ = sample(tmp_path)
    (src / "bad.py").write_text("API_KEY = 'sample_secret'")
    with pytest.raises(ValueError, match="credential"):
        scan(src)
    (src / "bad.py").write_text("a"*65537)
    with pytest.raises(ValueError, match="budget"):
        scan(src)


def test_hard_link(tmp_path):
    src, _, _ = sample(tmp_path)
    os.link(src / "price.py", src / "other.py")
    with pytest.raises(ValueError, match="link"):
        scan(src)
