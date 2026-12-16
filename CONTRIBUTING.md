# Contributing to simaptic-default-sponsors

The `simaptic-default` metapackage: exact pins of the module packs that make up
Empire's default module bundle. It carries no modules of its own.

- The plugin root is `pack/`. `pack/plugin.yaml` has `dependencies` only: each is
  `{name, version: "==X.Y.Z"}` with no `registry:` key (so a pin resolves in
  `empire-bundled` and `simaptic` alike), and none of the keys `ci/pins.py`
  forbids.
- `default-set.yaml` lists the packs `simaptic-default` pins.
- `ci/pins.py --registry <registry.yaml>` checks that every pin exists in the
  registry and that the pins equal `default-set.yaml`; its docstring lists every
  case it fails on. Run it before opening a release.
- Releases are automated. The bump workflow (`bump.yml`, dispatched by the
  registry reconcile) pushes in-major pin updates, with the version bump and
  `CHANGELOG.md` section, straight to `main`, and opens a `bot/major-<pack>-<N>`
  PR for each newer major, which a human merges or closes. A push to `main`
  that changes `pack/plugin.yaml` runs `release.yml`: it checks the pins, tags
  `vX.Y.Z`, uploads the archive and opens the registry PR, which the registry
  gate merges.
- To change the pins by hand (e.g. to add or remove a default-set pack): change
  the pins and `default-set.yaml` together, raise `version` in
  `pack/plugin.yaml`, add a `## [X.Y.Z]` section to `CHANGELOG.md`, and merge to
  `main`; `release.yml` does the rest.
