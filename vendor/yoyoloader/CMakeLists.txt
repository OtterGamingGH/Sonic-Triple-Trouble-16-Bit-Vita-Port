cmake_minimum_required(VERSION 3.16)
if(NOT DEFINED CMAKE_TOOLCHAIN_FILE)
    set(CMAKE_TOOLCHAIN_FILE "$ENV{VITASDK}/share/vita.toolchain.cmake" CACHE FILEPATH "")
endif()
project(STTLoader C CXX ASM)
include("$ENV{VITASDK}/share/vita.cmake")

find_library(STT_OPENAL openal)
if(NOT STT_OPENAL)
    message(FATAL_ERROR "Install the patched Vita OpenAL library before building.")
endif()

find_library(STT_VITAGL vitaGL)
if(NOT STT_VITAGL)
    message(FATAL_ERROR "Install the patched vitaGL library before building.")
endif()

add_executable(STTLoader
    loader/main.c loader/dialog.c loader/so_util.c loader/openal_patch.c
    loader/gamepad.c loader/ioapi.c loader/unzip.c loader/zip.c
    loader/ctype_patch.c loader/sbrk.c
    stubs/kuKernelMemProtect.S
)
target_include_directories(STTLoader PRIVATE stubs)
target_compile_definitions(STTLoader PRIVATE _GNU_SOURCE)
target_compile_options(STTLoader PRIVATE
    -std=gnu11 -Wno-int-conversion -Wno-incompatible-pointer-types -O3 -mfloat-abi=softfp -fno-optimize-sibling-calls -ffunction-sections -fdata-sections
)
target_link_options(STTLoader PRIVATE
    -Wl,-q,--gc-sections,--wrap,memcpy,--wrap,memmove,--wrap,memset,--allow-multiple-definition
    -Wl,-Map,${CMAKE_CURRENT_BINARY_DIR}/STTLoader.map
)
target_link_libraries(STTLoader PRIVATE
    -Wl,--start-group
    -Wl,--whole-archive pthread -Wl,--no-whole-archive
    OpenSLES sndfile FLAC vorbis vorbisfile vorbisenc ogg "${STT_OPENAL}" "${STT_VITAGL}" vitashark SceShaccCgExt mathneon z m stdc++
    "${CMAKE_CURRENT_SOURCE_DIR}/stubs/libkubridge_stub.a"
    taihen_stub SceAppMgr_stub SceAppUtil_stub SceAudio_stub SceAudioIn_stub
    SceCtrl_stub SceCommonDialog_stub SceDisplay_stub SceKernelDmacMgr_stub
    SceFios2_stub SceGxm_stub SceNet_stub SceRegistryMgr_stub SceShaccCg_stub
    SceSysmodule_stub ScePower_stub SceTouch_stub SceVshBridge_stub
    -Wl,--end-group
)
vita_create_self(stt-loader.bin STTLoader UNSAFE)
