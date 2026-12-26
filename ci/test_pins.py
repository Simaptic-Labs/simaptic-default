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
                "name": "simaptic-default",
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
        ("1.1.1", ">=1.1.0,<2", True),
        ("1.1.1", ">=2", False),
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


@pytest.mark.parametrize(
    "spec", ["~=1.1", ">=1.2.3.4", ">=1.0.0rc1", ">=1,", "1.1.1", "*"]
)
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


def _set(path, value):
    """A change to one document: ``path`` is ``file: key/key/...``."""
    file, keys = path.split(": ")

    def change(docs):
        *parents, last = [int(k) if k.isdigit() else k for k in keys.split("/")]
        node = docs[file]
        for key in parents:
            node = node[key]
        node[last] = value

    return change


@pytest.mark.parametrize(
    "change,problem",
    [
        (_set("plugin: dependencies/0/version", "==9.0.0"), "a 9.0.0: not in"),
        (_set("registry: plugins/0/name", "other"), "a: not in the registry"),
        (_set("plugin: dependencies/0/registry", "simaptic"), "a sets registry"),
        (_set("plugin: dependencies/0/version", ">=1.0.0"), "is not {name, version:"),
        (_set("plugin: dependencies/1/name", "a"), "a is pinned twice"),
        (_set("plugin: main", "plugin.py"), "must not set main"),
        (_set("plugin: modules_dir", "modules"), "must not set modules_dir"),
        (_set("plugin: module_source_dir", "src"), "must not set module_source_dir"),
        (_set("plugin: python_deps", ["x"]), "must not set python_deps"),
        (_set("plugin: name", "other"), "must be the simaptic-default plugin"),
        (_set("set: packs", ["a", "b", "c"]), "not pinned: c"),
        (_set("set: packs", ["a"]), "not in the set: b"),
        (_set("set: packs", ["a", "b", "b"]), "lists b more than once"),
        (_set("set: packs", "a"), "must be a list of pack names"),
        (_set("plugin: version", "1.3.0"), "lists different dependencies"),
    ],
)
def test_each_broken_rule_is_reported(tmp_path, change, problem):
    # The registry has this version with the same pins, as after every release,
    # and 1.3.0 with other pins.
    own = {
        "1.4.0": [{"name": n, "version": "==1.0.0"} for n in ("a", "b")],
        "1.3.0": [{"name": "a", "version": "==0.9.0"}],
    }
    repo, registry = _setup(
        tmp_path,
        {"a": "1.0.0", "b": "1.0.0"},
        {"a": {"1.0.0": []}, "b": {"1.0.0": []}, "simaptic-default": own},
    )
    assert pins.check(repo, registry) == []
    files = {
        "plugin": repo / "pack/plugin.yaml",
        "set": repo / "default-set.yaml",
        "registry": registry,
    }
    docs = {name: yaml.safe_load(path.read_text()) for name, path in files.items()}
    change(docs)
    for name, path in files.items():
        path.write_text(yaml.safe_dump(docs[name]))
    assert any(problem in p for p in pins.check(repo, registry))
