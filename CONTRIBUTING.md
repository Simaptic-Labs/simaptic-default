# Contributing to simaptic-default

The `simaptic-default` metapackage: exact pins of the module packs that make up
Simaptic's default module bundle. It carries no modules of its own.

- The plugin root is `pack/`. `pack/plugin.yaml` has `dependencies` only: each is
  `{name, version: "==X.Y.Z"}` with no `registry:` key (so a pin resolves in
  `simaptic-bundled` and `simaptic` alike), and none of the keys `ci/pins.py`
  forbids.
- `default-set.yaml` lists the packs `simaptic-default` pins.
- `ci/pins.py --registry <registry.yaml>` checks that every pin exists in the
  registry and that the pins equal `default-set.yaml`; its docstring lists every
  case it fails on. Run it before opening a release.
- Releases are automated. The bump workflow (`bump.yml`, dispatched by the
  registry reconcile) keeps one PR open from `bot/routine-bump` with the in-major
  pin updates, the version bump and the `CHANGELOG.md` section, and opens a
  `bot/major-<pack>-<N>` PR for each newer major. A human merges or closes each.
  A closed routine PR comes back on the next run; a closed major does not. When one
  merges, the workflow rebuilds the others on the new version, and closes the routine
  PR if nothing is left to bump. Close a major PR yourself once a newer major
  replaces it. Until the routine PR merges, the reconcile starts no release retry,
  bundle or core pin. If a pack version in it is bad, release a fixed, higher one
  (published versions can't be removed), and the next run moves the PR to it. A push
  to `main`
  that changes `pack/plugin.yaml` runs `release.yml`: it checks the pins, tags
  `vX.Y.Z`, uploads the archive and opens the registry PR, which the registry
  gate merges once a maintainer approves it.
- To change the pins by hand (e.g. to add or remove a default-set pack): change
  the pins and `default-set.yaml` together, raise `version` in
  `pack/plugin.yaml`, add a `## [X.Y.Z]` section to `CHANGELOG.md`, and merge to
  `main`; `release.yml` does the rest.
