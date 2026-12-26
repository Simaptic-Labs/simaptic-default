"""Run release.yml's and bump.yml's shell steps against local git repos and a
fake ``gh``.

Each test extracts one step's ``run:`` block and executes it the way a hosted
runner does (``bash -e``), with ``gh`` replaced by a stub that serves and
updates a JSON state file.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github/workflows"
REPO = "Simaptic-Labs/simaptic-default"

pytestmark = pytest.mark.skipif(
    not (shutil.which("bash") and shutil.which("git") and shutil.which("jq")),
    reason="needs bash, git and jq",
)

FAKE_GH = """\
import hashlib, json, os, subprocess, sys

state_path = os.environ["GH_STATE"]
state = json.load(open(state_path))
args = sys.argv[1:]
with open(os.environ["GH_LOG"], "a") as log:
    log.write(json.dumps(args) + "\\n")

def emit(data):
    if "--jq" in args:
        flt = args[args.index("--jq") + 1]
        subprocess.run(["jq", "-r", flt], input=json.dumps(data), text=True, check=True)
    else:
        print(json.dumps(data))

def asset(path):
    name = os.path.basename(path)
    digest = "sha256:" + hashlib.sha256(open(path, "rb").read()).hexdigest()
    return {"name": name, "digest": digest, "url": f"https://api.github.com/x/{name}"}

if args[0] == "api":
    path = next(a for a in args[1:] if not a.startswith("-") and "/" in a)
    if path.endswith("/releases"):
        state["lists"] = state.get("lists", 0) + 1
        if state["lists"] >= state.get("fail_list_from", 10**6):
            json.dump(state, open(state_path, "w"))
            sys.exit("fake gh: HTTP 502")
        emit(state["releases"])
    elif "/git/matching-refs/tags/" in path:
        emit(state.get("refs", []))
    else:
        sys.exit(f"fake gh: unexpected api path {path}")
elif args[:2] == ["pr", "list"]:
    def option(name, default):
        return args[args.index(name) + 1] if name in args else default
    head, want = option("--head", None), option("--state", "open")
    emit([
        pr for pr in state.get("prs", [])
        if head in (None, pr["headRefName"]) and want in ("all", pr["state"].lower())
    ])
elif args[:2] in (["pr", "create"], ["pr", "edit"], ["pr", "close"], ["label", "create"]):
    pass
elif args[:2] == ["release", "edit"]:
    tag = args[2]
    if "--draft=false" in args and state.get("publish_works", True):
        for r in state["releases"]:
            if r["tag_name"] == tag:
                r["draft"] = False
elif args[:2] == ["release", "upload"]:
    tag, path = args[2], args[3]
    for r in state["releases"]:
        if r["tag_name"] == tag:
            r["assets"].append(asset(path))
elif args[:2] == ["release", "create"]:
    tag = args[2]
    assets = [asset(a) for a in args[3:] if a.startswith("dist/")]
    state["releases"].append({"tag_name": tag, "draft": False, "assets": assets})
else:
    sys.exit(f"fake gh: unexpected args {args}")
json.dump(state, open(state_path, "w"))
"""


def _step(name: str, workflow: str, job: str) -> str:
    jobs = yaml.safe_load((WORKFLOWS / workflow).read_text())["jobs"]
    for step in jobs[job]["steps"]:
        if step.get("name") == name:
            return step["run"]
    raise AssertionError(f"no step {name!r} in {workflow} job {job}")


def _run(
    tmp_path: Path,
    step: str,
    env: dict,
    state: dict,
    workflow: str = "release.yml",
    job: str = "package",
):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    gh = bin_dir / "gh"
    gh.write_text(f"#!{sys.executable}\n" + FAKE_GH)
    gh.chmod(0o755)
    python = bin_dir / "python"  # not a symlink: that would lose a virtualenv
    python.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    python.chmod(0o755)
    (tmp_path / "state.json").write_text(json.dumps(state))
    script = tmp_path / "step.sh"
    script.write_text(_step(step, workflow, job))
    output = tmp_path / "github_output"
    output.write_text("")
    full_env = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "GH_STATE": str(tmp_path / "state.json"),
        "GH_LOG": str(tmp_path / "gh.log"),
        "GITHUB_OUTPUT": str(output),
        "REPO": REPO,
        "GH_TOKEN": "t",
        **env,
    }
    proc = subprocess.run(
        ["bash", "-e", str(script)],
        cwd=tmp_path,
        env=full_env,
        capture_output=True,
        text=True,
    )
    outputs = dict(
        line.split("=", 1) for line in output.read_text().splitlines() if "=" in line
    )
    calls = (
        [json.loads(line) for line in (tmp_path / "gh.log").read_text().splitlines()]
        if (tmp_path / "gh.log").exists()
        else []
    )
    return proc, outputs, json.loads((tmp_path / "state.json").read_text()), calls


# --- Tag the release commit -------------------------------------------------


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        check=True,
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@t",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@t",
        },
    ).stdout.strip()


def _plugin(version: str, pin: str) -> str:
    return yaml.safe_dump(
        {
            "name": "simaptic-default",
            "version": version,
            "dependencies": [{"name": "csharp-core", "version": f"=={pin}"}],
        }
    )


def _tag_setup(tmp_path: Path, version: str, change: str | None):
    """A repo whose tag ``v<version>`` is at commit 1; HEAD is commit 2 if
    ``change`` names what commit 2 edits (``pins`` or ``readme``)."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    (repo / "pack").mkdir()
    (repo / "pack/plugin.yaml").write_text(_plugin(version, "1.1.1"))
    (repo / "ci").mkdir()
    # The resume path re-runs pins.py on the tagged commit; its own tests
    # cover it, so a stand-in that passes is enough here.
    (repo / "ci/pins.py").write_text("")
    (repo / "README.md").write_text("one\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "one")
    tagged = _git(repo, "rev-parse", "HEAD")
    _git(repo, "remote", "add", "origin", str(origin))
    _git(repo, "push", "-q", "origin", "main")
    if change == "pins":
        (repo / "pack/plugin.yaml").write_text(_plugin(version, "1.2.0"))
    elif change == "readme":
        (repo / "README.md").write_text("two\n")
    if change:
        _git(repo, "commit", "-qam", "two")
    refs = [
        {"ref": f"refs/tags/v{version}", "object": {"type": "commit", "sha": tagged}}
    ]
    return tagged, _git(repo, "rev-parse", "HEAD"), refs


def test_resume_at_tag_releases_tagged_commit_when_pack_unchanged(tmp_path):
    tagged, head, refs = _tag_setup(tmp_path, "2.0.0", "readme")
    assert tagged != head
    proc, out, _, _ = _run(
        tmp_path, "Tag the release commit", {}, {"releases": [], "refs": refs}
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert out == {"version": "2.0.0", "commit": tagged}


def test_resume_at_tag_refuses_when_pack_changed_at_same_version(tmp_path):
    _, _, refs = _tag_setup(tmp_path, "2.0.0", "pins")
    proc, out, _, _ = _run(
        tmp_path, "Tag the release commit", {}, {"releases": [], "refs": refs}
    )
    assert proc.returncode != 0
    assert "pack/ changed between v2.0.0" in proc.stdout
    assert "commit" not in out


def test_tag_step_refuses_a_version_that_is_not_xyz(tmp_path):
    _tag_setup(tmp_path, "2.0", None)
    proc, _, _, calls = _run(
        tmp_path, "Tag the release commit", {}, {"releases": [], "refs": []}
    )
    assert proc.returncode != 0
    assert "is not X.Y.Z" in proc.stdout
    assert calls == []  # refused before any API call or tag push


# --- Create the release or verify its assets ---------------------------------

ARCHIVE = "simaptic_default-2.0.0.tar.gz"


def _dist(tmp_path: Path) -> dict:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / ARCHIVE).write_bytes(b"archive")
    digest = hashlib.sha256(b"archive").hexdigest()
    (dist / f"{ARCHIVE}.sha256").write_text(f"{digest}  {ARCHIVE}\n")
    return {
        name: "sha256:" + hashlib.sha256((dist / name).read_bytes()).hexdigest()
        for name in (ARCHIVE, f"{ARCHIVE}.sha256")
    }


def _release(draft: bool, digests: dict) -> dict:
    return {
        "tag_name": "v2.0.0",
        "draft": draft,
        "assets": [
            {"name": n, "digest": d, "url": f"https://api.github.com/x/{n}"}
            for n, d in digests.items()
        ],
    }


RELEASE_STEP = "Create the release or verify its assets"
RELEASE_ENV = {"VERSION": "2.0.0", "ARCHIVE": ARCHIVE}


def test_complete_draft_release_is_published(tmp_path):
    digests = _dist(tmp_path)
    proc, out, state, calls = _run(
        tmp_path,
        RELEASE_STEP,
        RELEASE_ENV,
        {"releases": [_release(True, digests)]},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert ["release", "edit", "v2.0.0", "--repo", REPO, "--draft=false"] in calls
    assert state["releases"][0]["draft"] is False
    assert out == {"asset-url": f"https://api.github.com/x/{ARCHIVE}"}


def test_draft_that_stays_draft_is_refused(tmp_path):
    digests = _dist(tmp_path)
    proc, out, _, _ = _run(
        tmp_path,
        RELEASE_STEP,
        RELEASE_ENV,
        {"releases": [_release(True, digests)], "publish_works": False},
    )
    assert proc.returncode != 0
    assert "release v2.0.0 is not published" in proc.stdout
    assert out == {}


def test_published_release_with_equal_assets_is_left_alone(tmp_path):
    digests = _dist(tmp_path)
    proc, out, _, calls = _run(
        tmp_path,
        RELEASE_STEP,
        RELEASE_ENV,
        {"releases": [_release(False, digests)]},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert [c for c in calls if c[0] == "release"] == []
    assert out == {"asset-url": f"https://api.github.com/x/{ARCHIVE}"}


def test_missing_release_is_created(tmp_path):
    _dist(tmp_path)
    proc, out, state, _ = _run(
        tmp_path,
        RELEASE_STEP,
        RELEASE_ENV,
        {"releases": []},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert [a["name"] for a in state["releases"][0]["assets"]] == [
        ARCHIVE,
        f"{ARCHIVE}.sha256",
    ]
    assert out == {"asset-url": f"https://api.github.com/x/{ARCHIVE}"}


def test_release_relisting_failure_is_reported_as_such(tmp_path):
    digests = _dist(tmp_path)
    proc, out, _, _ = _run(
        tmp_path,
        RELEASE_STEP,
        RELEASE_ENV,
        {"releases": [_release(False, digests)], "fail_list_from": 2},
    )
    assert proc.returncode != 0
    log = proc.stdout + proc.stderr
    assert "GET repos/Simaptic-Labs/simaptic-default/releases failed" in log
    assert "not found on the release" not in log
    assert out == {}


# --- both workflows -----------------------------------------------------------


PACK_CI, REGISTRY = "Simaptic-Labs/simaptic-pack-ci", "Simaptic-Labs/simaptic-plugin-registry"


@pytest.mark.parametrize(
    ("name", "repository", "ref"),
    [
        ("bump.yml", PACK_CI, "v1"),
        ("release.yml", PACK_CI, "v1"),
        ("bump.yml", REGISTRY, "1.x"),
        ("ci.yml", REGISTRY, "1.x"),
        ("release.yml", REGISTRY, "1.x"),
    ],
)
def test_other_repositories_are_checked_out_at_one_ref(name, repository, ref):
    workflow = yaml.safe_load((WORKFLOWS / name).read_text())
    names = {repository} | {
        "${{ env.%s }}" % key
        for key, value in workflow.get("env", {}).items()
        if value == repository
    }
    refs = [
        step["with"].get("ref")
        for job in workflow["jobs"].values()
        for step in job["steps"]
        if step.get("with", {}).get("repository") in names
    ]
    assert refs and set(refs) == {ref}


# --- release.yml: open the registry PR ------------------------------------------


def test_a_release_opens_its_pr_on_the_1x_registry(tmp_path):
    origin, registry = tmp_path / "registry.git", tmp_path / "registry"
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "1.x", str(registry)], check=True)
    (registry / "registry.yaml").write_text("plugins: []\n")
    _git(registry, "add", "-A")
    _git(registry, "commit", "-qm", "registry")
    _git(registry, "remote", "add", "origin", str(origin))
    publish = tmp_path / "ci/ci/publish_entry.py"
    publish.parent.mkdir(parents=True)
    publish.write_text('open("registry/registry.yaml", "a").write("# entry\\n")\n')
    proc, _, _, calls = _run(
        tmp_path,
        "Add the registry entry and open a PR on 1.x",
        {"REGISTRY_REPO": REGISTRY, "VERSION": "1.0.0", "ASSET_URL": "u", "SHA256": "s"},
        {},
        job="publish",
    )
    assert proc.returncode == 0, proc.stderr
    assert [call[:2] for call in calls] == [["pr", "list"], ["pr", "create"]]
    for call in calls:
        assert call[call.index("--repo") + 1] == REGISTRY
        assert call[call.index("--base") + 1] == "1.x"
    assert _git(origin, "branch", "--format=%(refname:short)") == "pack/simaptic-default-1.0.0"


# --- bump.yml: Open, refresh or close the routine bump PR ----------------------

ROUTINE = "bot/routine-bump"


def _pr(number: int, head: str, state: str, fork: bool = False) -> dict:
    return {
        "number": number,
        "headRefName": head,
        "state": state,
        "isCrossRepository": fork,
    }


def _fresh_main(tmp_path: Path, day: int) -> tuple[Path, Path, dict]:
    """A new clone of main, as each run gets, and the clock of that run."""
    origin, repo = tmp_path / "origin.git", tmp_path / "repo"
    if not origin.exists():
        _tag_setup(tmp_path, "1.0.0", None)
        (repo / "CHANGELOG.md").write_text("# Changelog\n")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", "changelog")
        _git(repo, "push", "-q", "origin", "main")
    shutil.rmtree(repo)
    _git(tmp_path, "clone", "-q", "-b", "main", str(origin), str(repo))
    (tmp_path / "gh.log").unlink(missing_ok=True)
    now = f"2030-01-{day:02}T00:00:00Z"
    return origin, repo, {"GIT_AUTHOR_DATE": now, "GIT_COMMITTER_DATE": now}


def _routine(tmp_path: Path, version: str, prs: list, day: int = 1):
    """Run the step with the bump to ``version`` applied ("": nothing to bump)."""
    origin, repo, clock = _fresh_main(tmp_path, day)
    if version:
        (repo / "pack/plugin.yaml").write_text(_plugin(version, version))
        (repo / "CHANGELOG.md").write_text(f"# Changelog\n\n## [{version}]\n")
    proc, _, _, calls = _run(
        tmp_path,
        "Open, refresh or close the routine bump PR",
        {"VERSION": version, **clock},
        {"releases": [], "prs": prs},
        workflow="bump.yml",
        job="routine",
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return origin, [c for c in calls if c[:2] != ["pr", "list"]]


def test_routine_bump_opens_a_pr_and_leaves_main_alone(tmp_path):
    # Neither a declined PR nor a fork's branch of the same name is the open PR.
    prs = [_pr(8, ROUTINE, "OPEN", fork=True), _pr(4, ROUTINE, "CLOSED")]
    origin, calls = _routine(tmp_path, "1.0.1", prs)
    assert [c[:2] for c in calls] == [["pr", "create"]]
    (create,) = calls
    assert create[create.index("--base") + 1] == "main"
    assert create[create.index("--head") + 1] == ROUTINE
    assert "1.0.1" in create[create.index("--title") + 1]
    assert "version: 1.0.0" in _git(origin, "show", "main:pack/plugin.yaml")
    assert "version: 1.0.1" in _git(origin, "show", f"{ROUTINE}:pack/plugin.yaml")
    assert "[1.0.1]" in _git(origin, "show", f"{ROUTINE}:CHANGELOG.md")


def test_second_routine_bump_replaces_the_branch_and_keeps_the_pr(tmp_path):
    _routine(tmp_path, "1.0.1", [])
    prs = [_pr(9, "bot/major-a-2", "OPEN"), _pr(5, ROUTINE, "OPEN")]
    origin, calls = _routine(tmp_path, "1.0.2", prs)
    assert [c[:3] for c in calls] == [["pr", "edit", "5"]]
    (edit,) = calls
    assert "1.0.2" in edit[edit.index("--title") + 1]
    assert "version: 1.0.2" in _git(origin, "show", f"{ROUTINE}:pack/plugin.yaml")
    # Rebuilt from main, not stacked on the previous bump.
    assert _git(origin, "rev-list", "--count", f"main..{ROUTINE}") == "1"


def test_same_routine_bump_on_another_day_is_the_same_commit(tmp_path):
    # A new commit would restart CI and dismiss an approval every day.
    origin, _ = _routine(tmp_path, "1.0.1", [], day=1)
    first = _git(origin, "rev-parse", ROUTINE)
    _routine(tmp_path, "1.0.1", [_pr(5, ROUTINE, "OPEN")], day=2)
    assert _git(origin, "rev-parse", ROUTINE) == first


def test_routine_pr_is_closed_when_nothing_is_left_to_bump(tmp_path):
    prs = [_pr(8, ROUTINE, "OPEN", fork=True), _pr(5, ROUTINE, "OPEN")]
    origin, calls = _routine(tmp_path, "", prs)
    assert [c[:3] for c in calls] == [["pr", "close", "5"]]
    assert _git(origin, "branch", "--format=%(refname:short)") == "main"


def test_nothing_to_bump_and_no_pr_does_nothing(tmp_path):
    _, calls = _routine(tmp_path, "", [_pr(8, ROUTINE, "OPEN", fork=True)])
    assert calls == []


def test_bump_runs_when_a_version_lands_on_main():
    # The routine and major PRs all edit the version, so once one merges the
    # others conflict until bump.yml rebuilds them.
    triggers = yaml.safe_load((WORKFLOWS / "bump.yml").read_text())[True]
    assert triggers["push"] == {"branches": ["main"], "paths": ["pack/plugin.yaml"]}


# --- bump.yml: Open or refresh a PR per newer major ---------------------------


def _majors(tmp_path: Path, output: str):
    (tmp_path / "repo").mkdir()
    script = tmp_path / "ci/ci/default_bump.py"
    script.parent.mkdir(parents=True)
    script.write_text(f"print({output!r})\n")
    return _run(
        tmp_path,
        "Open or refresh a PR per newer major",
        {},
        {"releases": [], "prs": []},
        workflow="bump.yml",
        job="majors",
    )


def test_majors_with_no_majors_exits_green(tmp_path):
    proc, _, _, calls = _majors(tmp_path, "[]")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "No major bumps." in proc.stdout
    assert [c[:2] for c in calls] == [["pr", "list"]]


@pytest.mark.parametrize("output", ["not json", '{"pack": "x"}'])
def test_majors_output_that_is_not_a_list_fails(tmp_path, output):
    proc, _, _, calls = _majors(tmp_path, output)
    assert proc.returncode != 0
    assert "No major bumps." not in proc.stdout
    assert [c[:2] for c in calls] == [["pr", "list"]]  # no label, push or PR


# Like the real script, it skips a major whose PR was closed or merged.
FAKE_MAJOR_BUMP = f"""\
import json, pathlib, sys
if sys.argv[1] == "majors":
    prs = json.loads(sys.argv[sys.argv.index("--prs") + 1])
    row = {{"pack": "a", "major": 2, "branch": "bot/major-a-2"}}
    print(json.dumps([] if prs.get(row["branch"]) in ("closed", "merged") else [row]))
else:
    pathlib.Path("pack/plugin.yaml").write_text({_plugin("2.0.0", "2.0.0")!r})
    print("version=2.0.0")
"""


def _major_a_2(tmp_path: Path, prs: list, day: int = 1):
    origin, _, clock = _fresh_main(tmp_path, day)
    script = tmp_path / "ci/ci/default_bump.py"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(FAKE_MAJOR_BUMP)
    proc, _, _, calls = _run(
        tmp_path,
        "Open or refresh a PR per newer major",
        clock,
        {"releases": [], "prs": prs},
        workflow="bump.yml",
        job="majors",
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return origin, [c for c in calls if c[1] != "list" and c[0] == "pr"]


@pytest.mark.parametrize("fork_state", ["OPEN", "CLOSED"])
def test_major_bump_opens_a_pr_and_leaves_main_alone(tmp_path, fork_state):
    # A fork's branch of the same name neither declines the major nor is its PR.
    prs = [_pr(8, "bot/major-a-2", fork_state, fork=True), _pr(5, ROUTINE, "OPEN")]
    origin, calls = _major_a_2(tmp_path, prs)
    assert [c[:2] for c in calls] == [["pr", "create"]]
    assert "version: 1.0.0" in _git(origin, "show", "main:pack/plugin.yaml")
    assert "version: 2.0.0" in _git(origin, "show", "bot/major-a-2:pack/plugin.yaml")


def test_declined_major_stays_declined(tmp_path):
    _, calls = _major_a_2(tmp_path, [_pr(6, "bot/major-a-2", "CLOSED")])
    assert calls == []


def test_open_major_pr_is_rebuilt_when_main_moves(tmp_path):
    origin, _ = _major_a_2(tmp_path, [])
    repo = tmp_path / "repo"
    _git(repo, "checkout", "-q", "main")
    (repo / "pack/plugin.yaml").write_text(_plugin("1.0.1", "1.0.1"))
    _git(repo, "commit", "-qam", "another bump merged")
    _git(repo, "push", "-q", "origin", "main")
    _, calls = _major_a_2(tmp_path, [_pr(6, "bot/major-a-2", "OPEN")], day=2)
    assert [c[:3] for c in calls] == [["pr", "edit", "6"]]
    # One commit on top of the new main, so it no longer conflicts.
    assert _git(origin, "rev-parse", "bot/major-a-2^") == _git(
        origin, "rev-parse", "main"
    )


def test_same_major_bump_on_another_day_is_the_same_commit(tmp_path):
    origin, _ = _major_a_2(tmp_path, [], day=1)
    first = _git(origin, "rev-parse", "bot/major-a-2")
    _, calls = _major_a_2(tmp_path, [_pr(6, "bot/major-a-2", "OPEN")], day=2)
    assert [c[:3] for c in calls] == [["pr", "edit", "6"]]
    assert _git(origin, "rev-parse", "bot/major-a-2") == first
