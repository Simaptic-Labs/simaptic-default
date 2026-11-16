# empire-default-sponsors

The `empire-default` metapackage: exact pins of the script module packs that make
up Empire's default module bundle. It carries no modules of its own.

- `pack/plugin.yaml` has `dependencies` only; each is `{name, version: "==X.Y.Z"}`.
- `default-set.yaml` lists the packs `empire-default` pins. It currently covers
  the PowerShell and Python packs. BOF packs are not included until BOF ships as packs.
- `ci/pins.py` checks the pins against `default-set.yaml` and the registry.

Empire installs `empire-default` from the offline module bundle at setup or first
boot, and its dependencies come with it. This repository is not cloned by
operators. See [docs/BUNDLING.md](docs/BUNDLING.md).

The packs are for authorized security testing, red-team engagements and research only.

Documentation: [docs/BUNDLING.md](docs/BUNDLING.md), [CONTRIBUTING.md](CONTRIBUTING.md).
