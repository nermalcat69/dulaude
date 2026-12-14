#!/usr/bin/env python3
"""Draws docs/terminal.png and docs/demo.mp4. Needs Pillow, ffmpeg and macOS (Menlo)."""
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1920, 1080, 30
BG, WIN, BAR = (13, 14, 18), (24, 26, 33), (34, 37, 46)
FG, DIM, GREEN, YELLOW, RED, BLUE = (230, 232, 238), (122, 128, 145), (126, 214, 140), (240, 196, 96), (240, 113, 120), (130, 170, 255)
OUT = Path(__file__).parent
MENLO = "/System/Library/Fonts/Menlo.ttc"
MONO, BIG, MID = (ImageFont.truetype(MENLO, s) for s in (30, 140, 42))


def terminal(lines, caption="", cursor=False):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((160, 70, W - 160, 930), 22, WIN)
    d.rounded_rectangle((160, 70, W - 160, 134), 22, BAR, corners=(True, True, False, False))
    for i, c in enumerate((RED, YELLOW, GREEN)):
        d.ellipse((190 + i * 38, 90, 212 + i * 38, 112), c)
    d.text((W / 2, 102), "~/my-project", DIM, MONO, anchor="mm")
    y, x = 170, 205
    for text, color in lines[-16:]:
        d.text((x, y), text, color, MONO)
        y += 46
    if cursor and lines:
        end = x + MONO.getlength(lines[-1][0]) + 4
        d.rectangle((end, y - 44, end + 16, y - 10), FG)
    d.text((W / 2, 1005), caption, FG, MID, anchor="mm")
    return img


def card(title, sub, foot=""):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((W / 2, 440), title, FG, BIG, anchor="mm")
    d.text((W / 2, 600), sub, GREEN, MID, anchor="mm")
    d.text((W / 2, 690), foot, DIM, MONO, anchor="mm")
    return img


# Demo data. The "dulaude:" lines match what main.go prints.
LIST = [("1 work@example.com default", FG), ("2 home@example.com /Users/you/.dulaude/account-2", FG)]
TASK = [("> add retries to the payment webhook", BLUE), ("● Reading webhook.go", FG),
        ("● Editing webhook.go", FG), ("● Running tests", FG)]
LIMIT = [("You've hit your usage limit.", RED)]
SWITCH = [("", FG), ("dulaude: default hit its limit, next is /Users/you/.dulaude/account-2", YELLOW), ("", FG)]
RESUME = [("> continue", BLUE), ("● Picking up where we left off: running tests", FG), ("✓ All tests pass", GREEN)]


def video():
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT / "demo.mp4")],
        stdin=subprocess.PIPE)
    last = Image.new("RGB", (W, H), BG)

    def hold(img, secs):
        nonlocal last
        last = img
        ff.stdin.write(img.tobytes() * int(secs * FPS))

    def fade(img, secs):
        start = last
        for i in range(1, 13):
            hold(Image.blend(start, img, i / 12), 1 / FPS)
        hold(img, secs)

    screen = []

    def type_(cmd, caption):
        for i in range(len(cmd) + 1):
            hold(terminal(screen + [("$ " + cmd[:i], FG)], caption, True), 0.09)
        hold(last, 0.4)
        screen.append(("$ " + cmd, FG))

    def show(new, caption, each, after=0.0):
        for line in new:
            screen.append(line)
            hold(terminal(screen, caption), each)
        hold(last, after)

    fade(card("dulaude", "Hit the limit. Keep going."), 2.2)
    fade(terminal([("$ ", FG)], "Add your accounts once", True), 0.5)
    type_("dulaude list", "Add your accounts once")
    show(LIST, "Add your accounts once", 0.2, 1.4)
    screen.append(("", FG))
    type_("dulaude", "Use it instead of claude")
    show(TASK, "Work as usual", 0.9, 0.6)
    show(LIMIT, "Limit reached?", 2.0)
    show(SWITCH, "dulaude switches accounts", 0.2, 2.6)
    show(RESUME, "Same session, next account", 1.0, 2.2)
    fade(card("dulaude", "One command. All your Claude accounts.", "go install .  &&  dulaude add"), 3.5)
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg failed")


terminal([("$ dulaude list", FG), *LIST, ("", FG), ("$ dulaude", FG), *TASK, *LIMIT, *SWITCH, *RESUME]) \
    .crop((100, 30, W - 100, 970)).save(OUT / "terminal.png", optimize=True)
video()
