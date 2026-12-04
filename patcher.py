"""Prepare Sonic Triple Trouble 16-Bit Vita files from a local ARMv7 1.2.8 APK."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace

from build import APK_SHA, ROOT, build
from verify import verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk', type=Path, help='original APK extracted from the Android 32-bit release')
    parser.add_argument('--output-dir', type=Path, default=Path('VitaFiles'))
    parser.add_argument('--cc', default='cc', help='host C compiler, such as gcc or clang')
    parser.add_argument('--mixed-atlas', action=argparse.BooleanOptionalAction, default=True,
                        help='use page-by-page BC3 or RGBA4444 selection (default)')
    args = parser.parse_args()
    apk = args.apk.resolve()
    try:
        with apk.open('rb') as source:
            if hashlib.file_digest(source, 'sha256').hexdigest() != APK_SHA:
                raise ValueError('Expected the original Android ARMv7 1.2.8 APK')
        destination = args.output_dir.resolve()
        destination.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=destination) as folder:
            staging = Path(folder)
            mksfo = staging / 'vita-mksfoex.exe'
            tools = ROOT / 'vendor/vita-toolchain/src/vita-mksfoex'
            print('Building host tools', flush=True)
            subprocess.run([args.cc, '-O2', '-o', mksfo, tools / 'vita-mksfoex.c',
                            tools / 'getopt_long.c'], check=True)
            vpk = staging / 'STT16-v0.0.1.vpk'
            data_name = 'STT16-v0.0.1-Data.zip' if args.mixed_atlas else 'STT16-v0.0.1-BC3-Data.zip'
            data = staging / data_name
            print('Preparing Vita textures and audio banks', flush=True)
            build(SimpleNamespace(apk=apk, output=vpk, data=data, mksfo=mksfo,
                                  cc=args.cc, mixed_atlas=args.mixed_atlas), staging)
            print('Verifying the VPK and external data', flush=True)
            verify(apk, vpk, data)
            report = staging / 'patcher-report.json'
            report.write_text(json.dumps({
                'input_sha256': APK_SHA,
                'title_id': 'STTV00001',
                'data_path': 'ux0:data/stt/game/',
                'texture_pages': 28,
                'texture_format': ('mixed BC3 and RGBA4444, indexed raw atlas'
                                   if args.mixed_atlas else 'linear BC3 for VitaGL upload'),
                'texture_audit': 'texture-audit.csv',
                'pcm_music_tracks_converted_to_vorbis': 6,
                'loader': 'Sonic-specific YoYo Loader build',
                'vorbis_sounds_changed_to_compressed_playback': 89,
            }, indent=2) + '\n', encoding='utf-8')
            for path in (vpk, data, report, staging / "texture-audit.csv"):
                path.replace(destination / path.name)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'Patching failed: {error}\n')
    print(f'Vita files prepared in {destination}')


if __name__ == '__main__':
    main()
