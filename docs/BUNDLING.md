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

- `pack/plugin.yaml` is not a bare metapackage (a `main`, `modules_dir`,
  `module_source_dir` or `python_deps`, a dependency with a `registry:` key, or
  one that is not an exact `==X.Y.Z` pin);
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

BOF packs are pinned like any other pack. `bof-trustedsec-sa` is in the default
set; the other BOF packs are marketplace installs. BOF packs depend on
`csharp-core >=1.1.0` for the RunCOFF loader, so a BOF pack in the default set
needs that `csharp-core` pinned with it. `pins.py` does not check a pin's own
dependencies.
