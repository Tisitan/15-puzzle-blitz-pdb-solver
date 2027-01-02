"""Exact 5-5-5 additive pattern-database IDA* solver engine."""

GROUPS = ((1, 3, 7, 6, 2), (4, 15, 11, 12, 8), (13, 5, 9, 10, 14))
FLIP = (0, 4, 8, 12, 1, 5, 9, 13, 2, 6, 10, 14, 3, 7, 11, 15)
CID = (0, 1, 14, 15, 3, 2, 13, 12, 4, 7, 8, 11, 5, 6, 9, 10)

_db = None
_rows = None
_choices = None
_md = None
_next_pv = None
_deepest = 0


def _visit_off(z, edges, left, h, k, keys, costs, board, db):
    """Search off the principal variation with slot-0..15 superinstruction locals."""
    global _deepest
    upd = False
    if left < _deepest:
        if left <= 2:
            raise StopIteration
        _deepest = left
        upd = True
    left -= 1
    for p, row, following in edges:
        tile = board[p]
        i, j, dx, row, step, mt = row[tile]
        old_key = keys[i]
        x = old_key + dx
        u = row[db[x]]
        old_cost = costs[i]
        direct = h + step - old_cost + u
        if direct <= left:
            dx, row = mt
            mirror_key = keys[j]
            y = mirror_key + dx
            v = row[db[y]]
            mirror_cost = costs[j]
            reflected = k + step - mirror_cost + v
            if reflected <= left:
                keys[i] = x
                costs[i] = u
                keys[j] = y
                costs[j] = v
                board[z] = tile
                if _visit_off(p, following, left, direct, reflected, keys, costs, board, db):
                    _next_pv[left] = p
                    upd = True
                board[p] = tile
                keys[i] = old_key
                costs[i] = old_cost
                keys[j] = mirror_key
                costs[j] = mirror_cost
    return upd


def _visit_pv(z, edges, left, h, k, keys, costs, board, db, pv):
    """Follow the deepest principal-variation move from the prior contour first."""
    global _deepest
    upd = False
    if left < _deepest:
        if left <= 2:
            raise StopIteration
        _deepest = left
        upd = True
    left -= 1
    pvp = pv[left]
    ordered = edges
    if pvp < 16:
        for e in edges:
            if e[0] == pvp:
                ordered = [e] + [x for x in edges if x[0] != pvp]
                break
    for p, row, following in ordered:
        tile = board[p]
        i, j, dx, row, step, mt = row[tile]
        old_key = keys[i]
        x = old_key + dx
        u = row[db[x]]
        old_cost = costs[i]
        direct = h + step - old_cost + u
        if direct <= left:
            dx, row = mt
            mirror_key = keys[j]
            y = mirror_key + dx
            v = row[db[y]]
            mirror_cost = costs[j]
            reflected = k + step - mirror_cost + v
            if reflected <= left:
                keys[i] = x
                costs[i] = u
                keys[j] = y
                costs[j] = v
                board[z] = tile
                if p == pvp:
                    hit = _visit_pv(p, following, left, direct, reflected, keys, costs, board, db, pv)
                else:
                    hit = _visit_off(p, following, left, direct, reflected, keys, costs, board, db)
                if hit:
                    _next_pv[left] = p
                    upd = True
                board[p] = tile
                keys[i] = old_key
                costs[i] = old_cost
                keys[j] = mirror_key
                costs[j] = mirror_cost
    return upd


def solve(board):
    """Return exact shortest solution length using dual-mirror 5-5-5 IDA*."""
    global _next_pv, _deepest
    pos = [0] * 16
    md = _md
    base = 0
    for idx, t in enumerate(board):
        pos[t] = idx
        if t:
            base += md[idx][t - 1]
    blank = pos[0]
    keys = []
    costs = []
    bounds = []
    db = _db
    flip = FLIP
    cid = CID
    rows_by_g = _rows
    for reflected in (False, True):
        total = base
        z = flip[blank] if reflected else blank
        for i, group in enumerate(GROUPS):
            key = i << 20
            s = 0
            for t in group:
                p = flip[pos[flip[t - 1] + 1]] if reflected else pos[t]
                key += cid[p] << s
                s += 4
            cost = rows_by_g[i][z][db[key]]
            keys.append(key)
            costs.append(cost)
            total += cost
        bounds.append(total)

    h0, k0 = bounds[0], bounds[1]
    if k0 > h0:
        # Exploit main-diagonal symmetry so the tighter reading is evaluated first.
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

    pv = [16] * 70
    root_edges = _choices[blank]
    bound = h0
    while True:
        _next_pv = [16] * 70
        _deepest = bound + 1
        try:
            _visit_pv(blank, root_edges, bound, h0, k0, keys, costs, board, db, pv)
        except StopIteration:
            return bound
        pv = [16, 16] + _next_pv
        bound += 2


def init(base_dir, adj, md):
    """Load pattern tables and minimized exact canonical blank-walk DFA."""
    global _db, _rows, _choices, _md
    from _struct import unpack_from
    from binascii import a2b_base64
    from zlib import decompress

    _md = md
    with open(base_dir + '/patterns.txt', 'rb') as f:
        data = decompress(a2b_base64(f.read()), -15, 3164211)
    _db = data

    rows_by_g = []
    groups = [None] * 16
    roff = 3 << 20
    for i, group in enumerate(GROUPS):
        rows_by_g.append(tuple(tuple(data[roff + 256 * z:roff + 256 * (z + 1)]) for z in range(16)))
        roff += 4096
        for s, t in enumerate(group):
            groups[t] = (i, 4 * s)

    edge_p = []
    edge_u = []
    flip = FLIP
    cid = CID
    for z in range(16):
        mdz = md[z]
        fz = flip[z]
        cz = cid[z]
        cfz = cid[fz]
        for p in adj[z]:
            mdp = md[p]
            fp = flip[p]
            dz = cz - cid[p]
            dfz = cfz - cid[fp]
            updates = [None]
            for t in range(1, 16):
                i, s = groups[t]
                j, r = groups[flip[t - 1] + 1]
                step = mdz[t - 1] - mdp[t - 1]
                updates.append((
                    i, j + 3, dz << s, rows_by_g[i][p], step,
                    (dfz << r, rows_by_g[j][fp]),
                ))
            edge_p.append(p)
            edge_u.append(tuple(updates))

    # Unpack minimized length-8 canonical blank-walk DFA (center-first total order).
    hdr = unpack_from('<2H16H', data, roff)
    m_states = hdr[0]
    e_count = hdr[1]
    roots = hdr[2:]
    doff = roff + 36
    degs = data[doff:doff + m_states]
    eoff = doff + m_states
    eids = data[eoff:eoff + e_count]
    childs = unpack_from(f'<{e_count}H', data, eoff + e_count)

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
    return solve
