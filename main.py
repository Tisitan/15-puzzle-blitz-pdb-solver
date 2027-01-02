"""Exact shortest-path solver for batches of solvable 15-puzzles."""

import posix

ADJ = tuple(
    tuple(
        p for p in (z - 4, z - 1, z + 1, z + 4)
        if 0 <= p < 16 and abs((p >> 2) - (z >> 2)) + abs((p & 3) - (z & 3)) == 1
    )
    for z in range(16)
)
MD = tuple(
    tuple(abs((a >> 2) - (b >> 2)) + abs((a & 3) - (b & 3)) for b in range(16))
    for a in range(16)
)
SMALL_LIMIT = 20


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


def main():
    env = posix.environ
    source = env.get(b'MAKEFUN_INPUT_DIR', b'/input')
    dest = env.get(b'MAKEFUN_OUTPUT_DIR', b'/output')
    for name in posix.listdir(source):
        if name.endswith(b'.in'):
            break
    data = list(map(int, _read_file(source + b'/' + name, 4096).split()))

    loaded = False
    answers = []
    for i in range(1, len(data), 16):
        board = data[i:i + 16]
        distance = small_solution(board) if not loaded else None
        if distance is None:
            if not loaded:
                base_dir = __file__.rsplit('/', 1)[0] if '/' in __file__ else '.'
                exec(_read_file(base_dir + '/solver.py', 16384), globals())
                init(base_dir)
                loaded = True
            distance = solve(board)
        answers.append(str(distance))

    _write_file(dest + b'/' + name[:-3] + b'.out', ('\n'.join(answers) + '\n').encode())


if __name__ == '__main__':
    main()
    posix._exit(0)
