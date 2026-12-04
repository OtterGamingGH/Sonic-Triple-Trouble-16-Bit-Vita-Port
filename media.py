"""Offline packing policy for the pinned Sonic ARMv7 release."""
import io
import math
import struct
import subprocess
import wave

import ispc_texcomp
import numpy as np
from PIL import Image
from scipy.signal import resample_poly

ATLAS_PATH = 'assets/atlases.bin'
ATLAS_MAGIC = b'STTA'
ATLAS_COUNT = 28
ATLAS_ENTRY = struct.Struct('<5I')
BC3, RGBA4444 = 1, 2
# Fonts, UI, and palette inputs benefit from exact hard edges even on pages
# whose aggregate BC3 error looks small.
FIDELITY_PAGES = {0, 1, 2, 3, 4, 5, 6, 8, 9}
MUSIC_PCM = {(0, 6), (3, 1), (4, 1), (18, 2), (39, 0), (39, 1)}


def swizzle_bc3(payload, side):
    # VitaGL/GXM stores Y in the even bits and X in the odd bits.
    blocks = np.frombuffer(payload, dtype='V16')
    coord = np.arange(side, dtype=np.intp)
    spread = np.zeros(side, dtype=np.intp)
    for bit in range(side.bit_length() - 1):
        spread |= (coord & (1 << bit)) << bit
    order = spread[:, None] | (spread[None, :] << 1)
    result = np.empty_like(blocks)
    result[order.ravel()] = blocks
    return result.tobytes()


def texture_error(source, decoded):
    visible = (source[..., 3] > 0) | (decoded[..., 3] > 0)
    if not visible.any():
        return (0., 0., 0.)
    a = source[visible].astype(np.float32)
    b = decoded[visible].astype(np.float32)
    # Compare composited colors on black and white to reveal alpha errors.
    aa, ba = a[:, 3:4] / 255, b[:, 3:4] / 255
    black = a[:, :3] * aa - b[:, :3] * ba
    white = black + (ba - aa) * 255
    worst = np.maximum(np.abs(black), np.abs(white)).max(axis=1)
    return (float(worst.mean()), float(np.percentile(worst, 95)),
            float(np.mean(worst > 24) * 100))


def encode_atlas(image, page, mixed=True):
    width, height = image.size
    if width != height or not 4 <= width <= 2048 or width & (width - 1):
        raise ValueError(f'Unsupported texture dimensions on page {page}')
    rgba = np.asarray(image)
    dds = io.BytesIO()
    image.save(dds, 'DDS', pixel_format='DXT5')
    dds = dds.getvalue()
    bc3 = dds[128:]
    if dds[84:88] != b'DXT5' or len(bc3) != width * height:
        raise ValueError(f'Pillow failed to encode BC3 texture page {page}')
    # Fill RGB in zero-alpha texels from the visible texels in the same BC3 block.
    # This leaves opacity intact and avoids pulling color endpoints toward black.
    if mixed:
        solid = rgba.copy()
        blocks = solid.reshape(height // 4, 4, width // 4, 4, 4)
        alpha = blocks[..., 3:4].astype(np.uint32)
        rgb = blocks[..., :3]
        mean = (rgb * alpha).sum((1, 3), keepdims=True) // np.maximum(1, alpha.sum((1, 3), keepdims=True))
        rgb[:] = np.where(alpha, rgb, mean)
        bc3 = ispc_texcomp.compress_blocks_bc3(ispc_texcomp.RGBASurface(solid.tobytes(), width, height))
    decoded = np.asarray(Image.open(io.BytesIO(dds[:128] + bc3)).convert('RGBA'))
    bc_error = texture_error(rgba, decoded)
    nibbles = (rgba.astype(np.uint16) + 8) // 17
    r4_error = texture_error(rgba, (nibbles * 17).astype(np.uint8))
    if not mixed:
        return BC3, bc3, bc_error, r4_error
    # Keep BC3 only when both the typical error and the outlier share are low.
    use_bc3 = page not in FIDELITY_PAGES and bc_error[0] <= 5 and bc_error[1] <= 20 and bc_error[2] <= 4
    if use_bc3:
        return BC3, swizzle_bc3(bc3, width // 4), bc_error, r4_error
    r, g, b, a = np.moveaxis(nibbles, -1, 0)
    words = (r << 12) | (g << 8) | (b << 4) | a
    return RGBA4444, words.astype('<u2').tobytes(), bc_error, r4_error


def resample(samples, source, target):
    divisor = math.gcd(source, target)
    return resample_poly(samples, target // divisor, source // divisor, axis=0, padtype='line')


def reduce_pcm(blob):
    if not blob.startswith(b'RIFF'):
        return blob
    with wave.open(io.BytesIO(blob)) as wav:
        rate, channels, frames = wav.getframerate(), wav.getnchannels(), wav.getnframes()
        if wav.getsampwidth() != 2 or frames < 64 or rate <= 12000:
            return blob
        samples = np.frombuffer(wav.readframes(frames), '<i2').reshape(-1, channels).astype(np.float32)
    power = float(np.mean(samples ** 2))
    for target in (12000, 16000, 22050, 24000, 32000, 44100):
        if target >= rate:
            break
        result = np.rint(resample(samples, rate, target)).clip(-32768, 32767)
        error = float(np.mean((samples - resample(result, target, rate)[:frames]) ** 2))
        if error > max(0.25, power / (10 ** 3.8)):
            continue
        result = result[:round(frames * target / rate)]
        buf = io.BytesIO()
        with wave.open(buf, 'wb') as wav:
            wav.setparams((channels, 2, target, 0, 'NONE', 'not compressed'))
            wav.writeframes(result.astype('<i2').tobytes())
        return buf.getvalue()
    return blob


def vorbis_info(blob):
    if not blob.startswith(b'OggS'):
        raise ValueError('Expected Ogg Vorbis payload')
    header = blob.index(b'\x01vorbis')
    channels, rate = struct.unpack_from('<BI', blob, header + 11)
    # Walk the Ogg lacing tables so OggS bytes in packets cannot mimic a page.
    cursor = 0
    frames = 0
    while cursor < len(blob):
        if blob[cursor:cursor + 4] != b'OggS':
            raise ValueError('Invalid Ogg page')
        count = blob[cursor + 26]
        table = cursor + 27
        frames = struct.unpack_from('<Q', blob, cursor + 6)[0]
        cursor = table + count + sum(blob[table:table + count])
    if cursor != len(blob):
        raise ValueError('Truncated Ogg stream')
    return channels, rate, frames


def encode_music(blob):
    with wave.open(io.BytesIO(blob)) as wav:
        expected = wav.getnchannels(), wav.getframerate(), wav.getnframes()
    out = subprocess.run(
        ['ffmpeg', '-v', 'error', '-f', 'wav', '-i', 'pipe:0', '-map_metadata', '-1',
         '-c:a', 'libvorbis', '-q:a', '8', '-f', 'ogg', 'pipe:1'],
        input=blob, stdout=subprocess.PIPE, check=True,
    ).stdout
    if vorbis_info(out) != expected or len(out) >= len(blob):
        raise ValueError('Unexpected Vorbis duration, sample format, or size')
    return out
