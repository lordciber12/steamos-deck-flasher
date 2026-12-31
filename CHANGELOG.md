# Changelog

## 0.1.0 (unreleased) — step 1: engine, no GUI
- `catalog`: parse Valve's official recovery-image index, newest per family, https + host allow-list, pinned fallback marked "may be stale".
- `download`: resumable (Range), allow-list re-checked on every redirect, progress/speed/ETA, cancel.
- `integrity`: full archive decompress check (bz2/zip CRC), SHA-256 of archive and image, optional user-supplied hash, honest status chips (Valve publishes no hash).
- `devices`: Linux (`lsblk` JSON) and Windows (PowerShell JSON) parsers; system/boot disks are never offered; fixed disks only with `--allow-fixed-disk`.
- `writer`/`plan`/`runner`: block-wise raw write, fsync, read-back SHA-256 verification; simulation by default.
- `confirm`: typed device id or model+size; no default, no yes-to-all.
- `cli`: `catalog`, `download`, `verify`, `list-devices`, `write`, `version`; tested exit codes.
- `i18n`: English and Spanish with a parity test.
- Not verified yet: real USB, real Steam Deck, real Windows, real image download, real boot.
