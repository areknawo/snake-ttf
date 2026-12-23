"""Plays random games in a plain Snake simulation and checks that the font draws the same board."""
import os, random, re, subprocess, tempfile
from fontTools.ttLib import TTFont
from build import FOOD, KEYS, N, START, WRITABLE, move

OPPOSITE = dict(zip("UDLR", "DURL"))
BY_CHAR = {c: q for q, cs in KEYS.items() for c in cs}


def simulate(text):
    """Returns (food eaten, [(cell, character shown)] from tail to head)."""
    last, eaten, trail = None, 0, [[START, "O"]]
    written = {}  # index in trail -> character
    for c in text:
        q = BY_CHAR.get(c)
        if q is None:
            if c.upper() in WRITABLE:
                written[len(trail) - 1] = "ink" + c.upper()
            continue
        if q == OPPOSITE.get(last):
            continue
        last, head = q, move(trail[-1][0], q)
        eaten += eaten < len(FOOD) and head == FOOD[eaten]
        dead = head in [p for p, _ in trail[-(eaten + 2):]]
        trail.append([head, q])
        if dead:
            trail[-1][1] = "dead"
            break
    else:
        trail[-1][1] = "head"
    return eaten, [(p, written.get(i, c)) for i, (p, c) in enumerate(trail)][-(eaten + 3):]


def shown(line):
    """The same, read from the glyphs the font chose."""
    boards = re.findall(r"\b(?:[hd]\d+_|bare)(\d+)", line)
    assert len(boards) == 1, line
    cells = []
    for kind, p, c, tail in re.findall(r"\b([bxhd])(\d+)([UDLRO]?)_(\w+)", line):
        cells.append((int(p), {"h": "head", "d": "dead", "b": c, "x": "ink" + tail}[kind]))
    return int(boards[0]), cells


def greedy(rng, n):  # mostly chases food, so games get long
    text = ""
    for _ in range(n):
        eaten, cells = simulate(text)
        head, state = cells[-1]
        if state == "dead":
            return text + "".join(rng.choices("wasdhi", k=4))
        moves = [c for c in text if c in "wasd"]
        body = [p for p, _ in cells]
        safe = [c for c in "wasd" if move(head, BY_CHAR[c]) not in body]
        goal = FOOD[min(eaten, len(FOOD) - 1)]
        def dist(c):
            p = move(head, BY_CHAR[c])
            return abs(p // N - goal // N) + abs(p % N - goal % N)
        text += min(safe, key=dist) if safe and rng.random() > .03 else rng.choice("wasd")
        if rng.random() < .3:
            text += "".join(rng.choices("hello HI 42!?.é", k=rng.randint(1, 3)))
    return text


rng = random.Random(1)
games = [greedy(rng, rng.randint(1, 350)) for _ in range(200)]
games += ["".join(rng.choices("wasdwasdwasdxQ7 .", k=rng.randint(1, 60))) for _ in range(400)]
with tempfile.TemporaryDirectory() as tmp:
    font = TTFont("snake.woff2")
    font.flavor = None
    font.save(os.path.join(tmp, "snake.ttf"))
    lines = subprocess.run(["hb-shape", "--no-positions", "--no-clusters", os.path.join(tmp, "snake.ttf")],
                           input="\n".join(games), capture_output=True, text=True, check=True).stdout.splitlines()
assert len(lines) == len(games)
results = [simulate(g) for g in games]
for game, line, want in zip(games, lines, results):
    assert shown(line) == want, (game, shown(line), want)
print(len(games), "games match;", sum(c[-1][1] == "dead" for _, c in results), "deaths; most food eaten:",
      max(e for e, _ in results), "; cells written on:", sum(c.startswith("ink") for _, cs in results for _, c in cs))
