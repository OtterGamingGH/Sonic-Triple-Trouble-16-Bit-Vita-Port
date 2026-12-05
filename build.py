"""Build the standalone Vita hardware test from the Android 1.2.8 ARMv7 APK."""
import argparse
import bz2
from contextlib import nullcontext
import csv
import hashlib
import io
import struct
import subprocess
import tempfile
import zipfile
from pathlib import Path

from PIL import Image, ImageOps

from livearea import extract_sprites, install_art
from text_shaders import patch_shaders
from runtime import PREFIX, RUNTIME, build_runtime
from media import (ATLAS_PATH, ATLAS_MAGIC, ATLAS_COUNT, ATLAS_ENTRY, BC3, MUSIC_PCM,
                   encode_atlas, encode_music, reduce_pcm)

ROOT = Path(__file__).resolve().parent
APK_SHA = 'e34117b98e5c7e26f05f1fed185c26847b503b15c2851a27a278bca3fb496df6'
TITLE = 'Sonic Triple Trouble 16-Bit'


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def u32(data, pos):
    return struct.unpack_from('<I', data, pos)[0]


def set32(data, pos, value):
    struct.pack_into('<I', data, pos, value)


def align(data, boundary):
    data.extend(bytes(-len(data) % boundary))


def chunks(data):
    require(data[:4] == b'FORM' and u32(data, 4) == len(data) - 8, 'Invalid FORM')
    cursor = 8
    while cursor < len(data):
        end = cursor + 8 + u32(data, cursor + 4)
        require(end <= len(data), 'Chunk outside FORM')
        yield data[cursor:cursor + 4], cursor, end
        cursor = end


def index(data, start):
    count = u32(data, start + 8)
    return struct.unpack_from(f'<{count}I', data, start + 12)


def texture_image(blob, decoder):
    if blob.startswith(b'\x89PNG'):
        return Image.open(io.BytesIO(blob)).convert('RGBA')
    require(blob[:4] == b'2zoq', 'Unexpected texture format')
    width, height, size = struct.unpack_from('<HHI', blob, 4)
    qoi = bz2.decompress(blob[12:])
    require(len(qoi) == size and qoi[:8] == b'fioq' + blob[4:8], 'Invalid QOI header')
    pixels = subprocess.check_output([decoder, str(width * height)],
                                     input=qoi[12:12 + u32(qoi, 8)])
    require(len(pixels) == width * height * 4, 'Incomplete texture')
    return Image.frombytes('RGBA', (width, height), pixels)


def atlas_examples(data, offsets):
    items = {ptr: struct.unpack_from('<11H', data, ptr)[-1]
             for ptr in index(data, offsets[b'TPAG'])}
    names = [set() for _ in range(ATLAS_COUNT)]
    for kind in (b'SPRT', b'FONT', b'BGND'):
        entries = index(data, offsets[kind])
        for number, entry in enumerate(entries):
            ptr = u32(data, entry)
            name = data[ptr:data.index(0, ptr)].decode('utf-8')
            limit = entries[number + 1] if number + 1 < len(entries) else entry + 512
            for field in range(entry, min(limit, entry + 4096), 4):
                page = items.get(u32(data, field))
                if page is not None:
                    names[page].add(name)
    return names


def externalize(data, start, decoder, pack, work, mixed):
    entries = index(data, start)
    require(len(entries) == ATLAS_COUNT, 'Unexpected texture page count')
    out = bytearray(data[:min(u32(data, entry + 12) for entry in entries)])
    offsets = {name: pos for name, pos, _ in chunks(data)}
    names = atlas_examples(data, offsets)
    records = []
    audit = []
    atlas_path = work / 'atlases.bin'
    with (atlas_path.open('w+b') if mixed else nullcontext()) as atlas:
        if atlas:
            atlas.write(ATLAS_MAGIC + struct.pack('<I', len(entries)) + bytes(ATLAS_ENTRY.size * len(entries)))
        for number, entry in enumerate(entries):
            size, pointer = struct.unpack_from('<II', data, entry + 8)
            image = texture_image(data[pointer:pointer + size], decoder)
            fmt, pixels, bc_error, r4_error = encode_atlas(image, number, mixed)
            if atlas:
                records.append(ATLAS_ENTRY.pack(image.width, image.height, fmt, atlas.tell(), len(pixels)))
                atlas.write(pixels)
            else:
                header = struct.pack('<IIQ9I', 0x03525650, 0, 11, 0, 0, image.height,
                                     image.width, 1, 1, 1, 1, 0)
                pack.writestr(PREFIX + f'assets/{number}.pvr', header + pixels)
            audit.append((number, image.width, 'BC3' if fmt == BC3 else 'RGBA4444',
                          *bc_error, *r4_error, '; '.join(sorted(names[number])[:12])))
            marker_format = 0xbf if mixed else 0xbe
            marker = Image.frombytes('RGBA', (2, 1),
                                     bytes([0xde, 0xad, marker_format, 0xff, number, 0, 0, 255]))
            encoded = io.BytesIO()
            marker.save(encoded, 'PNG')
            marker_bytes = encoded.getvalue()
            align(out, 128)
            struct.pack_into('<II', out, entry + 8, len(marker_bytes), len(out))
            out.extend(marker_bytes)
        if atlas:
            atlas.seek(8)
            atlas.write(b''.join(records))
    if mixed:
        pack.write(atlas_path, PREFIX + ATLAS_PATH)
    with (work / 'texture-audit.csv').open('w', newline='', encoding='utf-8') as report:
        writer = csv.writer(report)
        writer.writerow(['page', 'width', 'selected', 'bc3_mean', 'bc3_p95', 'bc3_percent_over_24',
                         'rgba4444_mean', 'rgba4444_p95', 'rgba4444_percent_over_24', 'example_assets'])
        for number, width, fmt, *metrics, assets in audit:
            writer.writerow([number, width, fmt, *(round(x, 3) for x in metrics), assets])
    align(out, 128)
    set32(out, start + 4, len(out) - start - 8)
    return out


def rebuild_bank(data, decoder, pack, work, group, mixed):
    out = bytearray(data[:8])
    for name, start, end in chunks(data):
        if name == b'TXTR':
            out = externalize(data, start, decoder, pack, work, mixed)
        elif name == b'AUDO':
            require(end == len(data), 'AUDO must be the final chunk')
            entries = index(data, start)
            new_start = len(out)
            out.extend(b'AUDO' + bytes(4) + struct.pack('<I', len(entries)) + bytes(4 * len(entries)))
            for i, pointer in enumerate(entries):
                align(out, 4)
                size = u32(data, pointer)
                source = data[pointer + 4:pointer + 4 + size]
                sample = encode_music(source) if (group, i) in MUSIC_PCM else reduce_pcm(source)
                set32(out, new_start + 12 + i * 4, len(out))
                out.extend(struct.pack('<I', len(sample)) + sample)
            set32(out, new_start + 4, len(out) - new_start - 8)
        else:
            require(len(out) == start, 'Unsupported chunk order')
            out.extend(data[start:end])
    set32(out, 4, len(out) - 8)
    return out


def defer_embedded_vorbis(data, apk):
    offsets = {name: start for name, start, _ in chunks(data)}
    samples = {0: index(data, offsets[b'AUDO'])}
    banks = {0: data}
    out = bytearray(data)
    updated = 0
    changed_music = set()
    for entry in index(data, offsets[b'SOND']):
        flag = u32(data, entry + 4)
        group, sample = struct.unpack_from('<Ii', data, entry + 28)
        if (group, sample) in MUSIC_PCM:
            require(flag == 0x65, 'Unexpected PCM music flag')
            set32(out, entry + 4, 0x66)
            changed_music.add((group, sample))
            continue
        if flag != 0x67:
            continue
        if group not in banks:
            bank = apk.read(f'assets/audiogroup{group}.dat')
            banks[group] = bank
            start = next(start for name, start, _ in chunks(bank) if name == b'AUDO')
            samples[group] = index(bank, start)
        require(0 <= sample < len(samples[group]), 'Invalid embedded audio sample index')
        sample_offset = samples[group][sample] + 4
        require(banks[group][sample_offset:sample_offset + 4] == b'OggS',
                'Unexpected embedded audio payload')
        # 0x66 selects compressed playback without changing group or sample IDs.
        set32(out, entry + 4, 0x66)
        updated += 1
    require(updated == 89 and changed_music == MUSIC_PCM, 'Unexpected audio inventory')
    return bytes(out)


def patch_startup(data):
    # The standalone caller supplies six ARM arguments. The runner reads its
    # seventh (the trailing Java boolean) at fp+16. Supply false as on Switch.
    pos = 0xcc9f38
    require(data[pos:pos + 4] == bytes.fromhex('10609be5'), 'Unknown Startup instruction')
    return data[:pos] + bytes.fromhex('0060a0e3') + data[pos + 4:]


def bubble_png(image, size):
    image = ImageOps.fit(image.convert('RGB'), size, method=Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    image.quantize(256).save(buf, 'PNG')
    return buf.getvalue()


def build(args, work):
    with args.apk.open('rb') as f:
        require(hashlib.file_digest(f, 'sha256').hexdigest() == APK_SHA, 'Unexpected APK')
    require(args.output.resolve() != args.data.resolve(), 'Specify distinct output files')
    build_runtime()
    decoder = work / 'qoi.exe'
    subprocess.run([getattr(args, 'cc', 'cc'), '-O2', str(ROOT / 'qoi.c'), '-o', decoder], check=True)
    subprocess.run([args.mksfo, '-d', 'ATTRIBUTE2=12', '-s', 'TITLE_ID=STTV00001',
                    TITLE, work / 'param.sfo'], check=True)
    with zipfile.ZipFile(args.apk) as android, zipfile.ZipFile(work / 'data.zip', 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=5) as pack, \
         zipfile.ZipFile(work / 'test.vpk', 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=5) as vpk:
        vpk.write(RUNTIME, 'eboot.bin')
        vpk.write(work / 'param.sfo', 'sce_sys/param.sfo')
        pack.write(ROOT / 'yyl.cfg', PREFIX + 'yyl.cfg')
        pack.write(ROOT / 'keys.ini', PREFIX + 'keys.ini')
        vpk.writestr('sce_sys/livearea/contents/template.xml', (ROOT / 'template.xml').read_bytes())
        with zipfile.ZipFile(work / 'game.apk', 'w', compression=zipfile.ZIP_STORED) as game:
            for name in android.namelist():
                if name.endswith('/') or not name.startswith(('lib/armeabi-v7a/', 'assets/')):
                    continue
                data = android.read(name)
                if name == 'assets/game.droid' or name.startswith('assets/audiogroup') and name.endswith('.dat'):
                    if name == "assets/game.droid":
                        offsets = {name: start for name, start, _ in chunks(data)}
                        sprites = extract_sprites(data, offsets, index, lambda blob: texture_image(blob, decoder))
                        install_art(android, vpk, sprites)
                        data = defer_embedded_vorbis(patch_shaders(data), android)
                    group = 0 if name == 'assets/game.droid' else int(name[17:-4])
                    data = rebuild_bank(data, decoder, pack, work, group, args.mixed_atlas)
                elif name.endswith('/libyoyo.so'):
                    data = patch_startup(data)
                game.writestr(name, data)
        pack.write(work / 'game.apk', PREFIX + 'game.apk')
    with zipfile.ZipFile(work / 'test.vpk') as vpk:
        require(vpk.testzip() is None, 'VPK CRC failure')
    with zipfile.ZipFile(work / 'data.zip') as pack:
        require(pack.testzip() is None, 'Data pack CRC failure')
    (work / 'data.zip').replace(args.data)
    (work / 'test.vpk').replace(args.output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk', type=Path)
    parser.add_argument('data', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--mksfo', default='vita-mksfoex')
    parser.add_argument('--mixed-atlas', action='store_true')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=args.output.parent) as temp:
        build(args, Path(temp).resolve())
