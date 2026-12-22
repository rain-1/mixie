#include <stdint.h>
typedef uint64_t W;
enum { REGISTERS = 64 };
typedef struct {
    uint8_t op, dst, ra, rb;
    unsigned callee, target;
    W a, b;
} Ins;
extern const Ins *const program[];
W interpret(const Ins *const *, unsigned, W *, W, W);
W compiled(W *, W, W);
