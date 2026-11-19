import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pins  # noqa: E402


def _setup(tmp_path, pinned, registry_packs):
    repo = tmp_path / "repo"
    (repo / "pack").mkdir(parents=True)
    (repo / "pack/plugin.yaml").write_text(
        yaml.safe_dump(
            {
                "name": "empire-default",
                "version": "1.4.0",
                "dependencies": [
                    {"name": n, "version": f"=={v}"} for n, v in pinned.items()
                ],
            }
        )
    )
    (repo / "default-set.yaml").write_text(yaml.safe_dump({"packs": list(pinned)}))
    registry = tmp_path / "registry.yaml"
    registry.write_text(
        yaml.safe_dump(
            {
                "plugins": [
                    {
                        "name": name,
                        "versions": [
                            {"name": v, "dependencies": deps}
                            for v, deps in versions.items()
                        ],
                    }
                    for name, versions in registry_packs.items()
                ]
            }
        )
    )
    return repo, registry


def test_satisfied_dependencies_pass(tmp_path):
    repo, registry = _setup(
        tmp_path,
        {"csharp-core": "1.1.1", "bof-trustedsec-sa": "1.2.0"},
        {
            "csharp-core": {"1.1.1": []},
            "bof-trustedsec-sa": {
                "1.2.0": [{"name": "csharp-core", "version": ">=1.1.0,<2"}]
            },
        },
    )
    assert pins.check(repo, registry) == []


def test_unsatisfied_dependency_refuses(tmp_path):
    repo, registry = _setup(
        tmp_path,
        {"csharp-core": "1.1.1", "bof-trustedsec-sa": "1.2.0"},
        {
            "csharp-core": {"1.1.1": []},
            "bof-trustedsec-sa": {"1.2.0": [{"name": "csharp-core", "version": ">=2"}]},
        },
    )
    assert pins.check(repo, registry) == [
        "bof-trustedsec-sa 1.2.0 needs csharp-core >=2, which the pins don't satisfy"
    ]


def test_dependency_outside_pins_ignored(tmp_path):
    repo, registry = _setup(
        tmp_path,
        {"csharp-core": "1.1.1", "bof-trustedsec-sa": "1.2.0"},
        {
            "csharp-core": {"1.1.1": []},
            "bof-trustedsec-sa": {
                "1.2.0": [
                    {"name": "other-pack", "version": ">=9"},
                    {"name": "csharp-core"},
                    {"name": ["unhashable"], "version": ">=1"},
                ]
            },
        },
    )
    assert pins.check(repo, registry) == []


def test_unsupported_specifier_is_a_problem(tmp_path):
    repo, registry = _setup(
        tmp_path,
        {"csharp-core": "1.1.1", "bof-trustedsec-sa": "1.2.0"},
        {
            "csharp-core": {"1.1.1": []},
            "bof-trustedsec-sa": {
                "1.2.0": [{"name": "csharp-core", "version": "~=1.1"}]
            },
        },
    )
    problems = pins.check(repo, registry)
    assert len(problems) == 1
    assert "unsupported version specifier" in problems[0]
