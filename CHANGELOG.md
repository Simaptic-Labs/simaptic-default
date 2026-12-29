# Changelog

All notable changes to `simaptic-default` are documented here, in the
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format. The version
rises with every change to the set of pinned packs.

## [1.9.2]

### Changed

- Bump the two C# packs whose reference DLLs moved out of the compile engine
  into the packs, so their modules build on the reference-less engine:
  - `csharp-core` `==1.2.2` → `==1.3.0`
  - `csharp-ghostpack` `==1.0.1` → `==1.0.2`

## [1.9.1]

### Changed

- `powershell-situational-awareness` `==1.0.3` to `==1.0.4`.

## [1.9.0]

### Changed

- Bump 7 packs to versions that renamed `from empire` imports to
  `from simaptic`, fixing `ModuleNotFoundError` on Simaptic CE:
  - `powershell-situational-awareness` `==1.0.2` → `==1.0.3`
  - `powershell-credentials` `==1.1.1` → `==1.1.2`
  - `powershell-management` `==1.0.2` → `==1.0.3`
  - `python-situational-awareness` `==1.0.1` → `==1.0.2`
  - `python-management` `==1.0.0` → `==1.0.1`
  - `bof-trustedsec-sa` `==1.1.0` → `==1.1.1`
  - `csharp-core` `==1.2.1` → `==1.2.2`

## [1.8.0]

### Changed

- `powershell-situational-awareness` `==1.0.1` to `==1.0.2`.

## [1.7.3]

### Changed

- `powershell-credentials` `==1.1.0` to `==1.1.1`.

## [1.7.2]

### Changed

- `csharp-core` `==1.2.0` to `==1.2.1`.

## [1.7.1]

### Changed

- `powershell-management` `==1.0.1` to `==1.0.2`.

## [1.7.0]

### Changed

- `powershell-credentials` `==1.0.1` to `==1.1.0`.

## [1.6.0]

### Changed

- `csharp-core` `==1.1.1` to `==1.2.0`.

## [1.5.2]

### Changed

- `python-situational-awareness` `==1.0.0` to `==1.0.1`.

## [1.5.1]

### Changed

- `powershell-management` `==1.0.0` to `==1.0.1`.

## [1.5.0]

### Changed

- `bof-trustedsec-sa` `==1.0.1` to `==1.1.0`.

## [1.4.0]

### Changed

- Pins the needs_admin/opsec_safe metadata fixes: `powershell-situational-awareness`,
  `powershell-credentials`, `csharp-ghostpack` and `csharp-sharpsploit` `==1.0.0` to
  `==1.0.1`, and `csharp-core` `==1.1.0` to `==1.1.1`.

## [1.3.0]

### Changed

- `csharp-core` `==1.0.0` to `==1.1.0`: the RunCOFF BOF loader now ships in
  csharp-core as a CI-built `RunCoff.exe`.
- `bof-trustedsec-sa` `==1.0.0` to `==1.0.1`: the BOF packs now depend on
  `csharp-core >=1.1.0` for the RunCOFF loader.

## [1.2.0]

### Added

- `csharp-core==1.0.0`, `csharp-ghostpack==1.0.0` and `csharp-sharpsploit==1.0.0`
  join the default core. Between them they carry the 54 C# modules that core
  Empire shipped before the v8 C# cutover (15, 6 and 33). Each pack vendors the
  library source its modules compile against.

## [1.1.0]

### Added

- `bof-trustedsec-sa==1.0.0` joins the default core. Of the four BOF packs
  released by plan 3, trustedsec-sa (55 situational-awareness BOFs, GPL-2.0)
  is the one in the default install; `bof-credentials`, `bof-management` and
  `bof-outflank` remain marketplace installs.

### Changed

- `ci/pins.py`: dropped the "reject bof-*" guard. BOF packs with registry
  entries are now allowed in the default set.

## [1.0.0]

### Added

- Initial release: exact pins of the lean default core (powershell + python situational-awareness, credentials, management; 6 packs at 1.0.0). Other packs are opt-in.
