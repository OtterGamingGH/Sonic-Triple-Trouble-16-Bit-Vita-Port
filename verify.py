"""Verify the shipped VPK against the unmodified Android APK on the host."""
import hashlib
import io
import struct
import sys
import wave
import zipfile
from collections import Counter
from PIL import Image
from media import (ATLAS_PATH, ATLAS_MAGIC, ATLAS_COUNT, ATLAS_ENTRY, BC3,
                   RGBA4444, MUSIC_PCM, reduce_pcm, vorbis_info)
from text_shaders import patch_shaders
from runtime import PREFIX, RUNTIME
from build import chunks, index, u32, require, APK_SHA, patch_startup, defer_embedded_vorbis


def check_shell_art(vpk):
    contents = 'sce_sys/livearea/contents/'
    assets = {
        'sce_sys/icon0.png': (128, 128, 128),
        contents + 'bg.png': (840, 500, 128),
        contents + 'startup.png': (280, 158, 64),
        'sce_sys/pic0.png': (960, 544, 256),
    }
    for path, (width, height, max_kib) in assets.items():
        raw = vpk.read(path)
        require(len(raw) <= max_kib * 1024, f'Oversized shell image: {path}')
        header = struct.unpack_from('>2I5B', raw, 16)
        require(raw[:16] == b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR'
                and header == (width, height, 8, 3, 0, 0, 0),
                f'Expected noninterlaced 8-bit indexed shell image: {path}')
        with Image.open(io.BytesIO(raw)) as image:
            image.verify()


def samples(data, start):
    for p in index(data, start):
        size = u32(data, p)
        require(p % 4 == 0 and p + 4 + size <= len(data), 'Invalid audio pointer')
        yield data[p + 4:p + 4 + size]


def check_bank(base, built, counts, group):
    before, after = list(chunks(base)), list(chunks(built))
    require([c[0] for c in before] == [c[0] for c in after], 'Chunk list changed')
    for (name, p, end), (_, q, stop) in zip(before, after):
        if name == b'AUDO':
            for sample, (old, new) in enumerate(zip(samples(base, p), samples(built, q), strict=True)):
                counts['samples'] += 1
                if old.startswith(b'RIFF'):
                    counts['PCM bytes before'] += len(old)
                if new.startswith(b'RIFF'):
                    counts['PCM bytes after'] += len(new)
                if (group, sample) in MUSIC_PCM:
                    with wave.open(io.BytesIO(old)) as source:
                        require(vorbis_info(new) == (source.getnchannels(), source.getframerate(),
                                                    source.getnframes()), 'Music timing changed')
                    counts['PCM music bytes converted'] += len(old)
                    counts['Vorbis music bytes'] += len(new)
                    counts['music tracks converted'] += 1
                else:
                    require(new == reduce_pcm(old), f'Unexpected sample change in {group}:{sample}')
                    if old != new:
                        counts['resampled PCM'] += 1
        elif name != b'TXTR':
            require(base[p:end] == built[q:stop], f'Unexpected change to {name!r}')


def atlas_index(pack):
    name = PREFIX + ATLAS_PATH
    with pack.open(name) as stream:
        require(stream.read(8) == ATLAS_MAGIC + struct.pack('<I', ATLAS_COUNT),
                'Unexpected atlas header')
        rows = list(ATLAS_ENTRY.iter_unpack(stream.read(ATLAS_ENTRY.size * ATLAS_COUNT)))
    require(len(rows) == ATLAS_COUNT, 'Truncated atlas index')
    offset = 8 + ATLAS_COUNT * ATLAS_ENTRY.size
    for width, height, fmt, start, size in rows:
        require(fmt in (BC3, RGBA4444) and width == height and 8 <= width <= 2048
                and width & (width - 1) == 0 and start == offset
                and size == width * height * (1 if fmt == BC3 else 2), 'Invalid atlas record')
        offset += size
    require(pack.getinfo(name).file_size == offset, 'Wrong atlas pack length')
    return rows


def legacy_atlas_index(pack):
    rows = []
    for i in range(ATLAS_COUNT):
        name = PREFIX + f'assets/{i}.pvr'
        with pack.open(name) as stream:
            header = struct.unpack('<13I', stream.read(52))
        height, width = header[6:8]
        size = width * height
        require(header == (0x03525650, 0, 11, 0, 0, 0, height, width, 1, 1, 1, 1, 0)
                and pack.getinfo(name).file_size == 52 + size, f'Invalid BC3 page {i}')
        rows.append((width, height, BC3, 52, size))
    return rows


def verify(apk_path, vpk_path, data_path):
    with open(apk_path, 'rb') as f:
        require(hashlib.file_digest(f, 'sha256').hexdigest() == APK_SHA, 'Wrong APK')
    counts = Counter()
    with zipfile.ZipFile(apk_path) as apk, zipfile.ZipFile(vpk_path) as vpk, zipfile.ZipFile(data_path) as pack:
        require(vpk.testzip() is None, 'Invalid VPK CRC')
        check_shell_art(vpk)
        require(vpk.read('eboot.bin')[:4] == b'SCE\0', 'Invalid SELF')
        require(all(n.startswith('sce_sys/') or n == 'eboot.bin' for n in vpk.namelist()), 'Game data in VPK')
        require(vpk.read('eboot.bin') == RUNTIME.read_bytes(), 'Wrong runtime')
        require(pack.testzip() is None, 'Invalid data ZIP CRC')
        paths = {PREFIX + n for n in ('game.apk', 'keys.ini', 'yyl.cfg')}
        mixed = PREFIX + ATLAS_PATH in pack.namelist()
        if mixed:
            paths.add(PREFIX + ATLAS_PATH)
        else:
            paths.update(PREFIX + f'assets/{i}.pvr' for i in range(ATLAS_COUNT))
        require(set(pack.namelist()) == paths, 'Unexpected external data layout')
        atlas_rows = atlas_index(pack) if mixed else legacy_atlas_index(pack)
        marker_format = 0xbf if mixed else 0xbe
        with zipfile.ZipFile(io.BytesIO(pack.read(PREFIX + 'game.apk'))) as game:
            require(game.testzip() is None, 'Invalid game archive CRC')
            expect = {n for n in apk.namelist() if n.startswith(('assets/', 'lib/armeabi-v7a/')) and not n.endswith('/')}
            require(set(game.namelist()) == expect, 'Missing game files')
            for n in expect:
                a, b = apk.read(n), game.read(n)
                if n.endswith('game.droid') or n.startswith('assets/audiogroup') and n.endswith('.dat'):
                    expected_bank = defer_embedded_vorbis(patch_shaders(a), apk) if n.endswith('game.droid') else a
                    group = 0 if n.endswith('game.droid') else int(n[17:-4])
                    check_bank(expected_bank, b, counts, group)
                    counts['bank bytes before'] += len(a)
                    counts['bank bytes after'] += len(b)
                    if n.endswith('game.droid'):
                        t = next(p for name,p,_ in chunks(a) if name == b'TXTR')
                        for i, entry in enumerate(index(a, t)):
                            source = u32(a, entry + 12)
                            if a[source:source + 4] == b'2zoq':
                                width, height = struct.unpack_from('<HH', a, source + 4)
                            else:
                                width, height = struct.unpack_from('>II', a, source + 16)
                            size, ptr = struct.unpack_from('<II', b, entry + 8)
                            mark = Image.open(io.BytesIO(b[ptr:ptr + size])).convert('RGBA')
                            require(mark.size == (2, 1) and mark.tobytes() ==
                                    bytes([0xde, 0xad, marker_format, 0xff, i, 0, 0, 255]), 'Invalid marker')
                            atlas_width, atlas_height, fmt, _, size = atlas_rows[i]
                            require((atlas_width, atlas_height) == (width, height),
                                    f'Texture page {i} dimensions changed')
                            counts['texture pages'] += 1
                            label = 'BC3' if fmt == BC3 else 'RGBA4444'
                            counts[f'{label} pages'] += 1
                            counts[f'{label} bytes'] += size
                elif n.endswith('libyoyo.so'):
                    require(b == patch_startup(a), 'Runner mismatch')
                else:
                    require(a == b, f'Unexpected file change in {n}')
    for name,value in sorted(counts.items()):
        print(f'{name}: {value}')


if __name__ == '__main__':
    verify(*sys.argv[1:])
