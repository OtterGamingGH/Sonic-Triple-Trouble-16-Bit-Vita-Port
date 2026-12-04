/* Decode GameMaker's fioq stream to RGBA, including its legacy run opcodes. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static int read_byte(void) {
    int value = getchar();
    if (value == EOF) { fputs("Truncated QOI stream\n", stderr); exit(1); }
    return value;
}

static int signed_field(unsigned bits, int width) {
    int mask = (1 << width) - 1;
    int sign = 1 << (width - 1);
    return ((bits & mask) ^ sign) - sign;
}

int main(int argc, char **argv) {
    if (argc != 2) return 1;
    long remaining = strtol(argv[1], NULL, 10);
    if (remaining < 1 || remaining > 4096L * 4096) return 1;
    union pixel { uint8_t c[4]; uint32_t word; };
    union pixel pixel = {.c = {0, 0, 0, 255}}, table[64] = {0};
    while (remaining > 0) {
        unsigned op = read_byte();
        int repeat = 1;
        if (op < 64) pixel = table[op];
        else if (op < 96) repeat += op & 31;
        else if (op < 128) repeat += 32 + ((op & 31) << 8) + read_byte();
        else if (op < 192) {
            for (int i = 0; i < 3; i++)
                pixel.c[i] += signed_field(op >> (4 - i * 2), 2);
        } else if (op < 224) {
            unsigned next = read_byte();
            pixel.c[0] += signed_field(op, 5);
            pixel.c[1] += signed_field(next >> 4, 4);
            pixel.c[2] += signed_field(next, 4);
        } else if (op < 240) {
            unsigned value = (op << 16) | (read_byte() << 8);
            value |= read_byte();
            for (int i = 0; i < 4; i++)
                pixel.c[i] += signed_field(value >> (15 - i * 5), 5);
        } else {
            for (int i = 0; i < 4; i++)
                if (op & (8 >> i)) pixel.c[i] = read_byte();
        }
        table[(pixel.c[0] ^ pixel.c[1] ^ pixel.c[2] ^ pixel.c[3]) & 63] = pixel;
        if (repeat > remaining) return 1;
        remaining -= repeat;
        while (repeat--) if (fwrite(pixel.c, 4, 1, stdout) != 1) return 1;
    }
    return 0;
}
