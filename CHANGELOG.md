# Changelog

All notable changes to `empire-default-sponsors` are documented here, in the
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format. The version
rises with every change to the set of pinned packs.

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
