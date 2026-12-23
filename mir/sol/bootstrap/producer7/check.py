"""Universal local simulation conditions for the call-free B1 producer."""
import z3 as z
from symbolic import LIMIT, Ptr, array, paths, require, span

analyze = "analysis::analyze"
emit = "emitter::emit_linked"
merge = "analysis::merge"
facts, scratch, image, bindings = map(array, ("facts", "scratch", "image", "bindings"))
pc, count, regs, slots, size, at, i, fuel = z.Ints("pc count regs slots size at i fuel")
stride = 1 + 2 * regs
base = pc * stride
capacity = z.Int("capacity")
opcodes = {0: 2, 1: 2, 2: 3, 3: 3, 4: 2, 5: 1, 6: 1, 7: 3, 9: 1, 10: 0}
a = {0: span("image", size), 1: span("kinds", slots), 2: span("values", slots),
     4: span("facts", count * stride), 5: span("scratch", 2 * count), 6: fuel,
     8: slots, 9: z.Int("inputs"), 10: regs, 11: count, 12: stride, 13: pc, 14: at}
memory = dict(facts=facts, scratch=scratch, image=image, kinds=array("kinds"), values=array("values"))
checked = 0


def cases(*args):
    global checked
    seen = False
    for s in paths(*args):
        seen = True
        checked += 1
        yield s
    if not seen:
        raise AssertionError("no feasible path")


def loop(*args):
    for s in cases(*args):
        if s.result is not None:
            raise AssertionError("unexpected early exit")
        yield s


def join():
    target, dst, tag, value, changed = z.Ints("target dst tag value changed")
    to = target * stride
    fresh = facts[to] == 0
    args = {0: a[4], 1: regs, 2: target, 3: pc, 4: dst, 5: tag, 6: value}
    for s in loop(merge, 0, 21, args, memory):
        require(s.path, s.r[9] == base, s.r[10] == to, s.r[13] == 0,
                s.r[11] == z.If(fresh, 1, 0), s.r[12] == s.r[11],
                s.mem["facts"] == z.Store(facts, to, 1))
    # Arbitrary loop head. The processed prefix precedes both cells read here.
    old, src, is_new = z.Ints("old src is_new")
    before = {**args, 9: src, 10: old, 11: is_new, 12: changed, 13: i}
    left, right = old + 1 + 2*i, src + 1 + 2*i
    t = z.If(i == dst, tag, facts[right])
    v = z.If(i == dst, value, facts[right + 1])
    lose = z.And(facts[left] != 0, z.Or(t == 0, facts[left+1] != v))
    copy = z.Store(z.Store(facts, left, t), left+1, v)
    forget = z.Store(z.Store(facts, left, 0), left+1, 0)
    for s in loop(merge, 21, 21, before, memory, i < regs, z.Or(is_new == 0, is_new == 1)):
        after = s.mem["facts"]
        require(s.path, after == z.If(is_new == 1, copy, z.If(lose, forget, facts)),
                s.r[12] == z.If(z.And(is_new == 0, lose), 1, changed), s.r[13] == i+1)
        word = z.Int("word")
        covers = z.Or(after[left] == 0, after[left+1] == word)
        require(s.path, z.Implies(z.Or(t == 0, v == word), covers),
                z.Implies(z.And(is_new == 0, z.Or(facts[left] == 0, facts[left+1] == word)), covers))
    for s in cases(merge, 21, None, before, memory, i == regs):
        require(s.path, s.result == changed)
    # Row separation for different PCs, including earlier writes in this loop.
    j = z.Int("j")
    require((pc < target, i >= 0, i < regs, j >= 0, j < i),
            base + 2*regs < to, to + 2*j + 2 < to + 2*i + 1)


def transfer():
    x, y, w = [image[at+j] for j in (2, 3, 4)]
    def cell(r):
        return base + 1 + 2*r
    ty, tw = facts[cell(y)], facts[cell(w)]
    vy, vw = facts[cell(y)+1], facts[cell(w)+1]
    cond = facts[cell(x)]
    test = facts[cell(x)+1]
    left, right, concrete = z.Ints("left right concrete")
    for op in opcodes:
        assumptions = [image[at] == op, scratch[pc] == at, pc >= 0, pc < count,
                       scratch[count+pc] == 1, fuel >= 1 + 2*stride, regs >= 0]
        if op == 1:
            assumptions += [memory["kinds"][y] == 1]
        if op in (2, 3):
            assumptions += [z.Implies(ty == 1, vy == left), z.Implies(tw == 1, vw == right),
                            left >= 0, right >= 0, left < LIMIT, right < LIMIT]
        if op == 7:
            assumptions += [z.Implies(cond == 1, test == concrete)]
        pending = z.Int("pending")
        for s in loop(analyze, 156, 484, {**a, 16: pending}, memory, pending > 0, *assumptions):
            first, second, dst, tag, value = (s.r[j] for j in range(71, 76))
            require(s.path, s.mem["scratch"] == z.Store(scratch, count+pc, 0),
                    s.r[16] == pending-1, s.r[6] == fuel-1-2*stride,
                    dst == (x if op <= 4 else regs), z.Or(tag == 0, tag == 1))
            if op == 7:
                taken = z.If(concrete == 0, w, y)
                require(s.path, z.Or(first == taken, second == taken),
                        z.Or(first == y, first == w), z.Or(second == w, second == count))
            else:
                edge = {6: x, 9: count, 10: count}.get(op, pc+1)
                if op == 2:
                    require(s.path, z.Implies(left+right < LIMIT, first == edge),
                            z.Or(first == count, first == edge))
                else:
                    require(s.path, first == edge)
                require(s.path, second == count)
            if op in (0, 1, 2, 3):
                answer = {0: y, 1: memory["values"][y], 2: left+right, 3: z.If(left == right, 1, 0)}[op]
                require(s.path, z.Implies(z.And(tag == 1, first < count), value == answer))
            else:
                require(s.path, tag == 0)


def worklist():
    for s in loop(analyze, 70, 107, a, memory, pc < count, fuel >= stride):
        require(s.path, s.mem["scratch"] == z.Store(z.Store(scratch, pc, at), count+pc, 0),
                s.r[14] == at + 2 + image[at+1], s.r[41] == 0)
    for s in loop(analyze, 107, 107, {**a, 41: i}, memory, i < stride):
        require(s.path, s.mem["facts"] == z.Store(facts, base+i, 0), s.r[41] == i+1)
    for s in loop(analyze, 107, 70, {**a, 41: stride}, memory):
        require(s.path, s.r[13] == pc+1)
    for s in loop(analyze, 70, 133, a, memory, pc == count):
        require(s.path, s.mem["facts"] == z.Store(facts, 0, 1), s.r[15] == a[9])
    for s in loop(analyze, 133, 133, {**a, 15: i}, memory, i < regs):
        require(s.path, s.mem["facts"] == z.Store(facts, 1+2*i, 1), s.r[15] == i+1)
    for s in loop(analyze, 133, 156, {**a, 15: regs}, memory):
        require(s.path, s.mem["scratch"] == z.Store(scratch, count, 1), s.r[16] == 1, s.r[13] == 0)
    target, dst, tag, value, changed, pending = z.Ints("target dst tag value changed pending")
    for start, end, reg in ((484, 515, 71), (515, 547, 72)):
        before = {**a, reg: target, 73: dst, 74: tag, 75: value, 16: pending}
        flag = scratch[count+target]
        for s in loop(analyze, start, end, before, memory, target >= 0, target <= count,
                      z.Or(changed == 0, changed == 1), z.Implies(target < count, z.Or(flag == 0, flag == 1))):
            if s.calls:
                ((symbol, (row, n, to, src, d, t, v)),) = s.calls
                if symbol != merge or row[0].name != "facts":
                    raise ValueError(s.calls)
                require(s.path, target < count, row[0].offset == 0, row[1] == count*stride,
                        n == regs, to == target, src == pc, d == dst, t == tag, v == value)
            else:
                require(s.path, target == count)
            enqueue = z.And(target < count, changed == 1, flag == 0)
            require(s.path, s.r[16] == pending + z.If(enqueue, 1, 0),
                    s.mem["scratch"] == z.If(enqueue, z.Store(scratch, count+target, 1), scratch))
    for s in loop(analyze, 156, 547, {**a, 16: pending}, memory, pending > 0,
                  scratch[count+pc] == 0, fuel > 0):
        require(s.path, s.r[16] == pending, s.mem["scratch"] == scratch, s.r[6] == fuel-1)
    for s in loop(analyze, 547, 156, a, memory, pc < count):
        require(s.path, s.r[13] == z.If(pc+1 == count, 0, pc+1))
    for s in cases(analyze, 156, None, {**a, 16: z.IntVal(0)}, memory):
        require(s.path, s.result[0] == 0, s.result[1] == fuel)


def decisions():
    live, op, known = z.Ints("live op known")
    args = (live, op, known)
    for symbol in ("emitter::rewrite::select", "emitter::rewrite::classify"):
        for s in cases(symbol, 0, None, dict(enumerate(args)), {}):
            require(s.path, s.result == s.invoke(symbol, args))


buffer, output = array("buffer"), array("output")
cursor = z.Int("cursor")
e = {1: span("output", capacity), 4: span("bindings", 2*slots), 5: a[4],
     8: span("buffer", capacity), 9: slots, 12: Ptr("fuel"), 14: Ptr("cursor"),
     84: a[0], 91: at, 93: pc, 94: stride}
emem = dict(memory, buffer=buffer, output=output, bindings=bindings, cursor=cursor, fuel=fuel)


def emission():
    x, y, w = [image[at+j] for j in (2, 3, 4)]
    cond = base + 1 + 2*x
    concrete = z.Int("concrete")
    for op, arity in opcodes.items():
        domain = [at < size, image[at] == op, image[at+1] == arity]
        if op == 1:
            domain += [bindings[y] == 1]
        if op == 7:
            domain += [z.Implies(facts[cond] == 1, facts[cond+1] == concrete)]
        for s in loop(emit, 305, 305, e, emem, *domain):
            (charge, (budget, cost)), (append, (dest, pos, (ptr, length), gas)) = s.calls
            if (charge, append, budget, dest[0].name, pos, gas) != (
                    "emitter::charge", "emitter::append", Ptr("fuel"), "buffer", Ptr("cursor"), Ptr("fuel")):
                raise ValueError(s.calls)
            require(s.path, cost == 1, dest[0].offset == 0, dest[1] == capacity,
                    s.r[91] == at+2+arity, s.r[93] == pc+1)
            if ptr.name == "image":
                require(s.path, ptr.offset == at, length == arity+2)
                if op == 1:
                    require(s.path, facts[base] == 0)
            else:
                if op == 1:
                    expected = (0, 2, x, bindings[slots+y])
                elif op == 7:
                    expected = (6, 1, z.If(concrete != 0, y, w))
                    require(s.path, facts[cond] == 1)
                else:
                    raise ValueError("unexpected rewrite")
                words = s.load(ptr)
                require(s.path, facts[base] != 0, length == len(expected),
                        *(u == v for u, v in zip(words, expected, strict=True)))


def publication():
    record = z.Int("record")
    args = {0: e[8], 1: e[14], 2: a[0], 3: e[12], 5: i}
    for s in loop("emitter::append", 19, 19, args, emem, i < size):
        require(s.path, s.mem["buffer"] == z.Store(buffer, cursor, image[i]),
                s.mem["cursor"] == cursor+1, s.r[5] == i+1)
    for s in cases("emitter::append", 19, None, args, emem, i == size):
        require(s.path, s.result == 0)
    for s in loop(emit, 305, 141, {**e, 89: record, 18: z.IntVal(0)}, emem, at == size):
        require(s.path, s.mem["buffer"] == z.Store(buffer, record, cursor-record-1), s.r[18] == 1)
    for s in loop(emit, 612, 630, {**e, 17: Ptr("variants")}, dict(emem, variants=z.IntVal(1))):
        require(s.path, s.mem["buffer"] == z.Store(buffer, 2, 1), s.r[19] == 0)
    for s in loop(emit, 630, 630, {**e, 19: i}, emem, i < cursor):
        require(s.path, s.mem["output"] == z.Store(output, i, buffer[i]), s.r[19] == i+1)
    for s in cases(emit, 630, None, {**e, 19: cursor}, emem):
        require(s.path, s.result[0] == 0, s.result[1] == cursor, s.mem["output"] == output)


def stores(arr, index, *values):
    for j, v in enumerate(values):
        arr = z.Store(arr, index+j, v)
    return arr


def slices(s, actual, expected):
    for (p, length), (q, n) in zip(actual, expected, strict=True):
        if p.name != q.name:
            raise ValueError((p, q))
        require(s.path, p.offset == q.offset, length == n)


packet, memo, program = array("packet"), array("memo"), array("program")
total = 5 + size + 3*slots
m = 1 + 2*slots
req = span("packet", total)
words = span("program", slots)
resources = (req, e[1], e[8], span("memo", m), e[4], a[4], a[5])
layout = (size >= 5+slots, size <= 1024, slots >= 0, slots <= 32,
          packet[0] == 1, packet[1] == 1000000, packet[2] == 1,
          packet[3] == size, packet[4] == slots, packet[6] == slots,
          packet[8] == regs, packet[9] == count, regs >= 0, count > 0)


def template():
    prep = "template::prepare"
    comp = "template::compile"
    args = {0: a[0], 1: req, 3: slots, 4: i, 5: 5+size, 6: total, 7: Ptr("header"), 8: i}
    header = (1, 1000000, 1, size, slots)
    mem = dict(emem, packet=packet, program=program, header=header)
    for s in loop(prep, 0, 48, args, mem, *layout, image[0] == 1, image[1] == slots):
        require(s.path, s.r[3] == slots, s.r[4] == 0)
    for s in loop(prep, 48, 48, args, mem, i < slots, image[5+i] == 0):
        require(s.path, s.r[4] == i+1, s.mem["packet"] == packet)
    for s in loop(prep, 48, 85, args, mem, i == slots):
        require(s.path, s.r[5] == 5+size, s.r[6] == total, s.r[8] == 0,
                *(x == y for x, y in zip(s.mem["header"], header, strict=True)))
    for j in range(5):
        for s in loop(prep, 85, 85, {**args, 8: z.IntVal(j)}, dict(mem, header=stores(array("h"), 0, *header))):
            require(s.path, s.mem["packet"] == z.Store(packet, j, header[j]), s.r[8] == j+1)
    for s in loop(prep, 85, 102, args, mem, i == 5):
        require(s.path, s.r[8] == 0)
    for s in loop(prep, 102, 102, args, mem, i < size):
        require(s.path, s.mem["packet"] == z.Store(packet, 5+i, image[i]), s.r[8] == i+1)
    for s in loop(prep, 102, 125, args, mem, i == size):
        require(s.path, s.r[4] == 0)
    for s in loop(prep, 125, 125, args, mem, i < slots):
        require(s.path, s.mem["packet"] == stores(packet, 5+size+3*i, i, 1, 0), s.r[4] == i+1)
    for s in cases(prep, 125, None, args, mem, i == slots):
        require(s.path, s.result[0] == 0, s.result[1] == total)

    sizes = [total, capacity, m, 2*slots, count*stride]
    work = sum(sizes)+2*count+z.Int("extra")
    args = {0: req, 1: words, 2: e[1], 3: span("work", work)}
    for s in loop(comp, 0, 194, args, mem, *layout, capacity >= 0, z.Int("extra") >= 0):
        require(s.path, s.r[5] == size, s.r[6] == slots, s.r[22] == 0)
        slices(s, [s.r[k] for k in (12, 14, 16, 18, 20, 21)],
               [(Ptr("work", sum(sizes[:j])), n) for j, n in enumerate(sizes+[work-sum(sizes)])])
    # Rename disjoint slices to separate arrays.
    args.update({5: size, 6: slots, 12: span("buffer", total), 22: i, 23: i})
    for s in loop(comp, 194, 194, args, mem, i < total):
        require(s.path, s.mem["buffer"] == z.Store(buffer, i, packet[i]), s.r[22] == i+1)
    for s in loop(comp, 194, 217, args, mem, i == total):
        require(s.path, s.r[23] == 0)
    for s in loop(comp, 217, 217, args, mem, i < slots):
        require(s.path, s.mem["buffer"] == z.Store(buffer, 7+size+3*i, program[i]), s.r[23] == i+1)
    args.update(dict(zip((12, 2, 14, 16, 18, 20, 21), resources)))
    for s in cases(comp, 217, None, args, mem, i == slots):
        ((symbol, operands),) = s.calls
        if symbol != emit:
            raise ValueError(symbol)
        slices(s, operands, resources)
        require(s.path, s.result[0] == 0, s.result[1] == z.Int("remaining"))


def initialization():
    init = "emitter::initialize"
    mem = dict(emem, packet=packet, memo=memo)
    args = {0: req, 1: resources[3], 2: slots, 3: Ptr("fuel"), 5: 5+size, 6: slots, 7: i, 8: at}
    for s in loop(init, 0, 37, args, mem, *layout):
        require(s.path, s.mem["memo"] == z.Store(memo, 0, 5), s.r[5] == 5+size,
                s.r[6] == slots, s.r[7] == 0)
    for s in loop(init, 37, 37, args, mem, i < slots):
        require(s.path, s.mem["memo"] == z.Store(z.Store(memo, 1+i, 0), 1+slots+i, 0), s.r[7] == i+1)
    for s in loop(init, 37, 59, args, mem, i == slots):
        require(s.path, s.r[8] == 5+size)
    for s in loop(init, 59, 59, args, mem, at < total, packet[at] == i,
                  packet[at+1] == 1, packet[10+i] == 0):
        require(s.path, s.mem["memo"] == z.Store(z.Store(memo, 1+i, 1), 1+slots+i, packet[at+2]),
                s.r[8] == at+3)
    for s in cases(init, 59, None, args, mem, at == total):
        require(s.path, s.result == 0)
    args = {**e, 3: resources[3], 82: z.IntVal(0), 85: slots, 86: i}
    for s in loop(emit, 179, 179, args, mem, i < slots):
        require(s.path, s.r[86] == i+1,
                s.mem["bindings"] == z.Store(z.Store(bindings, i, memo[1+i]), slots+i, memo[1+slots+i]))


opt = "optimizer::specialize"
fixed, policy, pending = z.Ints("fixed policy pending")
graph = {0: policy, 1: span("packet", size+3), 2: span("output", size), 3: span("buffer", size),
         7: a[5], 9: fixed, 10: fuel, 11: size, 12: count, 13: i, 14: pending}
gmem = dict(emem, packet=packet)


def optimize():
    for s in loop(opt, 0, 175, graph, gmem, policy != 0, size >= 10, count > 0, size >= 6+4*count,
                  packet[0] == 3, packet[1] == fixed, packet[2] == fuel, packet[3] == 4,
                  packet[4] == count, packet[5] == 0, fuel >= size):
        require(s.path, s.r[9] == fixed, s.r[10] == fuel-size, s.r[11] == size,
                s.r[12] == count, s.r[13] == 0)
    for s in loop(opt, 175, 175, graph, gmem, i < size):
        require(s.path, s.mem["buffer"] == z.Store(buffer, i, packet[3+i]), s.r[13] == i+1)
    for s in loop(opt, 175, 210, graph, gmem, i == size):
        require(s.path, s.mem["buffer"] == stores(buffer, 2, 1, fixed), s.r[13] == 0)
    for start in (210, 440):
        for s in loop(opt, start, start, graph, gmem, i < count):
            require(s.path, s.mem["scratch"] == z.Store(scratch, i, 0), s.r[13] == i+1)
    for start, end in ((210, 224), (224, 281), (281, 440), (595, 649)):
        for s in loop(opt, start, end, graph, gmem, i == count, fuel >= size):
            require(s.path, s.r[13] == 0)
    k = 6+4*i
    op, dst, arg, lit = [buffer[k+j] for j in range(4)]
    for s in loop(opt, 224, 224, graph, gmem, i < count):
        marked = z.If(z.Or(op == 3, op == 4), z.Store(scratch, arg, 1), scratch)
        require(s.path, s.mem["scratch"] == z.If(op == 3, z.Store(marked, lit, 1), marked),
                s.r[13] == i+1)
    fold = z.And(z.Or(op == 1, z.And(op == 2, policy != 2)), arg == 0)
    value = z.If(op == 1, z.If(fixed == lit, 1, 0), z.If(fixed != lit, 1, 0))
    branch = z.And(i+1 < count, scratch[i+1] == 0, buffer[k+4] == 3, buffer[k+5] == dst)
    target = z.If(value == 1, buffer[k+6], buffer[k+7])
    literal = stores(buffer, k, 5, dst, 0, value)
    jump = stores(literal, k+4, 4, 0, target, 0)
    for s in loop(opt, 281, 281, graph, gmem, i < count):
        require(s.path, s.r[13] == i+1,
                s.mem["buffer"] == z.If(fold, z.If(branch, jump, literal), buffer))
    for s in loop(opt, 440, 468, graph, gmem, i == count):
        require(s.path, s.mem["scratch"] == z.Store(z.Store(scratch, 0, 1), count, 0), s.r[14] == 1)
    for s in loop(opt, 595, 595, graph, gmem, i < count):
        require(s.path, s.r[13] == i+1,
                s.mem["buffer"] == z.If(scratch[i] == 0, stores(buffer, k, 7, 0, 0, 0), buffer))
    for s in loop(opt, 649, 649, graph, gmem, i < size):
        require(s.path, s.mem["output"] == z.Store(output, i, buffer[i]), s.r[13] == i+1)
    for s in cases(opt, 649, None, graph, gmem, i == size):
        require(s.path, s.result[0] == 0, s.result[1] == size)


def reachability():
    top = pending-1
    here = scratch[count+top]
    k = 6+4*here
    op = buffer[k]
    first = z.If(z.Or(op == 3, op == 4), buffer[k+2], here+1)
    other = buffer[k+3]

    def push(q, n, dest, edge):
        needed = z.And(edge, q[dest] == 0)
        updated = z.Store(z.Store(q, dest, 1), count+n, dest)
        return z.If(needed, updated, q), n + z.If(needed, 1, 0)

    q, n = push(scratch, top, first, z.And(op != 6, op != 7, first < count))
    q, n = push(q, n, other, op == 3)
    for s in loop(opt, 468, 468, graph, gmem, pending > 0, fuel > 0):
        require(s.path, s.r[10] == fuel-1, s.mem["scratch"] == q, s.r[14] == n)
    for s in loop(opt, 468, 595, graph, gmem, pending == 0):
        require(s.path, s.r[13] == 0)


def projection():
    work = z.Int("work_size")
    args = (a[0], words, e[1], span("work", work))
    for tag in (1, 2, 4):
        for s in cases("projection::project", 0, None, dict(enumerate((z.IntVal(tag), *args))),
                       gmem, work >= 1125):
            symbol, actual = s.calls[-1]
            if symbol != ("projection::bind" if tag == 4 else "template::compile"):
                raise ValueError(s.calls)
            if tag == 1:
                ((prep, operands), _) = s.calls
                if prep != "template::prepare":
                    raise ValueError(prep)
                slices(s, operands, [a[0], span("work", 1125)])
                slices(s, actual, [span("work", total), words, e[1], (Ptr("work", 1125), work-1125)])
            else:
                slices(s, actual, args)
            require(s.path, s.result[0] == 0, s.result[1] == z.Int("remaining"))
    copy = "projection::copy_words"
    for s in loop(copy, 0, 1, dict(enumerate((a[0], e[1]))), gmem):
        require(s.path, s.r[2] == 0)
    for s in loop(copy, 1, 1, {0: a[0], 1: e[1], 2: i}, gmem, i < size):
        require(s.path, s.mem["output"] == z.Store(output, i, image[i]), s.r[2] == i+1)
    for s in cases(copy, 1, None, {0: a[0], 1: e[1], 2: size}, gmem):
        require(s.path, s.result == 0)
    n = z.Int("graph_size")
    args = (span("packet", n), a[0], e[1], span("work", work))
    for tag in (1, 4):
        used = total if tag == 1 else size
        for s in cases("projection::bind", 0, None, dict(enumerate(args)),
                       dict(gmem, work=array("work")), packet[0] == 4, packet[2] == 0, packet[1] == count,
                       image[0] == tag, n >= 10, size >= 5, work >= 3*n+111+2*count+size,
                       capacity >= 3+n+used):
            (prepare, operands), (copy1, src), (optimizer, call), (copy2, dst), (copy3, data) = s.calls
            if (prepare, copy1, optimizer, copy2, copy3) != (
                    "template::prepare" if tag == 1 else copy, copy, opt, copy, copy):
                raise ValueError(s.calls)
            split = 3*n+6+2*count
            slices(s, operands, (a[0], (Ptr("work", split), work-split)))
            slices(s, src, (args[0], (Ptr("work", 3), n)))
            lengths = (n+3, n, n, 1, 1, 1, 2*count)
            slices(s, call[1:], [(Ptr("work", sum(lengths[:j])), k) for j, k in enumerate(lengths)])
            slices(s, dst, ((Ptr("work", n+3), n), (Ptr("output", 3), capacity-3)))
            slices(s, data, ((Ptr("work", split), used), (Ptr("output", 3+n), capacity-3-n)))
            require(s.path, call[0] == 1, s.mem["work"] == stores(array("work"), 0, 3,
                    2 if tag == 1 else 4, 1000000), s.mem["output"] == stores(output, 0, 5, n, used),
                    s.result[0] == 0, s.result[1] == 3+n+used)


def connection():
    for s in cases("emitter::charge", 0, None, {0: Ptr("fuel"), 1: i}, emem):
        require(s.path, s.result == z.If(fuel >= i, 1, 0), s.mem["fuel"] == z.If(fuel >= i, fuel-i, fuel))
    args = {0: e[8], 1: e[14], 2: a[0], 3: e[12]}
    for s in loop("emitter::append", 0, 19, args, emem, size <= capacity-cursor):
        require(s.path, s.r[5] == 0, s.mem["cursor"] == cursor)
    for s in cases("emitter::image_length", 0, None, {0: req, 1: z.IntVal(5)}, gmem):
        require(s.path, s.result == packet[3])
    args = {0: a[0], 1: a[1], 2: a[2], 3: a[4], 4: a[5], 5: fuel}
    for s in cases("analysis::bta_analyze", 0, None, args, memory):
        ((symbol, operands),) = s.calls
        if symbol != analyze:
            raise ValueError(symbol)
        slices(s, operands[:3]+operands[4:6], [args[i] for i in range(5)])
        require(s.path, operands[3][1] == 0, operands[6] == fuel,
                s.result[0] == 0, s.result[1] == z.Int("remaining"))
    for s in loop(analyze, 0, 70, a, memory, image[1] == slots, image[2] == a[9],
                  image[3] == regs, image[4] == count, count > 0, regs >= 0):
        require(s.path, s.r[8] == slots, s.r[9] == a[9], s.r[10] == regs, s.r[11] == count,
                s.r[12] == stride, s.r[13] == 0, s.r[14] == 5+slots)
    mem = dict(gmem, memo=memo, variants=z.IntVal(1))
    for s in loop(emit, 0, 141, dict(enumerate(resources)), mem, *layout):
        (init, operands), (one, header), (two, body) = s.calls
        if (init, one, two) != ("emitter::initialize", "emitter::append", "emitter::append"):
            raise ValueError(s.calls)
        slices(s, operands[:2], [req, resources[3]])
        slices(s, [header[0], body[0], body[2]], [e[8], e[8], req])
        if (header[1], body[1]) != (s.r[14], s.r[14]):
            raise ValueError("cursor alias")
        require(s.path, operands[2] == slots, s.r[9] == slots, s.r[10] == m, s.r[18] == 0,
                s.load(s.r[14]) == 0, s.load(s.r[17]) == 1, header[2][1] == 3,
                *(u == v for u, v in zip(s.load(header[2][0]), (2, total, 0), strict=True)))
    args = {**e, 0: req, 3: resources[3], 6: a[5], 10: m, 17: Ptr("variants"), 18: z.IntVal(0)}
    for s in loop(emit, 141, 179, args, mem, *layout, memo[0] == 5):
        require(s.path, s.r[82] == 0, s.r[85] == slots, s.r[86] == 0)
        slices(s, [s.r[84]], [(Ptr("packet", 5), size)])
    for s in loop(emit, 179, 305, {**args, 85: slots, 86: slots}, mem, image[3] == regs):
        (bta, operands), (one, placeholder), (two, header) = s.calls
        if (bta, one, two) != ("analysis::bta_analyze", "emitter::append", "emitter::append"):
            raise ValueError(s.calls)
        slices(s, operands[:-1], [a[0], span("bindings", slots), (Ptr("bindings", slots), slots), a[4], a[5]])
        slices(s, [placeholder[0], header[0], header[2]], [e[8], e[8], span("image", 5+slots)])
        if (placeholder[1], header[1]) != (e[14], e[14]):
            raise ValueError("cursor alias")
        require(s.path, s.r[89] == cursor, placeholder[2][1] == 1, s.r[91] == 5+slots,
                s.r[93] == 0, s.r[94] == stride)
    for s in loop(emit, 141, 612, {**args, 18: z.IntVal(1)}, mem):
        require(s.path, s.mem["buffer"] == buffer)


def closure():
    # Pointwise tag normalization and change detection. A change to this
    # cell forces the row-level OR, even if other cells are unchanged.
    old, tag, v, w, live, queued = z.Ints("old tag v w live queued")
    lose = z.And(old == 1, z.Or(tag == 0, v != w))
    changed = z.Or(live == 0, lose)
    new = z.If(live == 0, tag, z.If(lose, 0, old))
    new_value = z.If(live == 0, w, z.If(lose, 0, v))
    require((z.Or(old == 0, old == 1), z.Or(tag == 0, tag == 1), z.Or(live == 0, live == 1)),
            z.Or(new == 0, new == 1),
            z.Implies(z.Not(changed), z.And(live == 1, new == old, new_value == v)))
    # No operation can write outside its row. In particular a self edge
    # reads both source words before storing either of them.
    require((i >= 0, i < regs), 1+2*i > 0, 2+2*i < stride)
    require((pc >= 0, pc < count, regs >= 0), base >= 0, base+2*regs < count*stride)
    # Disjointness for backward, self and forward merges.
    target, j = z.Ints("target j")
    to = target*stride
    require((regs >= 0, target < pc), to+2*regs < base)
    require((j >= 0, j < i, target == pc), to+2*j+2 < base+2*i+1)
    # The two scratch regions are disjoint, including on self edges.
    require((pc >= 0, pc < count, target >= 0, target < count),
            pc < count+target, count+target < 2*count)
    # Delta of the flag count under a single enqueue (including duplicate edges).
    rest = z.Int("other_flags")
    delta = z.If(z.And(changed, queued == 0), 1, 0)
    require((z.Or(queued == 0, queued == 1), pending == rest+queued),
            pending+delta == rest+z.If(changed, 1, queued))


if __name__ == "__main__":
    for proof in (join, transfer, worklist, decisions, emission, publication, template, initialization,
                  optimize, reachability, projection, connection, closure):
        proof()
        print(f"PASS {proof.__name__} ({checked} paths cumulative)", flush=True)
