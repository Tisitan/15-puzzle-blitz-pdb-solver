"""Dual-mirror 5-5-5 additive PDB exact IDA* solver engine."""

GROUPS = ((1, 3, 7, 6, 2), (4, 15, 11, 12, 8), (13, 5, 9, 10, 14))
FGROUPS = ((1, 9, 10, 6, 5), (13, 12, 11, 15, 14), (4, 2, 3, 7, 8))
FLIP = (0, 4, 8, 12, 1, 5, 9, 13, 2, 6, 10, 14, 3, 7, 11, 15)
CID = (0, 1, 14, 15, 3, 2, 13, 12, 4, 7, 8, 11, 5, 6, 9, 10)
FCID = (0, 3, 4, 5, 1, 2, 7, 6, 14, 13, 8, 9, 15, 12, 11, 10)
PAT_RAW_SIZE = 3164212
PAT_B64_SIZE = 465668

_db = None
_rows = None
_choices = None
_next_pv = None
_deepest = 0


def _visit_off(z, edges, h, k, keys, costs, board, db, left):
    """Search off the principal variation with CPython 3.13 slot-0..15 hot locals."""
    global _deepest
    if h < _deepest:
        if h <= 2:
            # Pin the 7 hottest locals to slots 9..15 for superinstruction fusion.
            row = fol = i = mt = d = j = mrow = 0
            raise StopIteration
        _deepest = h
        upd = True
    else:
        upd = False
    for p, row, fol in edges:
        i, dx, row, mt = row[edges := board[p]]
        if (d := h + (row := row[db[dx := (ok := keys[i]) + dx]]) - (oc := costs[i])) < left:
            j, dy, mrow, mt = mt
            if (mc2 := k + (mrow := mrow[db[dy := (mk := keys[j]) + dy]]) - (mc := costs[j])) < left:
                keys[i] = dx
                keys[j] = dy
                costs[i] = row - mt
                costs[j] = mrow - mt
                board[z] = edges
                if _visit_off(p, fol, d, mc2, keys, costs, board, db, left - 1):
                    _next_pv[left - 1] = p
                    upd = True
                board[p] = edges
                keys[i] = ok
                keys[j] = mk
                costs[i] = oc
                costs[j] = mc
    return upd


def _visit_pv(z, edges, h, k, keys, costs, board, db, left, pv):
    """Follow the lowest-heuristic principal-variation move from the prior contour first."""
    global _deepest
    if h < _deepest:
        if h <= 2:
            row = fol = i = mt = d = j = mrow = 0
            raise StopIteration
        _deepest = h
        upd = True
    else:
        upd = False
    pvp = pv[left - 1]
    ordered = edges
    if pvp < 16 and edges and edges[0][0] != pvp:
        for e in edges:
            if e[0] == pvp:
                ordered = [e] + [x for x in edges if x[0] != pvp]
                break
    for p, row, fol in ordered:
        i, dx, row, mt = row[edges := board[p]]
        if (d := h + (row := row[db[dx := (ok := keys[i]) + dx]]) - (oc := costs[i])) < left:
            j, dy, mrow, mt = mt
            if (mc2 := k + (mrow := mrow[db[dy := (mk := keys[j]) + dy]]) - (mc := costs[j])) < left:
                keys[i] = dx
                keys[j] = dy
                costs[i] = row - mt
                costs[j] = mrow - mt
                board[z] = edges
                if p == pvp:
                    hit = _visit_pv(p, fol, d, mc2, keys, costs, board, db, left - 1, pv)
                else:
                    hit = _visit_off(p, fol, d, mc2, keys, costs, board, db, left - 1)
                if hit:
                    _next_pv[left - 1] = p
                    upd = True
                board[p] = edges
                keys[i] = ok
                keys[j] = mk
                costs[i] = oc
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
    rows_p = _rows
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
            cost = rows_p[i][z][db[key]] - 1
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
            _visit_pv(blank, root_edges, h0, k0, keys, costs, board, db, bound, pv)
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

    roff = 3 << 20
    raw_rows = data[roff:roff + 12288]
    rp_b = raw_rows.translate(bytes(range(1, 256)) + b'\xff')
    rm_b = memoryview(raw_rows.translate(b'\xff' + bytes(range(255)))).cast('b')
    rows_p = []
    rows_m = []
    groups = [None] * 16
    for i, group in enumerate(GROUPS):
        base_r = i << 12
        rows_p.append(tuple(tuple(rp_b[base_r + 256 * z:base_r + 256 * (z + 1)]) for z in range(16)))
        rows_m.append(tuple(tuple(rm_b[base_r + 256 * z:base_r + 256 * (z + 1)]) for z in range(16)))
        for s, t in enumerate(group):
            groups[t] = (i, 4 * s)
    roff += 12288

    flip = FLIP
    cid = CID
    md = MD
    t_info = [None] * 15
    for t in range(1, 16):
        i, s = groups[t]
        j, r = groups[flip[t - 1] + 1]
        t_info[t - 1] = (i, s, j + 3, r, rows_p[i], rows_m[i], rows_p[j], rows_m[j], t - 1)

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
            for i, s, j3, r, rpi, rmi, rpj, rmj, tm1 in t_info:
                st = mdz[tm1] - mdp[tm1]
                if st == 1:
                    updates.append((i, dz << s, rpi[p], (j3, dfz << r, rpj[fp], 1)))
                else:
                    updates.append((i, dz << s, rmi[p], (j3, dfz << r, rmj[fp], -1)))
            edge_p.append(p)
            edge_u.append(tuple(updates))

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

    _rows = rows_p
    _choices = [nodes[r] for r in roots]
