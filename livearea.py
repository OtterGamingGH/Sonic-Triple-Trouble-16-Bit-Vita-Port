"""Compose Vita shell art from the original Android resources."""
import io
import struct
from PIL import Image


def png(image):
    buf = io.BytesIO()
    indexed = image.convert('RGB').quantize(256)
    # Pillow otherwise emits a 4-bit PNG for artwork with at most 16 colors.
    indexed.putpalette(bytes(indexed.getpalette()).ljust(768, b'\0'))
    indexed.save(buf, 'PNG', optimize=True, bits=8)
    return buf.getvalue()


def extract_sprites(data, chunks, index, decode):
    # Frame zero in the pinned 1.2.8 SPRT format follows the frame count.
    wanted = {'sprMainTitle', 'spr2PCM_BG_GTZ'}
    pages = index(data, chunks[b'TXTR'])
    items = set(index(data, chunks[b'TPAG']))
    sprites = {}
    for entry in index(data, chunks[b'SPRT']):
        ptr, = struct.unpack_from('<I', data, entry)
        name = data[ptr:data.index(0, ptr)].decode()
        if name not in wanted:
            continue
        item, = struct.unpack_from('<I', data, entry + 88)
        if item not in items:
            raise ValueError(f'Unknown first frame for {name}')
        x, y, w, h, dx, dy, dw, dh, width, height, page = struct.unpack_from('<11H', data, item)
        size, ptr = struct.unpack_from('<II', data, pages[page] + 8)
        atlas = decode(data[ptr:ptr + size])
        frame = atlas.crop((x, y, x + w, y + h)).resize((dw, dh), Image.Resampling.NEAREST)
        sprites[name] = Image.new('RGBA', (width, height))
        sprites[name].paste(frame, (dx, dy))
    if wanted != sprites.keys():
        raise ValueError(f'Missing shell art: {wanted - sprites.keys()}')
    return sprites


def scene(size, sprites):
    width, height = size
    background = Image.new('RGBA', size)
    tile = sprites['spr2PCM_BG_GTZ']
    scale = (height + tile.height - 1) // tile.height
    tile = tile.resize((tile.width * scale, tile.height * scale), Image.Resampling.NEAREST)
    for x in range(0, width, tile.width):
        background.paste(tile, (x, height - tile.height))
    return background


def install_art(apk, vpk, sprites):
    prefix = 'sce_sys/livearea/contents/'
    icon = Image.open(io.BytesIO(apk.read('res/U2.png')))
    vpk.writestr('sce_sys/icon0.png', png(icon.resize((128,128), Image.Resampling.LANCZOS)))
    vpk.writestr(prefix+'bg.png', png(scene((840, 500), sprites)))
    logo = sprites['sprMainTitle']
    logo = logo.resize((280, round(280 * logo.height / logo.width)), Image.Resampling.NEAREST)
    card = Image.new('RGBA', (280, 158))
    card.paste(logo, ((card.width - logo.width) // 2, (card.height - logo.height) // 2))
    encoded = io.BytesIO()
    colors = [color for _, color in card.getcolors(256)]
    indices = {color: i for i, color in enumerate(colors)}
    indexed = Image.frombytes('P', card.size, bytes(indices[color] for color in card.getdata()))
    indexed.putpalette(bytes(channel for color in colors for channel in color[:3]).ljust(768, b'\0'))
    indexed.save(encoded, 'PNG', bits=8, transparency=bytes(color[3] for color in colors))
    vpk.writestr(prefix+'startup.png', encoded.getvalue())
    vpk.writestr('sce_sys/pic0.png', png(scene((960, 544), sprites)))
