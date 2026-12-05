# Building the Vita port

## Generate the install packages

Use the original **Android 1.2.8 32-bit (ARMv7)** APK from the [fangame’s Game Jolt page](https://gamejolt.com/games/sonictripletrouble16bit/322794). First set up the [native loader dependencies](#native-loader-dependencies) below and add `$VITASDK/bin` to your path. On your PC, install Python 3.11 or newer, a C compiler and FFmpeg with libvorbis support. From the repository root, run

```sh
python -m pip install -r requirements.txt
python patcher.py /path/to/sonic-armv7.apk
```

The patcher verifies the APK checksum and compiles the loader and its kubridge imports from source, checks the resulting ELF, and uses that build to produce the VPK and external data ZIP in `VitaFiles/`. Follow the [installation instructions](../README.md#installation) for those two files.

## Native loader dependencies

Install CMake, GNU Make, and a [softfp VitaSDK](https://github.com/vitasdk/autobuilds/releases/tag/sdk-vita_softfp-snapshot-20261123.969.1). Set `VITASDK` to the SDK root and add `$VITASDK/bin` to your path. The tested toolchain is snapshot `sdk-vita_softfp-snapshot-20261123.969.1` with the [Nightly softfp headers and libraries](https://github.com/Rinnegatamante/vitasdk-packages-softfp/releases/tag/Nightly). Add the missing headers and libraries from these archives to `$VITASDK/arm-vita-eabi/`. Preserve existing SDK files when extracting (GNU tar supports `--skip-old-files`). Then install [YoYo Loader’s pinned libsndfile](https://github.com/Rinnegatamante/yoyoloader_vita/blob/0d57846440d4faac5751ad51f0ef3ca3709784d8/libs/libsndfile.a) into its `lib/` directory.

Build [vitaShaRK](https://github.com/Rinnegatamante/vitaShaRK/tree/df24065e65098b2d1ac533760109ad4367573f28) with `make install`. In a checkout of [vitaGL](https://github.com/Rinnegatamante/vitaGL/tree/a226645aa83088ec6824b3e2c695c9bdf5b51217) at `a226645aa83088ec6824b3e2c695c9bdf5b51217`, apply `vendor/vitagl-patches/stt-render-targets.patch` and then `vendor/vitagl-patches/stt-viewport-abi.patch` with `patch -p1`. Build the patched copy with the following flags.

```sh
make -j8 install SOFTFP_ABI=1 NO_SPLASHSCREEN=1 \
  SHARED_RENDERTARGETS=1 ENABLE_LEGACY_PIPELINE=1 HAVE_SHADER_CACHE=1
```

Use the [pinned OpenAL Soft source](https://github.com/Rinnegatamante/openal-soft/tree/e2249c4026c2c2f6106047db4c18dd6237491f01). Apply `vendor/openal-patches/stt-vita.patch` in the OpenAL checkout. It sets the port-specific config path and includes the Vita mixer and allocation fixes. Then install the library:

```sh
CMAKE_POLICY_VERSION_MINIMUM=3.5 cmake -S . -B build \
  -DCMAKE_TOOLCHAIN_FILE="$VITASDK/share/vita.toolchain.cmake" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_FLAGS="-mfloat-abi=softfp -D_GNU_SOURCE -Wno-error=incompatible-pointer-types -Wno-error=int-conversion" \
  -DALSOFT_BACKEND_WAVE=OFF -DALSOFT_EXAMPLES=OFF -DALSOFT_UTILS=OFF
cmake --build build --parallel --target install
```

To build and check just the loader from the repository root, run

```sh
cmake -S vendor/yoyoloader -B build-loader
cmake --build build-loader --parallel
python check_alignment.py build-loader/STTLoader
```

## Frame timing

Set `debugMode=1` and `profileFrames=1` in `ux0:data/stt/game/yyl.cfg` to log frames taking at least 25 ms. The log at `ux0:data/stt/shared/yyl.log` separates time before presentation from time spent presenting the frame. Restore `debugMode=0` for normal play.
