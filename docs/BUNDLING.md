# Bundling and pins

## How the default install works

`empire-default` is a metapackage: `pack/plugin.yaml` lists the default packs as
dependencies, each pinned `==X.Y.Z`, and has no `main` or `modules_dir`. Installing
it installs those exact versions.

The offline module bundle is cut by `bundle/cut.py` in `empire-pack-ci`. It selects
the newest version of each pack in `default-set.yaml`, requires that the newest
`empire-default` registry entry pins exactly that selection, and snapshots those
packs with a trimmed `registry.yaml` into one archive. The archive is published
as a release of `BC-SECURITY/empire-module-bundle-sponsors`, which Empire fetches
with a scoped token. At setup or first boot Empire installs `empire-default` from
the bundle, so the default packs install without reaching each pack's release.
Pins have no `registry:` key, so they resolve in the bundled registry and in the
`8.x` registry alike.

## Checking pins

```
python ci/pins.py --registry <registry.yaml> [--repo <repo dir>]
```

It fails when:

- `pack/plugin.yaml` is not a bare metapackage (a `main`, `modules_dir` or
  `module_source_dir`, a dependency with a `registry:` key, or one that is not an
  exact `==X.Y.Z` pin);
- a pinned pack is a BOF pack (`bof-*`);
- the pinned names differ from `default-set.yaml`;
- a pin names a pack or version the registry does not hold;
- the registry already lists this `empire-default` version with different dependencies.

Run it before a release.

## Changing the pins

Change the pins and `default-set.yaml` together, raise `version` in
`pack/plugin.yaml`, add a `## [X.Y.Z]` section to `CHANGELOG.md` and tag `vX.Y.Z`.
The registry PR is opened by hand and nothing is merged automatically. Then
re-cut the bundle (see `empire-pack-ci`'s `docs/RELEASING.md`).

## BOF packs

BOF packs stay out of `default-set.yaml` (and `pins.py` rejects them) until BOF
ships as packs. They are then added to the default set like the others.
