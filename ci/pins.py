"""Pin check for ``simaptic-default`` (spec R5): ``pins.py --registry <registry.yaml>
[--repo <repo dir>]``.

Fails when:

- ``pack/plugin.yaml`` is not a bare metapackage (a ``main``, ``modules_dir``,
  ``module_source_dir`` or ``python_deps``, a dependency with a ``registry:``
  key, or one that is not an exact ``==X.Y.Z`` pin);
- ``default-set.yaml``'s ``packs`` is not a list of pack names, lists a pack
  more than once, or names different packs than the pins;
- a pin names a pack or version the registry does not hold;
- a pinned version's registry dependencies are not satisfied by the other pins
  (a dependency on an unpinned pack, or without a version, counts as satisfied);
- the registry already lists this ``simaptic-default`` version with different
  dependencies.

Only the standard library and PyYAML are used.
"""

import argparse
import operator
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

EXACT_PIN = re.compile(r"==(\d+\.\d+\.\d+)")
FORBIDDEN_KEYS = ("main", "modules_dir", "module_source_dir", "python_deps")
# Same specifier subset as simaptic-pack-ci's ci/selection.py (duplicated on purpose:
# this repo does not import simaptic-pack-ci).
_CLAUSE = re.compile(r"(>=|<=|==|!=|>|<)\s*(\d+(?:\.\d+){0,2})")
_OPS = {
    ">=": operator.ge,
    ">": operator.gt,
    "<=": operator.le,
    "<": operator.lt,
    "==": operator.eq,
    "!=": operator.ne,
}


def _key(version: str) -> tuple[int, int, int]:
    parts = [int(p) for p in version.split(".")]
    major, minor, patch = parts + [0] * (3 - len(parts))
    return major, minor, patch


def _satisfies(version: str, spec: str) -> bool:
    """``version`` meets ``spec``; any unsupported form raises ``ValueError``."""
    key = _key(version)
    for clause in (c.strip() for c in spec.split(",")):
        match = _CLAUSE.fullmatch(clause)
        if not match:
            raise ValueError(f"unsupported version specifier {spec!r}")
        if not _OPS[match.group(1)](key, _key(match.group(2))):
            return False
    return True


def _load(path: Path):
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as e:
        raise SystemExit(f"error: {path}: cannot read as YAML: {e}") from e


def check(repo: Path, registry_path: Path) -> list[str]:
    config = _load(repo / "pack/plugin.yaml")
    default_set = _load(repo / "default-set.yaml")
    registry = _load(registry_path)
    problems = []
    if not isinstance(config, dict) or config.get("name") != "simaptic-default":
        return ["pack/plugin.yaml must be the simaptic-default plugin"]
    for key in FORBIDDEN_KEYS:
        if key in config:
            problems.append(f"pack/plugin.yaml must not set {key}")
    pins: dict[str, str] = {}
    for dep in config.get("dependencies") or []:
        name = dep.get("name") if isinstance(dep, dict) else None
        match = EXACT_PIN.fullmatch(str(dep.get("version") or "")) if name else None
        if not match:
            problems.append(f"dependency {dep!r} is not {{name, version: ==X.Y.Z}}")
            continue
        if "registry" in dep:
            problems.append(f"dependency {name} sets registry; pins carry none")
        if name in pins:
            problems.append(f"dependency {name} is pinned twice")
        pins[name] = match.group(1)
    default_set = default_set or {}
    wanted = (default_set.get("packs") or []) if isinstance(default_set, dict) else None
    if not isinstance(wanted, list) or not all(
        isinstance(name, str) and name for name in wanted
    ):
        problems.append("default-set.yaml packs must be a list of pack names")
    else:
        repeated = sorted(name for name, n in Counter(wanted).items() if n > 1)
        if repeated:
            problems.append(
                f"default-set.yaml lists {', '.join(repeated)} more than once"
            )
        missing = sorted(set(wanted) - set(pins))
        extra = sorted(set(pins) - set(wanted))
        if missing or extra:
            problems.append(
                "pins differ from default-set.yaml"
                + (f"; not pinned: {', '.join(missing)}" if missing else "")
                + (f"; not in the set: {', '.join(extra)}" if extra else "")
            )
    held = {
        p.get("name"): {
            str(v.get("name")): v
            for v in p.get("versions") or []
            if isinstance(v, dict)
        }
        for p in (registry or {}).get("plugins") or []
        if isinstance(p, dict)
    }
    for name, version in sorted(pins.items()):
        if name not in held:
            problems.append(f"{name}: not in the registry")
        elif version not in held[name]:
            problems.append(f"{name} {version}: not in the registry")
    for name, version in sorted(pins.items()):
        entry = held.get(name, {}).get(version) or {}
        for dep in entry.get("dependencies") or []:
            if not isinstance(dep, dict):
                continue
            dep_name, spec = dep.get("name"), str(dep.get("version") or "")
            if (
                not isinstance(dep_name, str)
                or dep_name not in pins
                or not spec.strip()
            ):
                continue
            try:
                met = _satisfies(pins[dep_name], spec)
            except ValueError as e:
                problems.append(f"{name} {version}: {e}")
                continue
            if not met:
                problems.append(
                    f"{name} {version} needs {dep_name} {spec}, "
                    "which the pins don't satisfy"
                )
    own = held.get("simaptic-default", {}).get(str(config.get("version")))
    if own is not None:
        listed = {
            d.get("name"): d.get("version")
            for d in own.get("dependencies") or []
            if isinstance(d, dict)
        }
        wanted_deps = {n: f"=={v}" for n, v in pins.items()}
        if listed != wanted_deps:
            problems.append(
                f"the registry's simaptic-default {config.get('version')} lists "
                "different dependencies than pack/plugin.yaml"
            )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--registry", required=True, type=Path)
    parser.add_argument(
        "--repo", type=Path, default=Path(__file__).resolve().parent.parent
    )
    args = parser.parse_args(argv)
    problems = check(args.repo, args.registry)
    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)
    if not problems:
        print("pins ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
