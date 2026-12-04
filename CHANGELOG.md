# Changelog

## v0.0.1

**VERY EXPERIMENTAL. The port is nowhere near complete.**

- First public build based on the hardware-confirmed release candidate.
- Standalone LiveArea bubble with external game data and an isolated save path.
- Fixes the viewport argument conversion that caused black-screen rendering.
- Uses 21 RGBA4444 pages and seven pre-swizzled BC3 pages by default.
- Enlarges the transient vertex pool, enables triple buffering by default, and reads atlases in 512 KiB chunks.
- Includes a PC patcher for Android 1.2.8 ARMv7 and optional frame timing diagnostics.

The title and first-stage demo were checked in Vita3K. A physical Vita launch was confirmed by the maintainer. A consistent 40–60 FPS and a full playthrough remain unverified. Audio position errors and simplified palette effects remain.
