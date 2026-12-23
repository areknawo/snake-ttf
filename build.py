"""Builds snake.woff2: Snake played by OpenType substitution. Needs fonttools + brotli."""
import random
import re
from fontTools.fontBuilder import FontBuilder
from fontTools.otlLib.builder import buildCoverage
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables import otTables as ot

N, FOODS = 12, 30                    # board is N x N; snake length is 3 + food eaten
CELLS, START = range(N * N), 5 * N + 5
rng = random.Random(7)
FOOD = []
while len(FOOD) < FOODS:
    c = rng.choice(CELLS)
    if c != (FOOD[-1] if FOOD else START):
        FOOD.append(c)
KEYS = {"U": "wW", "D": "sS", "L": "aA", "R": "dD"}
WRITABLE = "BCEFGHIJKLMNOPQRTUVXYZ0123456789"  # written on the snake; doesn't move it
STEP = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0)}


BODY = [f"b{t}_{r}" for t in [f"{p}{q}" for p in CELLS for q in KEYS] + [f"{START}O"]
        for r in range(1, FOODS + 3)]


def move(p, key):  # edges wrap around
    dx, dy = STEP[key]
    return (p // N + dy) % N * N + (p % N + dx) % N


def features():
    P, K = CELLS, range(FOODS + 1)
    out = ["languagesystem DFLT dflt; languagesystem latn dflt;",
           "@KEY=[U D L R];",
           "@S=[%s];" % " ".join(f"s{p}_{k}" for p in P for k in K),
           "@DEAD=[%s];" % " ".join(f"d{p}_{k}" for p in P for k in K),
           "@HEAD=[%s];" % " ".join(f"h{p}_{k}" for p in P for k in K),
           "@T=[" + " ".join(f"t{p}{q}" for p in P for q in KEYS) + f" t{START}O];",
           "@INK=[%s];" % " ".join(f"ink{c}" for c in WRITABLE),
           "@WRITTEN=[%s];" % " ".join(f"x{p}_{c}" for p in P for c in WRITABLE),
           "table GDEF { GlyphClassDef [@KEY @S @DEAD @HEAD @T @WRITTEN],,[skip @INK],; } GDEF;"]

    def lookup(name, rules, flag="lookupflag IgnoreMarks;"):
        out.append(f"lookup {name} useExtension {{ {flag}\n" + "\n".join(rules) + f"\n}} {name};")

    ALL, INK = "", "lookupflag UseMarkFilteringSet @INK;"
    # Helpers, only called from the rules below.
    for p in P:
        lookup(f"Move{p}", [f"sub {q} by s{move(p, q)}_0;" for q in KEYS])
    for k in K:
        eaten = lambda p: k + (k < FOODS and p == FOOD[k])
        lookup(f"Food{k}", [f"sub s{p}_0 by s{p}_{eaten(p)};" for p in P if eaten(p)] or ["sub s0_0 by s0_0;"])
    lookup("Die", ["sub @S by @DEAD;"])
    lookup("ToSkip", ["sub [@KEY @INK] by skip;"], ALL)
    lookup("ToAfter", ["sub [@S @DEAD] by after;"])
    lookup("ToHead", ["sub @S by @HEAD;"])
    for q in KEYS:
        lookup(f"Typed{q}", [f"sub [{' '.join(f's{p}_{k}' for k in K)}] by t{p}{q};" for p in P])

    lookup("TypedO", [f"sub s{START}_0 by t{START}O;"])
    lookup("AddStart", [f"sub {g} by s{START}_0 {g};" for g in [*KEYS, "skip", *(f"ink{c}" for c in WRITABLE)]], ALL)
    for p in P:
        lookup(f"Ink{p}", [f"sub ink{c} by x{p}_{c};" for c in WRITABLE], INK)
    lookup("Bare", [f"sub [{' '.join(f'h{p}_{k}' for p in P)}] by bare{k};" for k in K])
    lookup("Hide", [f"sub [{' '.join(BODY)}] by after;"])

    game = "Begin Reverse Step Collide After Last Trail Body Latest Write Clear".split()
    # 0. The first character, whatever it is, puts the snake on the board.
    anything = "[@KEY @INK skip]"
    lookup("Begin", [f"ignore sub {anything} {anything}';", f"sub {anything}' lookup AddStart;"], ALL)
    # 1. A U-turn is ignored, as in most Snake games.
    lookup("Reverse", [f"sub {a} {b}' lookup ToSkip;" for a, b in ("UD", "DU", "LR", "RL")])
    # 2. Left to right: previous state + key = new state.
    steps = []
    for k in K:
        steps += [f"sub s{p}_{k} @KEY' lookup Move{p} lookup Food{k};" for p in P] + ["subtable;"]
    lookup("Step", steps[:-1])
    # 3. Dead if the head's cell is also in the body. Placeholder, filled in by add_collisions().
    lookup("Collide", ["sub s0_0' lookup Die;"])
    # 4. Keys after death do nothing.
    lookup("After", ["sub [@DEAD after] [@S @DEAD]' lookup ToAfter;"])
    # 5. The last living state is the head. Older ones become the letter that was typed,
    #    worked out from the step between the previous cell and this one.
    lookup("Last", ["ignore sub @S' [@S @DEAD after];", "sub @S' lookup ToHead;"])
    here = lambda p: " ".join(f"s{p}_{k}" for k in K)
    lookup("Trail", [
        f"sub [{here(p)} {' '.join(f't{p}{q}' for q in KEYS)}{f' t{p}O' * (p == START)}] [{here(move(p, key))}]' lookup Typed{key};"
        for p in P for key in KEYS
    ] + [f"sub s{START}_0' lookup TypedO;"])
    # 6. Right to left: count down the snake's length to find which cells are body.
    trail = [f"{p}{q}" for p in P for q in KEYS] + [f"{START}O"]
    body = []
    for r in range(1, FOODS + 3):
        ahead = [f"b{t}_{r + 1}" for t in trail if r < FOODS + 2]
        ahead += [f"{c}{p}_{r - 2}" for c in "hd" for p in P if r >= 2]
        body.append(f"rsub @T' [{' '.join(ahead)}] by [{' '.join(f'b{t}_{r}' for t in trail)}];")
    lookup("Body", body)
    # 7. Other letters were invisible to every rule so far. The last one typed in each cell
    #    now moves to that cell and replaces what the snake shows there.
    lookup("Latest", ["sub @INK' lookup ToSkip @INK;"], INK)
    lookup("Write", [
        "sub [%s] @INK' lookup Ink%d;" % (
            " ".join([g for g in BODY if re.match(rf"b{p}[A-Z]", g)] + [f"h{p}_{k}" for k in K]), p)
        for p in P], INK)
    lookup("Clear", [f"sub [{' '.join(BODY)}]' lookup Hide @WRITTEN;", "sub @HEAD' lookup Bare @WRITTEN;"])
    out.append("feature rlig { %s } rlig;" % " ".join(f"lookup {g};" for g in game))
    return "\n".join(out)


def add_collisions(font):
    """One table per cell: is this cell in the last k + 2 characters?

    Written by hand because feature syntax can't say "any other glyph" (class 0),
    and spelling it out took minutes to compile.
    """
    gsub, order = font["GSUB"].table, font.getReverseGlyphMap()
    lookup = gsub.LookupList.Lookup[gsub.FeatureList.FeatureRecord[0].Feature.LookupListIndex[3]]
    die = N * N + FOODS + 1  # lookups are numbered in the order features() defines them

    def classes(cls, mapping):
        table = cls()
        table.classDefs = mapping
        return table

    lookup.SubTable = []
    for p in CELLS:
        st = ot.ChainContextSubst()
        st.Format = 2
        # A cell can only repeat after an even number of steps, at least 4, so k // 2 is enough.
        inputs = {f"s{p}_{k}": k // 2 for k in range(2, FOODS + 1)}
        st.Coverage = buildCoverage(inputs, order)
        st.BacktrackClassDef = classes(ot.BacktrackClassDef, {f"s{p}_{k}": 1 for k in range(FOODS + 1)})
        st.InputClassDef = classes(ot.InputClassDef, inputs)
        st.LookAheadClassDef = classes(ot.LookAheadClassDef, {})
        st.ChainSubClassSet = [None]
        for c in range(1, FOODS // 2 + 1):
            rules = ot.ChainSubClassSet()
            rules.ChainSubClassRule = []
            for dist in range(4, 2 * c + 3, 2):
                rule, action = ot.ChainSubClassRule(), ot.SubstLookupRecord()
                action.SequenceIndex, action.LookupListIndex = 0, die
                rule.Backtrack, rule.Input, rule.LookAhead = [0] * (dist - 1) + [1], [], []
                rule.SubstLookupRecord = [action]
                rules.ChainSubClassRule.append(rule)
            st.ChainSubClassSet.append(rules)
        ext = ot.ExtensionSubst()
        ext.Format, ext.ExtSubTable = 1, st
        lookup.SubTable.append(ext)
    lookup.LookupType = 7


# 5x7 pixel characters. "." sits under every cell, so the letters that can cover it also
# light that pixel (bottom row, middle). Hence the flat-bottomed w.
FONT = {
    "U": "..... ..... #...# #...# #.#.# #.#.# .###.",
    "L": "..... ..... .###. ....# .#### #...# .####",
    "D": "..... ..... .#### #.... .###. ....# ####.",
    "R": "....# ....# .##.# #..## #...# #...# .####",
    "head": ".###. #...# #.### #.#.# #.### #.... .####",
    "O": "..... ..... .###. #...# #...# #...# .###.",  # where the snake started
    "food": "..... ..#.. #.#.# .###. #.#.# ..#.. .....",
    "dot": "..... ..... ..... ..... ..... ..... ..#..",
    "plus": "..... ..#.. ..#.. ##### ..#.. ..#.. .....",
    "dash": "..... ..... ..... ##### ..... ..... .....",
    "bar": "..#.. ..#.. ..#.. ..#.. ..#.. ..#.. ..#..",
}
INK = dict(zip(WRITABLE, """
####. #...# #...# ####. #...# #...# ####.|.###. #...# #.... #.... #.... #...# .###.
##### #.... #.... ####. #.... #.... #####|##### #.... #.... ####. #.... #.... #....
.###. #...# #.... #.### #...# #...# .####|#...# #...# #...# ##### #...# #...# #...#
.###. ..#.. ..#.. ..#.. ..#.. ..#.. .###.|..### ...#. ...#. ...#. ...#. #..#. .##..
#...# #..#. #.#.. ##... #.#.. #..#. #...#|#.... #.... #.... #.... #.... #.... #####
#...# ##.## #.#.# #.#.# #...# #...# #...#|#...# ##..# #.#.# #..## #...# #...# #...#
.###. #...# #...# #...# #...# #...# .###.|####. #...# #...# ####. #.... #.... #....
.###. #...# #...# #...# #.#.# #..#. .##.#|####. #...# #...# ####. #.#.. #..#. #...#
##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..|#...# #...# #...# #...# #...# #...# .###.
#...# #...# #...# #...# #...# .#.#. ..#..|#...# #...# .#.#. ..#.. .#.#. #...# #...#
#...# #...# .#.#. ..#.. ..#.. ..#.. ..#..|##### ....# ...#. ..#.. .#... #.... #####
.###. #...# #..## #.#.# ##..# #...# .###.|..#.. .##.. ..#.. ..#.. ..#.. ..#.. .###.
.###. #...# ....# ...#. ..#.. .#... #####|##### ...#. ..#.. ...#. ....# #...# .###.
...#. ..##. .#.#. #..#. ##### ...#. ...#.|##### #.... ####. ....# ....# #...# .###.
..##. .#... #.... ####. #...# #...# .###.|##### ....# ...#. ..#.. .#... .#... .#...
.###. #...# #...# .###. #...# #...# .###.|.###. #...# #...# .#### ....# ...#. .##..
""".strip().replace("\n", "|").split("|"), strict=True))
CHAR, LINE = 6, 12                      # character and line size in pixels; 1 pixel = 1 unit
WIDTH, HEIGHT = (2 * N + 3) * CHAR, (N + 2) * LINE


def draw(bits, reverse=False, block=False):
    """`block` draws a solid cell with the pixels cut out. Its bottom row hides the cell's dot."""
    rects = [(-1, 0, 6, 9, False)] if block else []  # x0, y0, x1, y1, cut out?
    for row, line in enumerate(bits.split()):
        y = 6 - row + block
        rects += [(run.start(), y, run.end(), y + 1, reverse or block) for run in re.finditer("#+", line)]
    pen = TTGlyphPen(None)
    for x0, y0, x1, y1, cut in rects:
        pts = [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]
        pen.moveTo(pts[0])
        for pt in (pts[:0:-1] if cut else pts[1:]):
            pen.lineTo(pt)
        pen.closePath()
    return pen.glyph()


def build(path):
    glyf = {}

    def place(name, *parts):  # each part is (glyph, column, row) on the terminal grid
        pen = TTGlyphPen(glyf)
        for part, col, row in parts:
            pen.addComponent(part, (1, 0, 0, 1, col * CHAR, int((N + 1 - row) * LINE + 3)))
        glyf[name] = pen.glyph()

    at = lambda p: (2 + p % N * 2, 1 + p // N)
    for name in [".notdef", *KEYS, "skip", "after", f"t{START}O"] + [
            f"t{p}{q}" for p in CELLS for q in KEYS] + [f"ink{c}" for c in WRITABLE]:
        glyf[name] = TTGlyphPen(None).glyph()
    for char, bits in FONT.items():
        glyf["char" + char] = draw(bits)
    for char, bits in INK.items():
        glyf["block" + char] = draw(bits, block=True)
    glyf["chardead"] = draw("", block=True)  # solid, to cover the body letter it hit
    glyf["erase"] = draw(FONT["dot"], reverse=True)  # cancels a dot within the same glyph
    right, bottom = 2 * N + 2, N + 1
    place("board",
          *[("charplus", x, y) for x in (0, right) for y in (0, bottom)],
          *[("chardash", x, y) for x in range(1, right) for y in (0, bottom)],
          *[("charbar", x, y) for x in (0, right) for y in range(1, bottom)],
          *[("chardot", *at(p)) for p in CELLS])
    for k in range(FOODS + 1):
        food = [("erase", *at(FOOD[k])), ("charfood", *at(FOOD[k]))] if k < FOODS else []
        board = [("board", 0, N + 1.25), *food]  # 1.25 undoes the baseline offset
        place(f"bare{k}", *board)
        for p in CELLS:
            glyf[f"s{p}_{k}"] = TTGlyphPen(None).glyph()
            place(f"h{p}_{k}", *board, ("charhead", *at(p)))
            place(f"d{p}_{k}", *board, ("chardead", *at(p)))
    for p in CELLS:
        for c in WRITABLE:
            place(f"x{p}_{c}", ("block" + c, *at(p)))
    for name in BODY:
        p, q = re.match(r"b(\d+)(\w)_", name).groups()
        place(name, ("char" + q, *at(int(p))))
    glyf["start"] = glyf[f"h{START}_0"]

    fb = FontBuilder(HEIGHT, isTTF=True)
    fb.setupGlyphOrder(list(glyf))
    # Anything we don't know is ignored. Left unmapped, it would switch fonts and split the game in two.
    cmap = dict.fromkeys([*range(0x20, 0x7F), *range(0xA0, 0x250), *range(0x2010, 0x2045), 0x20AC], "skip")
    cmap |= {ord(x): f"ink{c}" for c in WRITABLE for x in (c, c.lower())}
    cmap |= {ord(c): g for g, cs in KEYS.items() for c in cs}
    fb.setupCharacterMap(cmap | {0xE000: "start"})  # the page's placeholder
    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics({g: (0, getattr(glyf[g], "xMin", 0) or 0) for g in glyf})
    fb.setupHorizontalHeader(ascent=HEIGHT, descent=0)
    fb.setupNameTable({"familyName": "Snake", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=HEIGHT, sTypoDescender=0, sTypoLineGap=0, usWinAscent=HEIGHT, usWinDescent=0)
    fb.setupPost()
    fb.addOpenTypeFeatures(features())
    add_collisions(fb.font)
    fb.font.flavor = "woff2"
    fb.save(path)


if __name__ == "__main__":
    build("snake.woff2")
