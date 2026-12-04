from pathlib import Path
import shutil
import uuid
import pytest


@pytest.fixture
def tmp_path():
    base = Path("artifacts/pytest_tmp")
    base.mkdir(parents=True, exist_ok=True)
    p = base / uuid.uuid4().hex
    p.mkdir(mode=0o777)
    try:
        yield p.resolve()
    finally:
        shutil.rmtree(p, ignore_errors=True)
