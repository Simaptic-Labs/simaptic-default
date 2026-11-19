# Contributing to empire-default-sponsors

The `empire-default` metapackage: exact pins of the module packs that make up
Empire's default module bundle. It carries no modules of its own.

- The plugin root is `pack/`. `pack/plugin.yaml` has `dependencies` only: each is
  `{name, version: "==X.Y.Z"}` with no `registry:` key (so a pin resolves in
  `empire-bundled` and `BC-SECURITY-8` alike), and none of the keys `ci/pins.py`
  forbids.
- `default-set.yaml` lists the packs `empire-default` pins.
- `ci/pins.py --registry <registry.yaml>` checks that every pin exists in the
  registry and that the pins equal `default-set.yaml`; its docstring lists every
  case it fails on. Run it before opening a release.
- To release: change the pins and `default-set.yaml` together, raise `version`
  in `pack/plugin.yaml`, add a `## [X.Y.Z]` section to `CHANGELOG.md`, and tag
  `vX.Y.Z`. The registry PR is opened by hand; nothing is merged automatically.
