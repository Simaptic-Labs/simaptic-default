import sys
from pathlib import Path

import pytest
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


@pytest.mark.parametrize(
    "pinned,spec,ok",
    [
        # The dependency's pin is what's compared, not the dependent's version
        # (bof-trustedsec-sa is at 1.2.0 here).
        ("1.1.1", ">=1.2.0", False),
        ("1.1.1", ">=1.1.1", True),
        ("1.1.0", ">=1.1.1", False),
        ("1.1.1", ">1.1.1", False),
        ("1.1.2", ">1.1.1", True),
        ("1.1.1", "<1.1.1", False),
        ("1.1.0", "<1.1.1", True),
        ("1.1.1", "<=1.1.1", True),
        ("1.1.2", "<=1.1.1", False),
        ("1.1.1", "==1.1.1", True),
        ("1.1.2", "==1.1.1", False),
        ("1.1.1", "!=1.1.1", False),
        ("1.1.2", "!=1.1.1", True),
        # Every clause must hold, the second one included.
        ("1.1.1", ">=1.0,<1.1", False),
        ("1.0.5", ">=1.0,<1.1", True),
        ("0.9.0", ">=1.0,<1.1", False),
        # Components compare as numbers, and short versions pad with zeros.
        ("1.10.0", ">=1.9", True),
        ("1.10.0", "<1.9", False),
        ("1.1.0", "==1.1", True),
        ("2.0.0", ">=2", True),
        ("1.1.1", " >= 1.1.0 , < 2 ", True),
    ],
)
def test_dependency_specifier(tmp_path, pinned, spec, ok):
    repo, registry = _setup(
        tmp_path,
        {"csharp-core": pinned, "bof-trustedsec-sa": "1.2.0"},
        {
            "csharp-core": {pinned: []},
            "bof-trustedsec-sa": {"1.2.0": [{"name": "csharp-core", "version": spec}]},
        },
    )
    expected = (
        []
        if ok
        else [
            f"bof-trustedsec-sa 1.2.0 needs csharp-core {spec}, "
            "which the pins don't satisfy"
        ]
    )
    assert pins.check(repo, registry) == expected


@pytest.mark.parametrize("spec", [">=1.2.3.4", ">=1.0.0rc1", ">=1,", "1.1.1", "*"])
def test_malformed_specifier_is_a_problem(tmp_path, spec):
    repo, registry = _setup(
        tmp_path,
        {"csharp-core": "1.1.1", "bof-trustedsec-sa": "1.2.0"},
        {
            "csharp-core": {"1.1.1": []},
            "bof-trustedsec-sa": {"1.2.0": [{"name": "csharp-core", "version": spec}]},
        },
    )
    assert pins.check(repo, registry) == [
        f"bof-trustedsec-sa 1.2.0: unsupported version specifier {spec!r}"
    ]
