"""Build the Sonic-specific Vita loader from its native sources."""
from pathlib import Path
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PREFIX = 'stt/game/'
BUILD_DIR = ROOT / 'build-loader'
RUNTIME = BUILD_DIR / 'stt-loader.bin'


def build_runtime():
    if not os.environ.get('VITASDK'):
        raise ValueError('Set VITASDK and install the native build dependencies in docs/BUILD.md')
    subprocess.run(['cmake', '-S', ROOT / 'vendor/yoyoloader', '-B', BUILD_DIR], check=True)
    subprocess.run(['cmake', '--build', BUILD_DIR, '--parallel'], check=True)
    subprocess.run([sys.executable, ROOT / 'check_alignment.py', BUILD_DIR / 'STTLoader'], check=True)
