# snake-ttf

Snake, played by a font. The page is a plain `<textarea>` with no JavaScript: OpenType substitution rules in `snake.woff2` run the game and draw the board.

```text
. s . . . . .
. s . . . . .
. F O N T d .
. . . . . @ .
```

## Play

Play it at https://areknawo.github.io/snake-ttf/, or open `index.html`, in Chrome or another Chromium browser. Safari and Firefox are untested.

- Type or hold **W, A, S, D** to move. The edges wrap around.
- Other letters and digits write on the snake without moving it.
- **Backspace** rewinds, even after a crash.
- **Enter** starts a new game.

## How it works

The text you type is the whole game state. Each time it changes, the font works through it again:

1. Left to right, each key combines with the state before it (head position and food eaten) to give the next state.
2. If the head's cell already appears in the part of the text that is currently the body, the game is over.
3. Right to left, the font counts back from the head to find which characters are still part of the snake.
4. Every character has zero width and draws its own cell, so they all land on one board.

A font has no clock, so the snake only moves when you type. The food order is fixed.

## Build

```bash
pip install fonttools brotli
python build.py
```

`python test.py` plays 600 random games in a plain Python version of Snake and checks that the font shows the same board. It needs `hb-shape` from HarfBuzz (`brew install harfbuzz`).

Inspired by [Geist Mono Highlight](https://geist-mono-highlight.vercel.app/).

## License

[MIT](LICENSE)
