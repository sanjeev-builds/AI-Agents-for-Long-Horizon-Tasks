"""Static repository tools. Never import or execute the target on the host."""
from __future__ import annotations

import ast
import difflib
import hashlib
import json
import os
import re
import stat
import uuid
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

IGNORE = {"node_modules", "venv", "env", "__pycache__", "dist", "build", "site-packages", "vendor"}
CONFIG = {"pyproject.toml", "setup.cfg", "pytest.ini", "requirements.txt"}
SECRET = re.compile(r"(?i)private key-----|(?:password|api[_-]?key|access[_-]?token|secret)\s*[:=]\s*['\"][^'\"]{4,}|(?:ghp_|sk-|AKIA)[\w-]{16,}")


def digest(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def atomic(path, data):
    temp = path.with_name(uuid.uuid4().hex + ".tmp")
    with temp.open("xb") as stream:
        stream.write(data.encode())
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)


def safe_name(name):
    if not re.fullmatch(r"[A-Za-z0-9_][\w.-]{0,95}", name) or name.endswith(".") or Path(name).is_reserved():
        raise ValueError("Unsafe repository path")


def guard(path):
    meta = path.lstat()
    if stat.S_ISLNK(meta.st_mode) or getattr(meta, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError("Links and junctions are forbidden")
    if not stat.S_ISDIR(meta.st_mode) and (not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1):
        raise ValueError("Special file or hard link")
    return meta


def is_test(name):
    p = Path(name)
    return p.name.startswith("test_") or p.name.endswith("_test.py")


def editable(name):
    return (name.endswith(".py") and not is_test(name) and
            not set(name.lower().split("/")) & {"tests", "test", "conftest.py", "setup.py", "__init__.py"})


def scan(root: Path, *, strict=False):
    """Strict mode rejects extra files even if ingestion would have excluded them."""
    root = root.absolute()
    if str(root).startswith(("\\\\", "//")) or ".." in root.parts:
        raise ValueError("Use a local repository")
    for part in reversed([root, *root.parents]):
        guard(part)
    files, seen = {}, set()
    count = size = 0

    def visit(folder, depth):
        nonlocal count, size
        if depth > 10:
            raise ValueError("Directory depth budget")
        for p in folder.iterdir():
            count += 1
            if count > 2000:
                raise ValueError("Entry budget")
            info = guard(p)
            name = p.name.lower()
            folder_entry = stat.S_ISDIR(info.st_mode)
            if (name.startswith(".") or name in IGNORE or
                    re.search("secret|credential|private_key|^settings[.]py|^local_config", name)
                    or (not folder_entry and not name.endswith(".py") and name not in CONFIG)):
                if strict:
                    raise ValueError("Unexpected entry in snapshot")
                continue
            safe_name(p.name)
            if folder_entry:
                visit(p, depth + 1)
                continue
            key = p.relative_to(root).as_posix()
            if key.casefold() in seen or len(key) > 180:
                raise ValueError("Ambiguous path")
            seen.add(key.casefold())
            if info.st_size > 65536 or len(files) >= 250:
                raise ValueError("File budget")
            with p.open("rb") as stream:
                raw = stream.read(65537)
                if not os.path.samestat(info, os.fstat(stream.fileno())):
                    raise ValueError("File changed during import")
            size += len(raw)
            if size > 2_000_000 or len(raw) > 65536 or b"\0" in raw:
                raise ValueError("Source size or encoding")
            text = raw.decode("utf-8")
            if SECRET.search(text):
                raise ValueError("Possible credential in source")
            files[key] = text
    visit(root, 0)
    if not any(editable(k) for k in files):
        raise ValueError("No supported Python source")
    return dict(sorted(files.items()))


def manifest(files):
    return {k: digest(v) for k, v in files.items()}


class Index:
    def __init__(self, files):
        self.files = files
        modules = {k[:-3].replace("/", ".").removesuffix(".__init__"): k for k in files if k.endswith(".py")}
        self.graph = {}
        for module, path in modules.items():
            tree = ast.parse(files[path], filename=path)
            imports, definitions, refs = set(), {}, set()
            for node in ast.walk(tree):
                if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                    definitions[node.name] = node.lineno
                elif isinstance(node, ast.Name):
                    refs.add(node.id)
                elif isinstance(node, ast.Import):
                    imports.update(a.name for a in node.names)
                elif isinstance(node, ast.ImportFrom):
                    prefix = module.split(".")
                    if not path.endswith("__init__.py"):
                        prefix.pop()
                    base = prefix[:len(prefix)+1-node.level] if node.level else []
                    if node.module:
                        base.append(node.module)
                    imports.add(".".join(base))
                    imports.update(".".join([*base, a.name]) for a in node.names)
            self.graph[path] = dict(module=module, definitions=definitions, references=sorted(refs)[:128],
                                    imports=sorted(imports), dependencies=sorted({modules[i] for i in imports if i in modules}),
                                    test=is_test(path))

    def search(self, term, filenames=False):
        if not 1 <= len(term) <= 120:
            raise ValueError("Bad search length")
        hits = []
        for k, text in self.files.items():
            for i, line in enumerate([k] if filenames else text.splitlines(), 1):
                if term.casefold() in line.casefold():
                    hits.append((k, i, line[:200]))
                    if len(hits) == 40:
                        return hits
        return hits

    def read(self, path, start=1, end=80):
        if path not in self.files or not 1 <= start <= end < start + 100:
            raise ValueError("Invalid source range")
        return "\n".join(self.files[path].splitlines()[start-1:end])[:3500]

    def rank(self, issue):
        terms = set(re.findall(r"[a-z]{3,}", issue.lower())) - {"the", "and", "for", "from", "should", "with", "when"}
        def score(k):
            info = self.graph[k]
            return sum(5*(w in k.lower()) + 3*any(w in n.lower() for n in info["definitions"])
                       + (w in self.files[k].lower()) for w in terms)
        ranked = sorted(self.graph, key=lambda k: (-score(k), k))
        root = next((k for k in ranked if editable(k)), None)
        tests = [k for k in ranked if is_test(k)]
        tests.sort(key=lambda k: root not in self.graph[k]["dependencies"])
        return ranked, tests


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path: str
    old: str = Field(min_length=1, max_length=4096)
    new: str = Field(max_length=4096)


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    edits: list[Edit] = Field(min_length=1, max_length=8)


def preview(base, candidate):
    if set(base) != set(candidate):
        raise ValueError("Changed file inventory")
    def terminated(line):
        return line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
    diff = "".join(terminated(line) for k in sorted(base) if base[k] != candidate[k]
                   for line in difflib.unified_diff(base[k].splitlines(True), candidate[k].splitlines(True),
                                                    "a/"+k, "b/"+k))
    if not diff or len(diff.encode()) > 32768:
        raise ValueError("Empty or oversized patch")
    return diff


class Repository:
    """Immutable generations. A single atomic pointer publishes a complete change."""
    def __init__(self, root):
        self.root = Path(root)

    def publish(self, files):
        generation = uuid.uuid4().hex
        tree = self.root / generation
        tree.mkdir()
        for k, v in files.items():
            for name in k.split("/"):
                safe_name(name)
            f = tree / k
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(v.encode())
        if scan(tree, strict=True) != files:
            raise ValueError("Snapshot changed")
        return dict(tree=generation, hashes=manifest(files))

    def ingest(self, source):
        if self.root.resolve().is_relative_to(Path(source).resolve()):
            raise ValueError("Workspace must be outside source")
        files = scan(Path(source))
        Index(files)
        self.root.mkdir(parents=True, exist_ok=False)
        atomic(self.root / "baseline.json", encode(self.publish(files)))
        return files

    def load(self, baseline=False):
        path = self.root / ("baseline.json" if baseline else "candidate.json")
        guard(path)
        meta = json.loads(path.read_bytes())
        if not re.fullmatch("[a-f0-9]{32}", meta["tree"]):
            raise ValueError("Invalid generation")
        tree = self.root / meta["tree"]
        files = scan(tree, strict=True)
        if manifest(files) != meta["hashes"]:
            raise ValueError("Snapshot digest mismatch")
        return tree, files

    def apply(self, proposal, allowed, pinned):
        _, base = self.load(True)
        if manifest(base) != pinned:
            raise ValueError("Baseline digest mismatch")
        candidate = dict(base)
        for edit in proposal.edits:
            k = edit.path
            if k not in base or k not in allowed or not editable(k):
                raise ValueError("Write denied outside authorized scope")
            if candidate[k].count(edit.old) != 1 or edit.old == edit.new:
                raise ValueError("Edit needs a unique, changed source match")
            candidate[k] = candidate[k].replace(edit.old, edit.new)
            ast.parse(candidate[k])
        diff = preview(base, candidate)
        record = dict(**self.publish(candidate), patch=digest(diff), baseline=digest(encode(pinned)),
                      changed=[k for k in candidate if candidate[k] != base[k]])
        atomic(self.root / "candidate.json", encode(record))
        return diff

    def validate(self, contract):
        if self.root.resolve() != Path(contract.workspace_root).resolve():
            raise ValueError("Wrong workspace")
        if digest((self.root / "baseline.json").read_bytes()) != contract.source_sha256:
            raise ValueError("Baseline digest mismatch")
        _, base = self.load(True)
        tree, files = self.load()
        diff = preview(base, files)
        record = json.loads((self.root / "candidate.json").read_bytes())
        changed = [k for k in files if files[k] != base[k]]
        if (record["patch"] != digest(diff) or record["changed"] != changed or
                record["baseline"] != digest(encode(manifest(base))) or
                any(k not in contract.allowed or not editable(k) for k in changed)):
            raise ValueError("Protected file or patch mismatch")
        for k in changed:
            ast.parse(files[k])
        return tree, files, diff
