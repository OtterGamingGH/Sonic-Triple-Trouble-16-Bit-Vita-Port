# Sonic Triple Trouble 16-Bit for PS Vita

An unofficial PS Vita port of Noah N. Copeland’s *Sonic Triple Trouble 16-Bit*. Launch it from its own LiveArea bubble. The port includes its YoYo Loader–based runtime and keeps its game data in `ux0:data/stt/`.

> **v0.0.1 is VERY experimental and nowhere near complete.** The game runs on Vita hardware, but frame rates can dip into the 20s. Some palette effects are simplified, audio playback can report track-position errors, and full-game progression and saves still need testing.

## Installation

Before launching, enable [kubridge](https://github.com/TheOfficialFloW/kubridge/releases) as a kernel plugin and install `libshacccg.suprx` in `ur0:data/` or `ur0:data/external/`.

1. Install [STT16-v0.0.1.vpk](https://github.com/OtterGamingGH/Sonic-Triple-Trouble-16-Bit-Vita-Port/releases/download/v0.0.1/STT16-v0.0.1.vpk) with VitaShell.
2. Extract [STT16-v0.0.1-Data.zip](https://github.com/OtterGamingGH/Sonic-Triple-Trouble-16-Bit-Vita-Port/releases/download/v0.0.1/STT16-v0.0.1-Data.zip) directly into `ux0:data/`. Check that `ux0:data/stt/game/game.apk` and `ux0:data/stt/game/assets/atlases.bin` are both present.
3. Launch **Sonic Triple Trouble 16-Bit** from LiveArea.

## Building and reporting issues

To generate the packages from the Android APK or compile the native loader, see the [build guide](docs/BUILD.md).

When [reporting a bug](https://github.com/OtterGamingGH/Sonic-Triple-Trouble-16-Bit-Vita-Port/issues/new/choose), include the port version, your Vita model or Vita3K version, and the stage or menu where it happened. The [changelog](CHANGELOG.md) lists the public releases.

## Credits

- **Noah N. Copeland and the Sonic Triple Trouble 16-Bit team** created the original fangame. Sonic and related characters belong to SEGA. [Game Jolt](https://gamejolt.com/games/sonictripletrouble16bit/322794)
- **OtterGamingGH** maintains and hardware-tests the PS Vita port.
- **Rinnegatamante and contributors** created YoYo Loader Vita, vitaGL, and vitaShaRK. [YoYo Loader](https://github.com/Rinnegatamante/yoyoloader_vita) · [vitaGL](https://github.com/Rinnegatamante/vitaGL) · [vitaShaRK](https://github.com/Rinnegatamante/vitaShaRK)
- **Andy Nguyen (TheOfficialFloW)** wrote the shared-object loader utilities and kubridge. [kubridge](https://github.com/TheOfficialFloW/kubridge)
- **The Switch port, Jeod and JanTrueno’s PortMaster port, and DeltaruneVita** provided references for runner calls, asset packing and memory use.
- **UndertaleModTool and DogScepter contributors** documented the GameMaker texture stream. [QOI reference](https://github.com/UnderminersTeam/UndertaleModTool/blob/d73b2cbe89675cc197033f5572c5eb635e67089a/UndertaleModLib/Util/QoiConverter.cs)
- **VitaSDK, OpenAL Soft, and Vita3K contributors** provided build, audio and emulator tooling. [VitaSDK](https://vitasdk.org/) · [OpenAL Soft](https://github.com/kcat/openal-soft) · [Vita3K](https://vita3k.org/)

See [LICENSE](LICENSE) and the notices in `vendor/` for the port code and its dependencies.
