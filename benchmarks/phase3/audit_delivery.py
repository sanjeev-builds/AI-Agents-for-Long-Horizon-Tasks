"""Post-hoc evaluation of stored deliveries. No planner, executor, or state transitions."""
import json
from pathlib import Path
import sys
from cases import CASES
from aaflht.repository import Repository, digest, encode, manifest, preview
from aaflht.sandbox import ExecutionSandbox
from aaflht.schemas import RepositoryContract
from aaflht.maintenance import Oracle, runner_id, diagnosis
from recalculate import verify


def audit(folder, oracle, expected_source):
    c = RepositoryContract.model_validate(json.loads((folder/"task_state.json").read_bytes())["acceptance_contract"])
    assert c.image == runner_id()
    assert c.suite == digest(encode(oracle.model_dump()))
    repo = Repository(folder/"workspace")
    assert c.workspace_root == str(repo.root.resolve())
    _, base = repo.load(True)
    assert manifest(base) == expected_source
    tree, files, diff = repo.validate(c)
    assert diff.encode() == (folder/"verified.patch").read_bytes()
    image = ExecutionSandbox(docker_image=c.image,timeout_seconds=25)
    result = dict(id=folder.name, image=c.image, patch=digest(diff), snapshot=digest(encode(manifest(files))))
    for phase in ("target","regression"):
        res = image.repository_check(tree,phase,target=c.target)
        result[phase] = dict(exit_code=res.exit_code, summary=diagnosis(res),seconds=res.duration_seconds)
    private = image.repository_check(tree,"private",inputs=[oracle.module,oracle.function,[a for a,_ in oracle.cases]])
    result["private"] = (private.succeeded and not private.truncated_output and
                         encode(json.loads(private.stdout))==encode([b for _,b in oracle.cases]))
    result["accepted"] = (result["private"] and result["target"]["summary"]=="pass" and
                          result["regression"]["summary"]=="pass" and repo.validate(c)==(tree,files,diff))
    return result


if __name__ == "__main__":
    from aaflht.repository import scan
    root = Path(sys.argv[1])
    with Path(sys.argv[2]).open("x",encoding="utf8") as out:
        for group in ["live","comparison","full-replay","loop"]:
            for row in verify(root/group):
                if not row["verified"] or (group=="comparison" and row["configuration"]=="C"):
                    continue
                case=next(c for c in CASES if c[0]==row["case"])
                oracle=Oracle(module="service",function="submit",cases=case[-1])
                r=audit(root/group/row["id"],oracle,manifest(scan(root/group/("input-"+row["id"]))))
                print(encode(r),file=out,flush=True)
                print(r["id"],r["accepted"],flush=True)
        held=root/"heldout"
        r=audit(held/"transfer",Oracle.model_validate_json((held/"acceptance.json").read_bytes()),
                manifest(scan(held/"returns")))
        print(encode(r),file=out,flush=True)
        print(r["id"],r["accepted"],flush=True)
