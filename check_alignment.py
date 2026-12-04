"""Check the Vita ELF for the OpenAL aligned-SIMD regression."""
import argparse
import re
import subprocess

FUNCTION = re.compile(r'^\s*[0-9a-f]+ <([^>]+)>:$')
ALIGNED_NEON = re.compile(r'\bv(?:ld|st)[1-4]\.[0-9]+\b.*:(?:128|256)\]')
SCALAR_HELPERS = ('ApplyOffset', 'CalcPanningAndFilters', 'InitializeEffect')
REQUIRED = {'aluMatrixfVector', 'aluMixData', 'alBufferData', 'Mix_Neon'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf', help='unstripped STTLoader ELF from the Vita build')
    parser.add_argument('--objdump', default='arm-vita-eabi-objdump')
    args = parser.parse_args()
    disassembly = subprocess.check_output([args.objdump, '-d', args.elf], text=True)
    symbols = set()
    flagged = []
    function = ''
    for line in disassembly.splitlines():
        match = FUNCTION.fullmatch(line)
        if match:
            function = match[1]
            symbols.add(function)
        if function.startswith(('al', *SCALAR_HELPERS)) and ALIGNED_NEON.search(line):
            flagged.append(f'{function} {line.strip()}')
    if missing := REQUIRED - symbols:
        parser.exit(1, f'Missing Vita/OpenAL symbols: {", ".join(sorted(missing))}\n')
    if flagged:
        parser.exit(1, 'Aligned SIMD in audited OpenAL functions:\n' + '\n'.join(flagged) + '\n')
    print('OpenAL alignment check passed. The explicit NEON mixer is linked.')


if __name__ == '__main__':
    main()
