import pathlib,uuid,pytest
@pytest.fixture
def tmp_path():
    p=pathlib.Path('audit-diagnostics-20261112') / uuid.uuid4().hex
    p.mkdir(mode=0o777)
    return p.resolve()
