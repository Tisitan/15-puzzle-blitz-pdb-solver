"""Exact distances for batches of solvable 4 by 4 sliding puzzles."""

import gc
import os
from itertools import combinations, permutations
from operator import itemgetter


GROUPS = ((1, 2, 3, 4, 6), (5, 9, 10, 13, 14), (7, 8, 11, 12, 15))
FLIP = tuple((p % 4) * 4 + p // 4 for p in range(16))
ADJ = tuple(tuple(q for q in (p - 4, p - 1, p + 1, p + 4)
                  if 0 <= q < 16 and abs(q % 4 - p % 4) <= 1)
            for p in range(16))
EDGE = {pair: i for i, pair in enumerate((p, q) for p in range(16) for q in ADJ[p])}
SMALL_LIMIT = 24


def manhattan(p, q):
    return abs(p // 4 - q // 4) + abs(p % 4 - q % 4)


def small_solution(board):
    """Try inexpensive Manhattan contours before constructing any tables."""
    distance = sum(manhattan(i, t - 1) for i, t in enumerate(board) if t)
    if distance > SMALL_LIMIT:
        return None

    def visit(z, prev, left, h):
        if not h:
            return True
        for p in ADJ[z]:
            if p == prev:
                continue
            tile = board[p]
            new = h + manhattan(z, tile - 1) - manhattan(p, tile - 1)
            if new < left:
                board[z] = tile
                if visit(p, z, left - 1, new):
                    return True
                board[p] = tile
        return False

    blank = board.index(0)
    for bound in range(distance, SMALL_LIMIT + 1, 2):
        if visit(blank, 16, bound, distance):
            return bound
    board[blank] = 0
    return None


REFLECTIONS = (tuple(range(16)), FLIP, tuple(reversed(FLIP)), tuple(reversed(range(16))))


def geometry():
    # A vertex consists of occupied squares and a free component of the
    # blank. Both diagonal reflections preserve checkerboard parity.
    # The two low bits of each vertex number record these reflections.
    cells = [None] * 65536
    moves = [None] * 65536
    family = [None] * 65536
    layouts = []
    sides = ([], [])
    bits = [1 << p for p in range(16)]
    n = 0
    for positions in combinations(range(16), 5):
        a, b, c, d, e = positions
        mask = bits[a] | bits[b] | bits[c] | bits[d] | bits[e]
        if cells[mask] is not None:
            continue
        ids = cells[mask] = [None] * 16
        free = 65535 ^ mask
        side = sides[(mask & 0x5a5a).bit_count() % 2]
        while free:
            area = free & -free
            while True:
                around = ((area & 0x7777) << 1 | (area & 0xeeee) >> 1 |
                          area << 4 | area >> 4)
                expanded = area | (around & free)
                if expanded == area:
                    break
                area = expanded
            free ^= area
            while area:
                bit = area & -area
                ids[bit.bit_length() - 1] = n
                area ^= bit
            side.append(n >> 2)
            n += 4
        rows = [[None] * 48 for _ in range(4)]
        layouts.append((positions, mask, rows, ids))
        moves[mask] = rows[0]
        family[mask] = rows
        for k in range(1, 4):
            flip = REFLECTIONS[k]
            other = (bits[flip[a]] | bits[flip[b]] | bits[flip[c]] |
                     bits[flip[d]] | bits[flip[e]])
            if cells[other] is not None:
                continue
            cells[other] = [None if ids[p] is None else ids[p] + k for p in flip]
            moves[other] = rows[k]
            family[other] = rows[k], rows[k ^ 1], rows[k ^ 2], rows[k ^ 3]

    # Sort tiles in the representative's coordinates. A slide shuffles
    # the 120 assignments according to its change of position order.
    ranks = {perm: i for i, perm in enumerate(permutations(range(5)))}
    shuffles = {}

    def shuffle(indices):
        if indices not in shuffles:
            reorder = itemgetter(*indices)
            order = tuple(ranks[reorder(labels)] for labels in ranks)
            low = bytes(16 + r for r in order)
            high = bytes(136 + r for r in order)
            shuffles[indices] = order, low + high, high + low
        return shuffles[indices]

    cross = []
    for i in range(5):
        temp = []
        for j in range(5):
            indices = list(range(5))
            indices.insert(j, indices.pop(i))
            temp.append(shuffle(tuple(indices)))
        cross.append(temp)
    identity = cross[0][0][0]
    direct = [[] for _ in range(n // 4)]
    shifted = [[] for _ in direct]
    turning = [[] for _ in direct]
    edges = {(p, q): tuple(EDGE[f[p], f[q]] for f in REFLECTIONS) for p, q in EDGE}
    forward = [[(q, edges[p, q], edges[q, p], bits[p] | bits[q], bits[q] - 2 * bits[p])
                for q in ADJ[p]] for p in range(16)]
    for positions, mask, rows, ids in layouts:
        r0, r1, r2, r3 = rows
        for i, p in enumerate(positions):
            for q, edge, reverse, toggle, between in forward[p]:
                a = ids[q]
                if a is None:
                    continue
                new = mask ^ toggle
                b = cells[new][p]
                u, v, turn = a >> 2, b >> 2, b & 3
                if turn:
                    # A change of representative can reorder all five tiles.
                    dest = list(positions)
                    dest[i] = q
                    flip = REFLECTIONS[turn]
                    indices = tuple(sorted(range(5), key=lambda k: flip[dest[k]]))
                    order, same, switched = shuffle(indices)
                    if turn == 1:
                        shifted[u].append((v, switched))
                    else:
                        turning[u].append((v, switched if turn == 3 else same))
                elif q < p:
                    continue
                elif mask & between:
                    j = i + (mask & between).bit_count()
                    order, first, _ = cross[i][j]
                    back, second, _ = cross[j][i]
                    shifted[u].append((v, first))
                    shifted[v].append((u, second))
                else:
                    order = back = identity
                    direct[u].append(v)
                    direct[v].append(u)
                d0, d1, d2, d3 = family[new]
                x, y, z, w = edge
                r0[x] = d0, order, b
                r1[y] = d1, order, b ^ 1
                r2[z] = d2, order, b ^ 2
                r3[w] = d3, order, b ^ 3
                if not turn:
                    x, y, z, w = reverse
                    d0[x] = r0, back, a
                    d1[y] = r1, back, a + 1
                    d2[z] = r2, back, a + 2
                    d3[w] = r3, back, a + 3
    return cells, moves, ranks, turning, direct, shifted, sides


def locate(positions, blank, cells, ranks):
    mask = sum(1 << p for p in positions)
    vertex = cells[mask][blank]
    flip = REFLECTIONS[vertex & 3]
    rank = ranks[tuple(sorted(range(5), key=lambda i: flip[positions[i]]))]
    return mask, vertex, rank


def distances(cells, ranks, turning, direct, shifted, sides):
    """Simultaneous breadth-first searches, one bit per goal per byte."""
    n = len(direct)
    reached = [0] * n
    lookup = [None] * n
    # One reflection swaps the two 120-byte halves. The other swaps
    # the nibbles within each byte.
    swap = bytes((x >> 4) | ((x & 15) << 4) for x in range(256))
    first = int.from_bytes(b'\x11' * 240)
    second, third = first << 1, first << 2
    full = first | second | third
    last = [0] * n
    counts = one, two, three = [0] * n, [0] * n, [0] * n
    unpack = int.from_bytes
    starts = []
    for k, group in enumerate(GROUPS):
        mask, goal, rank = locate([t - 1 for t in group], 15, cells, ranks)
        slot = rank + (goal & 1) * 120
        flag = 1 << (k + (goal & 2) * 2 + 8 * (239 - slot))
        starts.append(((mask & 0x5a5a).bit_count() % 2, goal >> 2, flag))

    # An edge changes checkerboard parity. Stagger the goal insertions
    # so all three searches update the same half of the graph each round.
    depth, remaining = 0, n
    while remaining:
        if depth < 2:
            for start, goal, flag in starts:
                if depth == start:
                    reached[goal] |= flag
                    lookup[goal] = reached[goal].to_bytes(256)
        for a in sides[depth % 2]:
            bits = reached[a]
            if bits == full:
                continue
            for b in direct[a]:
                bits |= reached[b]
            for b, order in shifted[a]:
                if labels := lookup[b]:
                    bits |= unpack(order.translate(labels))
            for b, order in turning[a]:
                if labels := lookup[b]:
                    bits |= unpack(order.translate(labels).translate(swap))
            if not bits:
                continue
            reached[a] = bits
            lookup[a] = bits.to_bytes(256)
            if bits == full:
                last[a] = depth
                remaining -= 1
            one[a] += bits & first
            two[a] += bits & second
            three[a] += bits & third
        depth += 1

    # Each vertex was processed at most ceil(depth/2) times. Recover
    # the first reachable depth from the final depth and visit count.
    if depth > 30:
        raise ArithmeticError("pattern counter overflow")
    low = [bytes(max(0, d + 2 - 2 * (x & 15)) for x in range(256))
           for d in range(depth)]
    high = [swap.translate(row) for row in low]
    tables = []
    for shift, ((start, _, _), count) in enumerate(zip(starts, counts)):
        table = [None] * (4 * n)
        for a, d in enumerate(last):
            # Each accumulator is a packed sum scaled by 2**shift.
            # Remove that factor just once after all the additions.
            data = (count[a] >> shift).to_bytes(240)
            lo = data.translate(low[d - start])
            hi = data.translate(high[d - start])
            slot = a * 4
            table[slot], table[slot + 1] = lo[:120], lo[120:]
            table[slot + 2], table[slot + 3] = hi[:120], hi[120:]
        tables.append(table)
    return tables


def prepare():
    # The slide graph stays live until the process exits.
    gc.disable()
    cells, moves, ranks, turning, direct, shifted, sides = geometry()
    tables = distances(cells, ranks, turning, direct, shifted, sides)
    gc.freeze()
    groups = [None] * 16
    for i, group in enumerate(GROUPS):
        for t in group:
            groups[t] = i
    # Link each move directly to its legal continuations.
    choices = [[[] for _ in range(17)] for _ in range(16)]
    for z in range(16):
        row = []
        for p in ADJ[z]:
            updates = [None]
            for t in range(1, 16):
                i, j = groups[t], groups[FLIP[t - 1] + 1]
                updates.append((i, EDGE[p, z], tables[i],
                                j + 3, EDGE[FLIP[p], FLIP[z]], tables[j]))
            row.append((p, updates, choices[p][z]))
        # Skip immediate reversals and favor straight moves on ties.
        choices[z][16] = row
        for prev in ADJ[z]:
            choices[z][prev].extend(sorted((e for e in row if e[0] != prev),
                                           key=lambda e: e[0] + prev != 2 * z))
    return cells, moves, ranks, tables, choices


def solve(board, cells, moves, ranks, tables, choices):
    """Keep a pattern's outgoing slides, permutation rank and distance."""
    blank = board.index(0)
    records = []
    bounds = []
    for reflected in (False, True):
        total = 0
        z = FLIP[blank] if reflected else blank
        for i, group in enumerate(GROUPS):
            positions = [(FLIP[board.index(FLIP[t - 1] + 1)]
                          if reflected else board.index(t)) for t in group]
            mask, vertex, rank = locate(positions, z, cells, ranks)
            cost = tables[i][vertex][rank]
            records.append((moves[mask], rank, cost))
            total += cost
        bounds.append(total)

    priority = {}
    deepest = 0

    def visit(z, edges, left, direct, mirror, prefix=0):
        nonlocal deepest
        if not direct:
            return True
        if left < deepest:
            deepest = left
        if prefix:
            edges = priority.get(prefix, edges)
            best, preferred = left, None
        left -= 1
        for p, updates, following in edges:
            tile = board[p]
            i, edge, db, j, flip, other = updates[tile]
            row, rank, cost = first = records[i]
            new, order, vertex = row[edge]
            x = order[rank]
            u = db[vertex][x]
            h = direct - cost + u
            if h > left:
                continue
            row2, rank2, cost2 = second = records[j]
            new2, order2, vertex2 = row2[flip]
            y = order2[rank2]
            v = other[vertex2][y]
            k = mirror - cost2 + v
            if k > left:
                continue
            # All other groups saw only a reversible free blank move.
            records[i] = new, x, u
            records[j] = new2, y, v
            board[z] = tile
            if not prefix:
                if visit(p, following, left, h, k):
                    return True
            else:
                saved = deepest
                deepest = left + 1
                child = 16 * prefix + p if left > boundary else 0
                if visit(p, following, left, h, k, child):
                    return True
                if deepest < best:
                    best, preferred = deepest, (p, updates, following)
                if saved < deepest:
                    deepest = saved
            board[p] = tile
            records[i], records[j] = first, second
        if prefix and preferred and preferred[0] != edges[0][0]:
            priority[prefix] = [preferred] + [e for e in edges if e[0] != preferred[0]]
        return False

    # Prioritize shallow branches that advanced far on the previous
    # contour. This only changes order, never the set of legal moves.
    bound = max(bounds)
    while True:
        boundary = bound - 6
        deepest = bound + 1
        if visit(blank, choices[blank][16], bound, *bounds, 1):
            return bound
        # Every slide flips Manhattan parity. Both pattern sums share
        # that parity, as does every solution.
        bound += 2


def main():
    source = os.getenv('MAKEFUN_INPUT_DIR', '/input')
    dest = os.getenv('MAKEFUN_OUTPUT_DIR', '/output')
    name = next(n for n in os.listdir(source) if n.endswith('.in'))
    with open(os.path.join(source, name), 'rb') as stream:
        data = list(map(int, stream.read().split()))
    args = None
    answers = []
    for i in range(1, len(data), 16):
        board = data[i:i+16]
        distance = small_solution(board) if args is None else None
        if distance is None:
            if args is None:
                args = prepare()
            distance = solve(board, *args)
        answers.append(str(distance))
    with open(os.path.join(dest, name[:-3] + '.out'), 'w', encoding='utf-8') as stream:
        stream.write('\n'.join(answers) + '\n')


if __name__ == '__main__':
    main()
