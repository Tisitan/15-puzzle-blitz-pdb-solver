"""Exact shortest-path distances for batches of solvable 15-puzzles."""

import gc
import posix

gc.disable()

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
SMALL_LIMIT = 20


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

    def visit(z, prev, left, h):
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
                if visit(p, z, left, nh):
                    return True
                board[p] = tile
        return False

    blank = board.index(0)
    for bound in range(distance, SMALL_LIMIT + 1, 2):
        if visit(blank, 16, bound, distance):
            return bound
    board[blank] = 0
    return None


def main():
    env = posix.environ
    source = env.get(b'MAKEFUN_INPUT_DIR', b'/input')
    dest = env.get(b'MAKEFUN_OUTPUT_DIR', b'/output')
    name = next(n for n in posix.listdir(source) if n.endswith(b'.in'))
    with open(source + b'/' + name, 'rb') as stream:
        data = list(map(int, stream.read().split()))

    solve_fn = None
    answers = []
    for i in range(1, len(data), 16):
        board = data[i:i + 16]
        distance = small_solution(board) if solve_fn is None else None
        if distance is None:
            if solve_fn is None:
                import sys
                sys.dont_write_bytecode = True
                base_dir = __file__.rsplit('/', 1)[0] if '/' in __file__ else '.'
                sys.path.insert(0, base_dir)
                import solver
                solve_fn = solver.init(base_dir, ADJ, MD)
            distance = solve_fn(board)
        answers.append(str(distance))

    with open(dest + b'/' + name[:-3] + b'.out', 'w', encoding='utf-8') as stream:
        stream.write('\n'.join(answers) + '\n')


if __name__ == '__main__':
    main()
    posix._exit(0)
