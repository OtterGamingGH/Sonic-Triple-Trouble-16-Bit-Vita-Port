# Sonic Triple Trouble 16-Bit for PS Vita

> **v0.0.1 · VERY EXPERIMENTAL. This port is nowhere near complete.**

An unofficial PS Vita port of Noah N. Copeland’s *Sonic Triple Trouble 16-Bit*. It runs the GameMaker Android ARMv7 runner through a standalone loader based on YoYo Loader. The Vita build has its own LiveArea bubble and stores its files in `ux0:data/stt/`.

The maintainer confirmed that this build runs on physical Vita hardware. Vita3K displayed the title screen and the Great Turquoise Act 1 demo. Full-game progression, saves, and performance across stages still need testing. Frame rates can dip into the 20s on hardware, some palette effects are simplified, and audio track-position errors can occur.

## Install the release packages

1. Download [STT16-v0.0.1.vpk](https://github.com/OtterGamingGH/Sonic-Triple-Trouble-16-Bit-Vita-Port/releases/download/v0.0.1/STT16-v0.0.1.vpk) and [STT16-v0.0.1-Data.zip](https://github.com/OtterGamingGH/Sonic-Triple-Trouble-16-Bit-Vita-Port/releases/download/v0.0.1/STT16-v0.0.1-Data.zip) from the release.
2. Install the VPK in VitaShell and extract the ZIP into `ux0:data/`. Check that `ux0:data/stt/game/game.apk` and `ux0:data/stt/game/assets/atlases.bin` exist.
3. Launch the **Sonic Triple Trouble 16-Bit** bubble. The port requires [kubridge](https://github.com/TheOfficialFloW/kubridge/releases) and `libshacccg.suprx` in `ur0:data/` or `ur0:data/external/`.

## Build a local copy with the patcher

1. Get the original **Android 1.2.8 32-bit** build of the fangame and extract its APK. [Original game on Game Jolt](https://gamejolt.com/games/sonictripletrouble16bit/322794)
2. Download and unpack the source from [v0.0.1](https://github.com/OtterGamingGH/Sonic-Triple-Trouble-16-Bit-Vita-Port/releases/tag/v0.0.1). On a PC you’ll need Python 3.11 or newer, a C compiler, and FFmpeg with libvorbis.
3. From that directory, generate the VPK and external data.

   ```sh
   python -m pip install -r requirements.txt
   python patcher.py /path/to/sonic-armv7.apk
   ```

4. Install `VitaFiles/STT16-v0.0.1.vpk` with VitaShell. Extract `VitaFiles/STT16-v0.0.1-Data.zip` into `ux0:data/`. Check that the APK ends up at `ux0:data/stt/game/game.apk` and the atlas at `ux0:data/stt/game/assets/atlases.bin`.
5. Launch the **Sonic Triple Trouble 16-Bit** bubble. The Vita needs [kubridge](https://github.com/TheOfficialFloW/kubridge/releases) configured as a kernel plugin and `libshacccg.suprx` installed in `ur0:data/` or `ur0:data/external/`.

The patcher checks the original APK by SHA-256 and prepares the VPK, LiveArea art and optimized game data on your PC. For the local patcher, supply your own copy of the APK. The game's title ID is **STTV00001**.

## Upgrading from a test build

Keep saves under `ux0:data/stt/game/assets/` and back up your configuration. Replace `game.apk` and `assets/atlases.bin` together if upgrading from an earlier asset pack. The official v0.0.1 VPK uses the same loader as the final Fidelity release candidate. Verify `doubleBuffering=0`, `debugMode=0`, `nativePNG=0`, and `forceGLES1=0` in your existing `yyl.cfg` to match the tested defaults. If triple buffering causes memory or latency problems, use `doubleBuffering=1`.

## Development

- [Build the native loader](docs/BUILD.md)
- [Texture fidelity audit](docs/texture-audit.csv)
- [Changelog](CHANGELOG.md)
- [Report a bug](https://github.com/OtterGamingGH/Sonic-Triple-Trouble-16-Bit-Vita-Port/issues/new/choose)

To collect timing diagnostics, set `debugMode=1` and `profileFrames=1` in `ux0:data/stt/game/yyl.cfg`. The loader writes frames taking at least 25 ms to `ux0:data/stt/shared/yyl.log` and reports the time before presentation and inside presentation. Restore `debugMode=0` for normal play.

## Credits

- **Noah N. Copeland and the Sonic Triple Trouble 16-Bit team** created the original fangame. Sonic and related characters belong to SEGA. [Game Jolt](https://gamejolt.com/games/sonictripletrouble16bit/322794)
- **OtterGamingGH** maintains and hardware-tests the PS Vita port.
- **Rinnegatamante and contributors** created YoYo Loader Vita, vitaGL, and vitaShaRK. [YoYo Loader](https://github.com/Rinnegatamante/yoyoloader_vita) · [vitaGL](https://github.com/Rinnegatamante/vitaGL) · [vitaShaRK](https://github.com/Rinnegatamante/vitaShaRK)
- **Andy Nguyen (TheOfficialFloW)** wrote the shared-object loader utilities and kubridge. [kubridge](https://github.com/TheOfficialFloW/kubridge)
- **The Switch port, Jeod and JanTrueno’s PortMaster port, and DeltaruneVita** provided references for runner calls, asset packing and memory use.
- **UndertaleModTool and DogScepter contributors** documented the GameMaker texture stream. [QOI reference](https://github.com/UnderminersTeam/UndertaleModTool/blob/d73b2cbe89675cc197033f5572c5eb635e67089a/UndertaleModLib/Util/QoiConverter.cs)
- **VitaSDK, OpenAL Soft, and Vita3K contributors** provided build, audio and emulator tooling. [VitaSDK](https://vitasdk.org/) · [OpenAL Soft](https://github.com/kcat/openal-soft) · [Vita3K](https://vita3k.org/)

See [LICENSE](LICENSE) and the notices in `vendor/` for the port code and its dependencies.
