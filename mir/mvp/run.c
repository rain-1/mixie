#include "vm.h"
#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

static W word(char *s) {
    char *end;
    errno = 0;
    W v = strtoull(s, &end, 10);
    if (errno || *end || *s < '0' || *s > '9') {
        fprintf(stderr, "Expected an unsigned decimal word, got %s\n", s);
        exit(2);
    }
    return v;
}

int main(int argc, char **argv) {
    if (argc < 3 || argc > 259) {
        fprintf(stderr, "usage: %s X Y [memory words...]\n", argv[0]);
        return 2;
    }
    W mem[256] = {0};
    for (int i = 3; i < argc; ++i) mem[i-3] = word(argv[i]);
    W x = word(argv[1]), y = word(argv[2]);
#ifdef VM
    W answer = interpret(program, 0, mem, x, y);
#else
    W answer = compiled(mem, x, y);
#endif
    printf("%" PRIu64 "\n", answer);
    return 0;
}
