#!/usr/bin/env python3
"""Flappy Bird in the terminal.

Run:  python3 flappy.py
Keys: Space / Up / W to flap, Q to quit.
"""

import curses
import math
import random

FRAME_MS = 80
GRAVITY = 0.50
FLAP_VELOCITY = -2.0
MAX_FALL = 8.0
PIPE_SPEED = 1.55
PIPE_WIDTH = 3
PIPE_INTERVAL = 78
BIRD = "<o>"
MIN_H, MIN_W = 14, 40


class Game:
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.best = 0
        self.reset()

    def reset(self):
        h, w = self.stdscr.getmaxyx()
        self.h, self.w = h, w
        self.play_h = max(3, h - 1)
        self.gap = max(5, min(8, self.play_h // 4))
        self.bird_x = max(6, w // 5)
        self.bird_y = self.play_h // 2
        self.vy = 0.0
        self.pipes = []
        self.score = 0
        self.state = "ready"
        self.frame = 0
        self.spawn_timer = 0
        self.dead_timer = 0

    def _adapt(self):
        h, w = self.stdscr.getmaxyx()
        if (h, w) == (self.h, self.w):
            return
        self.h, self.w = h, w
        self.play_h = max(3, h - 1)
        self.gap = max(5, min(8, self.play_h // 4))
        self.bird_x = max(6, w // 5)
        self.bird_y = min(max(self.bird_y, 0), self.play_h - 1)
        for p in self.pipes:
            p["gap_y"] = min(max(p["gap_y"], 2), max(2, self.play_h - self.gap - 2))

    def sync(self):
        self._adapt()

    def spawn_pipe(self):
        margin = 2
        max_gap_y = max(margin, self.play_h - self.gap - margin)
        self.pipes.append(
            {
                "x": float(self.w + 8),
                "gap_y": float(random.randint(margin, max_gap_y)),
                "scored": False,
            }
        )

    def start(self):
        self.state = "playing"
        self.spawn_timer = PIPE_INTERVAL
        self.spawn_pipe()
        self.vy = FLAP_VELOCITY

    def die(self):
        self.state = "dead"
        self.dead_timer = 20
        self.best = max(self.best, self.score)

    def update(self):
        self.frame += 1

        if self.state == "ready":
            self.bird_y = self.play_h / 2 + math.sin(self.frame * 0.12) * 1.2
            return

        if self.state == "dead":
            self.dead_timer -= 1
            self.vy = min(MAX_FALL, self.vy + GRAVITY)
            self.bird_y += self.vy
            if self.bird_y >= self.play_h - 1:
                self.bird_y = self.play_h - 1
                self.vy = 0
            return

        self.vy = min(MAX_FALL, self.vy + GRAVITY)
        self.bird_y += self.vy
        if self.bird_y < 0:
            self.bird_y = 0
            self.vy = 0

        for p in self.pipes:
            p["x"] -= PIPE_SPEED

        self.spawn_timer -= 1
        if self.spawn_timer <= 0:
            self.spawn_pipe()
            self.spawn_timer = PIPE_INTERVAL

        for p in self.pipes:
            if not p["scored"] and p["x"] + PIPE_WIDTH <= self.bird_x:
                p["scored"] = True
                self.score += 1
                self.best = max(self.best, self.score)

        if self.bird_y >= self.play_h - 1:
            self.die()
            return

        for p in self.pipes:
            px = p["x"]
            if self.bird_x < px + PIPE_WIDTH and self.bird_x + len(BIRD) - 1 >= px:
                if self.bird_y < p["gap_y"] or self.bird_y >= p["gap_y"] + self.gap:
                    self.die()
                    return

        self.pipes = [p for p in self.pipes if p["x"] + PIPE_WIDTH > -2]

    def handle_key(self, key):
        if key in (ord("q"), 27):
            return False
        if key == curses.KEY_RESIZE:
            self._adapt()
            return True

        flap = {ord(" "), curses.KEY_UP, ord("w"), ord("W")}
        retry = flap | {ord("r"), ord("R")}

        if self.state == "ready":
            if key in flap:
                self.start()
        elif self.state == "playing":
            if key in flap:
                self.vy = FLAP_VELOCITY
        elif self.state == "dead":
            if self.dead_timer <= 0 and key in retry:
                self.reset()
                self.start()
        return True

    def put(self, y, x, text, attr=0):
        h, w = self.stdscr.getmaxyx()
        if y < 0 or y >= h or x >= w or not text:
            return
        if x < 0:
            text = text[-x:]
            x = 0
        text = text[: w - x]
        if not text:
            return
        try:
            self.stdscr.addstr(y, x, text, attr)
        except curses.error:
            pass

    def draw(self, colors):
        self.stdscr.erase()
        # Full repaint each frame; avoids stale glyphs in some terminals/emulators.
        self.stdscr.redrawwin()
        h, w = self.stdscr.getmaxyx()

        if h < MIN_H or w < MIN_W:
            self.put(0, 0, "Terminal too small - resize to at least 40x14", colors["warn"])
            self.stdscr.refresh()
            return

        self.put(h - 1, 0, "=" * w, colors["ground"])

        for p in self.pipes:
            x = int(p["x"])
            gy = int(p["gap_y"])
            if x + PIPE_WIDTH < 0 or x >= w:
                continue
            for row in range(0, gy):
                ch = "=" if row in (0, gy - 1) else "|"
                self.put(row, x, ch * PIPE_WIDTH, colors["pipe"])
            start = gy + self.gap
            for row in range(start, self.play_h):
                ch = "=" if row == start else "|"
                self.put(row, x, ch * PIPE_WIDTH, colors["pipe"])

        self.put(int(self.bird_y), self.bird_x, BIRD, colors["bird"])

        score = f"Score: {self.score}"
        self.put(0, max(0, (w - len(score)) // 2), score, colors["score"] | curses.A_BOLD)

        if self.state == "ready":
            msg = "FLAPPY BIRD"
            self.put(h // 2 - 5, max(0, (w - len(msg)) // 2), msg, colors["text"] | curses.A_BOLD)
            msg = "SPACE / UP to flap"
            self.put(h // 2 + 3, max(0, (w - len(msg)) // 2), msg, colors["text"])
            msg = "Q to quit"
            self.put(h // 2 + 5, max(0, (w - len(msg)) // 2), msg, colors["text"])
        elif self.state == "dead":
            msg = "GAME OVER"
            self.put(h // 2 - 1, max(0, (w - len(msg)) // 2), msg, colors["warn"] | curses.A_BOLD)
            msg = f"Score: {self.score}    Best: {self.best}"
            self.put(h // 2 + 1, max(0, (w - len(msg)) // 2), msg, colors["text"])
            msg = "SPACE / R retry    Q quit"
            self.put(h // 2 + 3, max(0, (w - len(msg)) // 2), msg, colors["text"])

        self.stdscr.refresh()


def make_colors():
    colors = {k: 0 for k in ("bird", "pipe", "score", "text", "ground", "warn")}
    if not curses.has_colors():
        return colors
    curses.start_color()
    try:
        curses.use_default_colors()
        bg = -1
    except curses.error:
        bg = curses.COLOR_BLACK
    curses.init_pair(1, curses.COLOR_YELLOW, bg)
    curses.init_pair(2, curses.COLOR_GREEN, bg)
    curses.init_pair(3, curses.COLOR_CYAN, bg)
    curses.init_pair(4, curses.COLOR_WHITE, bg)
    curses.init_pair(5, curses.COLOR_RED, bg)
    colors["bird"] = curses.color_pair(1)
    colors["pipe"] = curses.color_pair(2)
    colors["score"] = curses.color_pair(3)
    colors["text"] = curses.color_pair(4)
    colors["ground"] = curses.color_pair(4) | curses.A_REVERSE
    colors["warn"] = curses.color_pair(5) | curses.A_BOLD
    return colors


def main(stdscr):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    stdscr.timeout(FRAME_MS)
    colors = make_colors()
    game = Game(stdscr)

    while True:
        game.sync()
        key = stdscr.getch()
        if key == -1:
            game.update()
            game.draw(colors)
            continue
        if key == curses.KEY_RESIZE:
            game._adapt()
            game.draw(colors)
            continue
        if not game.handle_key(key):
            break
        game.update()
        game.draw(colors)


if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass