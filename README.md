# empire-default-sponsors

The `empire-default` metapackage: exact pins of a **lean core** of module packs
installed by default. It carries no modules of its own; every other pack is
opt-in from the marketplace.

- `pack/plugin.yaml` has `dependencies` only; each is `{name, version: "==X.Y.Z"}`.
- `default-set.yaml` lists the packs `empire-default` pins — the lean core:
  `situational-awareness`, `credentials` and `management` for PowerShell and
  Python, the three C# packs (`csharp-core`, `csharp-ghostpack`,
  `csharp-sharpsploit`) and `bof-trustedsec-sa` (10 packs).
- `ci/pins.py` checks the pins against `default-set.yaml` and the registry.

Empire installs `empire-default` from the offline module bundle at setup or first
boot, and its dependencies come with it. This repository is not cloned by
operators. See [docs/BUNDLING.md](docs/BUNDLING.md).

The packs are for authorized security testing, red-team engagements and research only.

Documentation: [docs/BUNDLING.md](docs/BUNDLING.md), [CONTRIBUTING.md](CONTRIBUTING.md).
