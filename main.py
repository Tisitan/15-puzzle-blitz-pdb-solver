"""Exact distances for batches of solvable 4 by 4 sliding puzzles."""

import os


GROUPS = ((1, 2, 3, 6, 7), (4, 8, 11, 12, 15), (5, 9, 10, 13, 14))
FLIP = tuple((p % 4) * 4 + p // 4 for p in range(16))
ADJ = tuple(tuple(q for q in (p - 4, p - 1, p + 1, p + 4)
                  if 0 <= q < 16 and abs(q % 4 - p % 4) <= 1)
            for p in range(16))
SMALL_LIMIT = 20


def manhattan(p, q):
    return abs(p // 4 - q // 4) + abs(p % 4 - q % 4)


def small_solution(board):
    """Try inexpensive Manhattan contours before loading any tables."""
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


def prepare():
    from binascii import a2b_base64
    from zlib import decompress

    # For a given arrangement of five tiles, each blank position
    # selects an excess cost over Manhattan distance. A code represents
    # a vector of 16 such costs. Occupied cells are don't-cares.
    # Rare vectors are rounded down to a constant across all blanks.
    with open(os.path.join(os.path.dirname(__file__), 'patterns.txt'), 'rb') as f:
        data = decompress(a2b_base64(f.read()))
    tables = []
    groups = [None] * 16
    pos = 0
    for i, group in enumerate(GROUPS):
        codes = data[pos:pos + (1 << 20)]
        pos += 1 << 20
        rows = tuple(data[pos + z:pos + 4096:16] for z in range(16))
        pos += 4096
        tables.append((codes, rows))
        for s, t in enumerate(group):
            groups[t] = i, 4 * s
    moves = []
    for z in range(16):
        row = []
        for p in ADJ[z]:
            updates = [None]
            for t in range(1, 16):
                i, s = groups[t]
                j, r = groups[FLIP[t - 1] + 1]
                codes, rows = tables[i]
                mirror, other = tables[j]
                step = manhattan(z, t - 1) - manhattan(p, t - 1)
                updates.append((i, (z - p) << s, codes, rows[p], j + 3,
                                (FLIP[z] - FLIP[p]) << r, mirror, other[FLIP[p]], step))
            row.append((p, updates))
        moves.append(row)
    return tables, continuations(moves)


def continuations(moves):
    # Twelve slides around one 2x2 square restore it. Seven can be
    # replaced by five in reverse, and for six we keep the clockwise
    # path. Among shortest paths, one maximizing clockwise signed
    # area cannot contain the discarded six-slide direction.
    states = {}

    def link(z, prev, turn, length):
        key = z, prev, turn, length
        if key in states:
            return states[key]
        result = states[key] = []
        for p, updates in moves[z]:
            if p == prev:
                continue
            if prev == 16 or p + prev == 2 * z:
                child = link(p, z, 0, 1)
            else:
                direction = ((z % 4 - prev % 4) * (p // 4 - z // 4)
                             - (z // 4 - prev // 4) * (p % 4 - z % 4))
                n = length + 1 if direction == turn else 2
                if n >= 7 or (n == 6 and direction < 0):
                    continue
                child = link(p, z, direction, n)
            result.append((p, updates, child))
        result.sort(key=lambda edge: edge[0] + prev != 2 * z)
        return result

    return [link(z, 16, 0, 0) for z in range(16)]


def solve(board, tables, choices):
    blank = board.index(0)
    keys = []
    costs = []
    bounds = []
    base = sum(manhattan(i, t - 1) for i, t in enumerate(board) if t)
    for reflected in (False, True):
        total = base
        z = FLIP[blank] if reflected else blank
        for group, (codes, rows) in zip(GROUPS, tables):
            positions = [(FLIP[board.index(FLIP[t - 1] + 1)]
                          if reflected else board.index(t)) for t in group]
            key = sum(p << (4 * k) for k, p in enumerate(positions))
            cost = rows[z][codes[key]]
            keys.append(key)
            costs.append(cost)
            total += cost
        bounds.append(total)

    # Remember which branch got deepest for a few moves near the root.
    # This affects order only. A leading 1 distinguishes path lengths.
    priority = {}
    deepest = 0

    def visit(z, edges, left, h, k, prefix, keys=keys, costs=costs, board=board):
        nonlocal deepest
        if not h:
            return True
        if left < deepest:
            deepest = left
        if prefix:
            edges = priority.get(prefix, edges)
            best, preferred = left, None
        left -= 1
        for p, updates, following in edges:
            tile = board[p]
            i, dx, db, row, j, dy, mirror, other, step = updates[tile]
            # A group not containing the tile sees a reversible, free
            # blank move, so only these two pattern values can change.
            old_key = keys[i]
            x = old_key + dx
            u = row[db[x]]
            old_cost = costs[i]
            direct = h + step - old_cost + u
            if direct > left:
                continue
            mirror_key = keys[j]
            y = mirror_key + dy
            v = other[mirror[y]]
            mirror_cost = costs[j]
            reflected = k + step - mirror_cost + v
            if reflected > left:
                continue
            keys[i], costs[i] = x, u
            keys[j], costs[j] = y, v
            board[z] = tile
            if not prefix:
                if visit(p, following, left, direct, reflected, 0):
                    return True
            else:
                saved = deepest
                deepest = left + 1
                child = 16 * prefix + p if left > boundary else 0
                if visit(p, following, left, direct, reflected, child):
                    return True
                if deepest < best:
                    best, preferred = deepest, (p, updates, following)
                if saved < deepest:
                    deepest = saved
            board[p] = tile
            keys[i], costs[i] = old_key, old_cost
            keys[j], costs[j] = mirror_key, mirror_cost
        if prefix and preferred and preferred[0] != edges[0][0]:
            priority[prefix] = [preferred] + [e for e in edges if e[0] != preferred[0]]
        return False

    # Every excess is even. Manhattan parity changes with each slide,
    # so there is no possible solution between successive contours.
    bound = max(bounds)
    while True:
        boundary = bound - 6
        deepest = bound + 1
        if visit(blank, choices[blank], bound, *bounds, 1):
            return bound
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
