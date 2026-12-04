"""Minimize the GLES programs used by the pinned Android game."""
import struct

VERT = """precision highp float;
uniform mat4 gm_Matrices[5];
attribute vec3 in_Position;
attribute vec4 in_Colour;
attribute vec2 in_TextureCoord;
varying mediump vec4 vColor;
varying mediump vec2 vUV;
"""
MSDF_VERT = """attribute vec2 in_Colour2;
uniform vec2 u_vOutputSize;
varying mediump float vScale;
"""
POSITION = """    gl_Position = gm_Matrices[4] * vec4(in_Position.xy, 0.0, 1.0);
    vColor = in_Colour;
    vUV = in_TextureCoord;
"""
SCALE = """    vec2 scale = vec2(length(gm_Matrices[4][0].xyz), length(gm_Matrices[4][1].xyz));
    vScale = max(0.001, 0.25 * in_Colour2.x * length(scale * u_vOutputSize));
"""
FRAG = """precision mediump float;
uniform sampler2D gm_BaseTexture;
uniform vec4 u_vFlash;
varying mediump vec4 vColor;
varying mediump vec2 vUV;
"""
BITMAP = """void main() {
    vec4 c = texture2D(gm_BaseTexture, vUV) * vColor;
    c.rgb = mix(c.rgb, u_vFlash.rgb, u_vFlash.a);
    gl_FragColor = c;
}
"""
DISTANCE = """varying mediump float vScale;
uniform float u_fMSDFRange;
uniform float u_fMSDFThicknessOffset;
uniform float u_fBorderThickness;
uniform vec3 u_vBorderColour;
uniform float u_fSecondDraw;
void main() {
    vec3 glyph = texture2D(gm_BaseTexture, vUV).rgb;
    float medianValue = max(min(glyph.r, glyph.g), min(max(glyph.r, glyph.g), glyph.b));
    float edge = (medianValue + u_fMSDFThicknessOffset - 0.5) * u_fMSDFRange * vScale + 0.5;
    float fill = clamp(edge, 0.0, 1.0);
    float border = u_fSecondDraw < 0.5 ? max(0.0, u_fBorderThickness) : 0.0;
    vec3 color = mix(u_vBorderColour, vColor.rgb, fill);
    gl_FragColor = vec4(mix(color, u_vFlash.rgb, u_vFlash.a), vColor.a * clamp(edge + border, 0.0, 1.0));
}
"""


PLAIN = """precision mediump float;
uniform sampler2D gm_BaseTexture;
varying mediump vec4 vColor;
varying mediump vec2 vUV;
void main() { gl_FragColor = texture2D(gm_BaseTexture, vUV) * vColor; }
"""
SPRITE_POSITION = POSITION.replace('vec4(in_Position.xy, 0.0, 1.0)', 'vec4(in_Position, 1.0)')
BILLBOARD = """uniform vec3 world_pos;
void main() {
    gl_Position = gm_Matrices[4] * vec4(world_pos, 1.0)
                + vec4(in_Position.x * 0.625, -in_Position.y, 0.0, 0.0);
    vColor = in_Colour;
    vUV = in_TextureCoord;
}
"""
OPTIONAL = {
    b'shd_pal_html_surface', b'shd_pal_swapper', b'shd_pal_html_sprite',
    b'shdr_wind', b'shader_Heat', b'shd_white', b'shd_wave', b'shd_wave_crazy',
    b'__shd_scribble_bake_outline_4dir', b'__shd_scribble_bake_outline_8dir',
    b'__shd_scribble_bake_outline_8dir_2px', b'__shd_scribble_bake_shadow',
}


def patch_shaders(data):
    out = bytearray(data)
    cursor = 8
    while data[cursor:cursor + 4] != b'SHDR':
        cursor += 8 + struct.unpack_from('<I', data, cursor + 4)[0]
    count = struct.unpack_from('<I', data, cursor + 8)[0]
    entries = {}
    for entry in struct.unpack_from(f'<{count}I', data, cursor + 12):
        ptr = struct.unpack_from('<I', data, entry)[0]
        entries[data[ptr:data.index(0, ptr)]] = entry
    if entries.keys() != OPTIONAL | {b'__shd_scribble', b'__shd_scribble_msdf', b'shader_draw_billboard'}:
        raise ValueError('Unexpected shader inventory')

    # Share the GLES source pointers. Preserve resource IDs for YYC callers.
    simple = struct.unpack_from('<2I', data, entries[b'shd_white'] + 8)
    for name in OPTIONAL:
        struct.pack_into('<2I', out, entries[name] + 8, *simple)
    programs = {
        b'shd_white': (VERT + 'void main() {\n' + SPRITE_POSITION + '}\n', PLAIN),
        b'__shd_scribble': (VERT + 'void main() {\n' + POSITION + '}\n', PLAIN),
        b'__shd_scribble_msdf': (VERT + MSDF_VERT + 'void main() {\n' + POSITION + SCALE + '}\n', FRAG + DISTANCE),
        b'shader_draw_billboard': (VERT + BILLBOARD, PLAIN),
    }
    for name, sources in programs.items():
        pointers = struct.unpack_from('<2I', data, entries[name] + 8)
        for ptr, source in zip(pointers, sources):
            size = struct.unpack_from('<I', data, ptr - 4)[0]
            encoded = source.encode()
            if data.index(0, ptr) != ptr + size or len(encoded) > size:
                raise ValueError('Unexpected shader string layout')
            out[ptr:ptr + size] = encoded.ljust(size, b' ')
    return bytes(out)
