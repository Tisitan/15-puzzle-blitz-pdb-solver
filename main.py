"""Exact shortest-path solver for batches of solvable 15-puzzles."""

import posix

ADJ = (
    (1, 4), (0, 2, 5), (1, 3, 6), (2, 7),
    (0, 5, 8), (1, 4, 6, 9), (2, 5, 7, 10), (3, 6, 11),
    (4, 9, 12), (5, 8, 10, 13), (6, 9, 11, 14), (7, 10, 15),
    (8, 13), (9, 12, 14), (10, 13, 15), (11, 14),
)
MD = (
    (0, 1, 2, 3, 1, 2, 3, 4, 2, 3, 4, 5, 3, 4, 5, 6),
    (1, 0, 1, 2, 2, 1, 2, 3, 3, 2, 3, 4, 4, 3, 4, 5),
    (2, 1, 0, 1, 3, 2, 1, 2, 4, 3, 2, 3, 5, 4, 3, 4),
    (3, 2, 1, 0, 4, 3, 2, 1, 5, 4, 3, 2, 6, 5, 4, 3),
    (1, 2, 3, 4, 0, 1, 2, 3, 1, 2, 3, 4, 2, 3, 4, 5),
    (2, 1, 2, 3, 1, 0, 1, 2, 2, 1, 2, 3, 3, 2, 3, 4),
    (3, 2, 1, 2, 2, 1, 0, 1, 3, 2, 1, 2, 4, 3, 2, 3),
    (4, 3, 2, 1, 3, 2, 1, 0, 4, 3, 2, 1, 5, 4, 3, 2),
    (2, 3, 4, 5, 1, 2, 3, 4, 0, 1, 2, 3, 1, 2, 3, 4),
    (3, 2, 3, 4, 2, 1, 2, 3, 1, 0, 1, 2, 2, 1, 2, 3),
    (4, 3, 2, 3, 3, 2, 1, 2, 2, 1, 0, 1, 3, 2, 1, 2),
    (5, 4, 3, 2, 4, 3, 2, 1, 3, 2, 1, 0, 4, 3, 2, 1),
    (3, 4, 5, 6, 2, 3, 4, 5, 1, 2, 3, 4, 0, 1, 2, 3),
    (4, 3, 4, 5, 3, 2, 3, 4, 2, 1, 2, 3, 1, 0, 1, 2),
    (5, 4, 3, 4, 4, 3, 2, 3, 3, 2, 1, 2, 2, 1, 0, 1),
    (6, 5, 4, 3, 5, 4, 3, 2, 4, 3, 2, 1, 3, 2, 1, 0),
)
GROUPS = ((1, 3, 7, 6, 2), (4, 15, 11, 12, 8), (13, 5, 9, 10, 14))
FGROUPS = ((1, 9, 10, 6, 5), (13, 12, 11, 15, 14), (4, 2, 3, 7, 8))
FLIP = (0, 4, 8, 12, 1, 5, 9, 13, 2, 6, 10, 14, 3, 7, 11, 15)
CID = (0, 1, 14, 15, 3, 2, 13, 12, 4, 7, 8, 11, 5, 6, 9, 10)
FCID = (0, 3, 4, 5, 1, 2, 7, 6, 14, 13, 8, 9, 15, 12, 11, 10)
SMALL_LIMIT = 20
PAT_RAW_SIZE = 3164212
PAT_B64_SIZE = 451476

_db = None
_rows = None
_choices = None
_next_pv = None
_deepest = 0


def _read_file(path, size):
    fd = posix.open(path, posix.O_RDONLY)
    data = posix.read(fd, size)
    if len(data) == size:
        parts = [data]
        while chunk := posix.read(fd, size):
            parts.append(chunk)
        data = b''.join(parts)
    posix.close(fd)
    return data


def _write_file(path, payload):
    fd = posix.open(path, posix.O_WRONLY | posix.O_CREAT | posix.O_TRUNC, 0o644)
    view = memoryview(payload)
    written = 0
    total = len(payload)
    while written < total:
        written += posix.write(fd, view[written:])
    posix.close(fd)


def _small_visit(z, prev, left, h, board, adj, md):
    left -= 1
    mdz = md[z]
    for p in adj[z]:
        if p == prev:
            continue
        tile = board[p]
        nh = h + mdz[tile - 1] - md[p][tile - 1]
        if nh <= left:
            if left <= 2:
                return True
            board[z] = tile
            if _small_visit(p, z, left, nh, board, adj, md):
                return True
            board[p] = tile
    return False


def small_solution(board):
    """Try inexpensive Manhattan contours before loading pattern tables."""
    md = MD
    distance = 0
    for i, t in enumerate(board):
        if t:
            distance += md[i][t - 1]
    if distance > SMALL_LIMIT:
        return None
    if distance <= 2:
        return distance

    adj = ADJ
    blank = board.index(0)
    for bound in range(distance, SMALL_LIMIT + 1, 2):
        if _small_visit(blank, 16, bound, distance, board, adj, md):
            return bound
    board[blank] = 0
    return None


def _visit_off(z, edges, left, h, k, keys, costs, board, db):
    """Search off the principal variation with CPython 3.13 slot-0..15 hot locals."""
    global _deepest
    if left < _deepest:
        if left <= 2:
            # Pin the hottest loop locals to slots 9..15 for LOAD/STORE_FAST pairs.
            p = row = i = dx = j = dy = mrow = 0
            raise StopIteration
        _deepest = left
        upd = True
    else:
        upd = False
    left -= 1
    for p, row, fol in edges:
        edges = board[p]
        i, dx, row, step, mt = row[edges]
        ok = keys[i]
        dx = ok + dx
        row = row[db[dx]]
        oc = costs[i]
        d = h + step - oc + row
        if d <= left:
            j, dy, mrow = mt
            mk = keys[j]
            dy = mk + dy
            mrow = mrow[db[dy]]
            mc = costs[j]
            step = k + step - mc + mrow
            if step <= left:
                keys[i] = dx
                costs[i] = row
                keys[j] = dy
                costs[j] = mrow
                board[z] = edges
                if _visit_off(p, fol, left, d, step, keys, costs, board, db):
                    _next_pv[left] = p
                    upd = True
                board[p] = edges
                keys[i] = ok
                costs[i] = oc
                keys[j] = mk
                costs[j] = mc
    return upd


def _visit_pv(z, edges, left, h, k, keys, costs, board, db, pv):
    """Follow the deepest principal-variation move from the prior contour first."""
    global _deepest
    if left < _deepest:
        if left <= 2:
            p = row = i = dx = j = dy = mrow = 0
            raise StopIteration
        _deepest = left
        upd = True
    else:
        upd = False
    left -= 1
    pvp = pv[left]
    ordered = edges
    if pvp < 16 and edges and edges[0][0] != pvp:
        for e in edges:
            if e[0] == pvp:
                ordered = [e] + [x for x in edges if x[0] != pvp]
                break
    for p, row, fol in ordered:
        edges = board[p]
        i, dx, row, step, mt = row[edges]
        ok = keys[i]
        dx = ok + dx
        row = row[db[dx]]
        oc = costs[i]
        d = h + step - oc + row
        if d <= left:
            j, dy, mrow = mt
            mk = keys[j]
            dy = mk + dy
            mrow = mrow[db[dy]]
            mc = costs[j]
            step = k + step - mc + mrow
            if step <= left:
                keys[i] = dx
                costs[i] = row
                keys[j] = dy
                costs[j] = mrow
                board[z] = edges
                if p == pvp:
                    hit = _visit_pv(p, fol, left, d, step, keys, costs, board, db, pv)
                else:
                    hit = _visit_off(p, fol, left, d, step, keys, costs, board, db)
                if hit:
                    _next_pv[left] = p
                    upd = True
                board[p] = edges
                keys[i] = ok
                costs[i] = oc
                keys[j] = mk
                costs[j] = mc
    return upd


def solve(board):
    """Return exact shortest solution length using dual-mirror 5-5-5 IDA*."""
    global _next_pv, _deepest
    pos = [0] * 16
    md = MD
    base = 0
    for idx, t in enumerate(board):
        pos[t] = idx
        if t:
            base += md[idx][t - 1]
    blank = pos[0]
    db = _db
    flip = FLIP
    rows_by_g = _rows
    keys = []
    costs = []
    bounds = []
    for z, grps, cmap in ((blank, GROUPS, CID), (flip[blank], FGROUPS, FCID)):
        total = base
        for i, group in enumerate(grps):
            key = i << 20
            s = 0
            for t in group:
                key += cmap[pos[t]] << s
                s += 4
            cost = rows_by_g[i][z][db[key]]
            keys.append(key)
            costs.append(cost)
            total += cost
        bounds.append(total)

    h0, k0 = bounds
    if k0 > h0:
        rboard = [0] * 16
        for idx, t in enumerate(board):
            if t:
                rboard[flip[idx]] = flip[t - 1] + 1
        board = rboard
        blank = flip[blank]
        keys = keys[3:] + keys[:3]
        costs = costs[3:] + costs[:3]
        h0, k0 = k0, h0

    if h0 <= 2:
        return h0

    pv = [16] * 64
    root_edges = _choices[blank]
    bound = h0
    while True:
        _next_pv = [16] * 64
        _deepest = bound + 1
        try:
            _visit_pv(blank, root_edges, bound, h0, k0, keys, costs, board, db, pv)
        except StopIteration:
            return bound
        pv = [16, 16] + _next_pv
        bound += 2


def init(base_dir):
    """Load pattern tables and minimized exact canonical blank-walk DFA."""
    global _db, _rows, _choices
    import gc
    gc.disable()
    from binascii import a2b_base64
    from zlib import decompress

    raw = _read_file(base_dir + '/patterns.txt', PAT_B64_SIZE + 1)
    data = decompress(a2b_base64(raw), -15, PAT_RAW_SIZE)
    _db = data

    rows_by_g = []
    groups = [None] * 16
    roff = 3 << 20
    for i, group in enumerate(GROUPS):
        rows_by_g.append(tuple(tuple(data[roff + 256 * z:roff + 256 * (z + 1)]) for z in range(16)))
        roff += 4096
        for s, t in enumerate(group):
            groups[t] = (i, 4 * s)

    flip = FLIP
    cid = CID
    md = MD
    t_info = [None] * 15
    for t in range(1, 16):
        i, s = groups[t]
        j, r = groups[flip[t - 1] + 1]
        t_info[t - 1] = (i, s, j + 3, r, rows_by_g[i], rows_by_g[j], t - 1)

    edge_p = []
    edge_u = []
    for z in range(16):
        mdz = md[z]
        cz = cid[z]
        cfz = cid[flip[z]]
        for p in ADJ[z]:
            mdp = md[p]
            fp = flip[p]
            dz = cz - cid[p]
            dfz = cfz - cid[fp]
            updates = [None]
            for i, s, j3, r, ri, rj, tm1 in t_info:
                updates.append((
                    i, dz << s, ri[p], mdz[tm1] - mdp[tm1],
                    (j3, dfz << r, rj[fp]),
                ))
            edge_p.append(p)
            edge_u.append(tuple(updates))

    # Unpack minimized exact canonical blank-walk DFA without external struct module.
    mv = memoryview(data)
    hdr = mv[roff:roff + 36].cast('H')
    m_states = hdr[0]
    e_count = hdr[1]
    roots = hdr[2:18]
    doff = roff + 36
    degs = data[doff:doff + m_states]
    eoff = doff + m_states
    eids = data[eoff:eoff + e_count]
    coff = (eoff + e_count + 1) & ~1
    childs = mv[coff:coff + 2 * e_count].cast('H')

    nodes = [[] for _ in range(m_states)]
    ep = tuple(edge_p)
    eu = tuple(edge_u)
    it = zip(map(ep.__getitem__, eids), map(eu.__getitem__, eids), map(nodes.__getitem__, childs))
    nxt = it.__next__
    for nu, d in zip(nodes, degs):
        if d == 2:
            nu[:] = (nxt(), nxt())
        elif d == 3:
            nu[:] = (nxt(), nxt(), nxt())
        elif d == 1:
            nu.append(nxt())
        elif d == 4:
            nu[:] = (nxt(), nxt(), nxt(), nxt())

    _rows = rows_by_g
    _choices = [nodes[r] for r in roots]


def main():
    env = posix.environ
    source = env.get(b'MAKEFUN_INPUT_DIR', b'/input')
    dest = env.get(b'MAKEFUN_OUTPUT_DIR', b'/output')
    name = next(n for n in posix.listdir(source) if n.endswith(b'.in'))
    data = list(map(int, _read_file(source + b'/' + name, 4096).split()))

    loaded = False
    answers = []
    for i in range(1, len(data), 16):
        board = data[i:i + 16]
        distance = small_solution(board) if not loaded else None
        if distance is None:
            if not loaded:
                base_dir = __file__.rsplit('/', 1)[0] if '/' in __file__ else '.'
                init(base_dir)
                loaded = True
            distance = solve(board)
        answers.append(str(distance))

    _write_file(dest + b'/' + name[:-3] + b'.out', ('\n'.join(answers) + '\n').encode())


if __name__ == '__main__':
    main()
    posix._exit(0)
