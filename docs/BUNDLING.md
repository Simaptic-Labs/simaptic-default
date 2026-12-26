# Bundling and pins

## How the default install works

`simaptic-default` is a metapackage: `pack/plugin.yaml` lists the default packs as
dependencies, each pinned `==X.Y.Z`, and has no `main` or `modules_dir`. Installing
it installs those exact versions.

The offline module bundle is cut by `bundle/cut.py` in `simaptic-pack-ci`. It selects
the newest version of each pack in `default-set.yaml`, requires that the newest
`simaptic-default` registry entry pins exactly that selection, and snapshots those
packs with a trimmed `registry.yaml` into one archive. The archive is published
as a release of `Simaptic-Labs/simaptic-module-bundle`, which Simaptic fetches.
At setup or first boot Simaptic installs `simaptic-default` from
the bundle, so the default packs install without reaching each pack's release.
Pins have no `registry:` key, so they resolve in the bundled registry and in the
`8.x` registry alike.

## Checking pins

```
python ci/pins.py --registry <registry.yaml> [--repo <repo dir>]
```

The conditions it fails on are listed in the `ci/pins.py` docstring. Run it
before a release.

## Changing the pins

`bump.yml` opens a PR for the routine in-major pin updates (`bot/routine-bump`) and
one for each newer major (`bot/major-*`), for a human to merge. To change the pins by
hand, change them and `default-set.yaml` together, raise `version` in
`pack/plugin.yaml`, add a `## [X.Y.Z]` section to `CHANGELOG.md` and merge to
`main`. Either way `release.yml` tags `vX.Y.Z`, uploads the archive and opens the
registry PR, the registry gate merges it once a maintainer approves it, and the registry reconcile dispatches
the bundle cut (see `simaptic-pack-ci`'s `docs/RELEASING.md`).

## BOF packs

BOF packs are pinned like any other pack. They depend on `csharp-core` for the
RunCOFF loader, so a BOF pack in the default set needs a `csharp-core` pin that
meets the version its `plugin.yaml` requires. `pins.py` refuses pins whose
registry dependencies the other pins don't satisfy.
