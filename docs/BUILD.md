# Rebuild the loader

Use a softfp VitaSDK. The tested toolchain is VitaSDK snapshot `sdk-vita_softfp-snapshot-20261123.969.1` with the Nightly softfp dependency archives from Rinnegatamante. Use the libsndfile archive from the pinned YoYo Loader source tree.

Build vitaShaRK at `df24065e65098b2d1ac533760109ad4367573f28` with `make install`. In a checkout of [vitaGL](https://github.com/Rinnegatamante/vitaGL/tree/a226645aa83088ec6824b3e2c695c9bdf5b51217) at `a226645aa83088ec6824b3e2c695c9bdf5b51217`, apply `vendor/vitagl-patches/stt-render-targets.patch` and then `vendor/vitagl-patches/stt-viewport-abi.patch` with `patch -p1`. Build the patched copy with the following flags.

```sh
make -j8 install SOFTFP_ABI=1 NO_SPLASHSCREEN=1 \
  SHARED_RENDERTARGETS=1 ENABLE_LEGACY_PIPELINE=1 HAVE_SHADER_CACHE=1
```

Use Rinnegatamante's OpenAL Soft `vgl` branch at `e2249c4026c2c2f6106047db4c18dd6237491f01`. Apply `vendor/openal-patches/stt-vita.patch` in the OpenAL checkout. It sets the port-specific config path and includes the Vita mixer and allocation fixes described above. Then install the library:

```sh
CMAKE_POLICY_VERSION_MINIMUM=3.5 cmake -S . -B build \
  -DCMAKE_TOOLCHAIN_FILE="$VITASDK/share/vita.toolchain.cmake" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_FLAGS="-mfloat-abi=softfp -D_GNU_SOURCE -Wno-error=incompatible-pointer-types -Wno-error=int-conversion" \
  -DALSOFT_BACKEND_WAVE=OFF -DALSOFT_EXAMPLES=OFF -DALSOFT_UTILS=OFF
cmake --build build --parallel --target install
```

From the repository root:

```sh
cmake -S vendor/yoyoloader -B build-loader
cmake --build build-loader --parallel
python check_alignment.py build-loader/STTLoader
cp build-loader/stt-loader.bin vendor/stt-loader.bin
python patcher.py /path/to/sonic-armv7.apk
```
