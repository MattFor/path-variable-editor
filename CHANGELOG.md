# Changelog

## [Unreleased]

### Changed

- The licence is MIT. Until 3.0.0, all rights were reserved.

### Fixed

- The release page has `pathedit.exe` again. 3.0.0 had no release page, so its download was missing.
- The version links in this changelog open the releases of this project.

## [3.0.0] - 08:28 CEST 30-10-2026

### Added

- Releases include a ready-to-run `pathedit.exe` again, built by CI.
- Saving asks first when another program changed the PATH after it was loaded, instead of silently replacing that
  change.
- Restoring a backup that was saved with unsaved edits asks whether to restore the edited list or the PATH as it was in
  the registry.

### Fixed

- The change broadcast after saving gave Windows a 4-byte result buffer where it writes 8 bytes on 64-bit systems.
- A PATH stored as a non-text registry value is reported instead of crashing the editor.
- Backup files saved with a UTF-8 byte order mark (Notepad does this) now load.

## [2.0.0] - 01:20 CEST 18-08-2026

2026 upgrade

## [1.0.0] - 20:46 CEST 15-05-2025

Here's a PyInstaller exe ready to use.

[3.0.0]: https://github.com/MattFor/path-variable-editor/releases/tag/v3.0.0
[2.0.0]: https://github.com/MattFor/path-variable-editor/releases/tag/v2.0.0
[1.0.0]: https://github.com/MattFor/path-variable-editor/releases/tag/Release
