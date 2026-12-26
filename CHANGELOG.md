# Changelog

## 0.2.0

- Added `Result` data model shared across modules
- Added Unicode category, printable flag, UTF-8 byte length
- Added `--json` output mode
- Added notes for out-of-range and non-printable code points
- Added unittest suite (14 tests)
- Parser now rejects empty, whitespace-only, and over-long input
- Converter now handles negative and out-of-range values explicitly

## 0.1.0

- Initial version: parse char / decimal / hex / binary, print dec / hex / bin / utf-8
