#!/usr/bin/env python3
"""Draws docs/terminal.png and docs/demo.mp4. Needs Pillow, ffmpeg and macOS (Menlo)."""
import array
import math
import random
import wave
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1920, 1080, 30
BG, WIN, BAR = (13, 14, 18), (24, 26, 33), (34, 37, 46)
FG, DIM, GREEN, YELLOW, RED, BLUE = (230, 232, 238), (122, 128, 145), (126, 214, 140), (240, 196, 96), (240, 113, 120), (130, 170, 255)
OUT = Path(__file__).parent
MENLO = "/System/Library/Fonts/Menlo.ttc"
MONO, BIG, MID, LARGE, HUGE = (ImageFont.truetype(MENLO, s) for s in (30, 140, 42, 46, 64))
RATE = 44100


def terminal(lines, caption="", cursor=False, font=MONO, step=46, color=FG):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((160, 70, W - 160, 930), 22, WIN)
    d.rounded_rectangle((160, 70, W - 160, 134), 22, BAR, corners=(True, True, False, False))
    for i, c in enumerate((RED, YELLOW, GREEN)):
        d.ellipse((190 + i * 38, 90, 212 + i * 38, 112), c)
    d.text((W / 2, 102), "~/my-project", DIM, MONO, anchor="mm")
    y, x = 170, 205
    for text, color_ in lines[-16:]:
        d.text((x, y), text, color_, font)
        y += step
    if cursor and lines:
        end = x + font.getlength(lines[-1][0]) + 4
        d.rectangle((end, y - step + 2, end + font.size / 2, y - step + 2 + font.size), FG)
    d.text((W / 2, 1005), caption, color, HUGE, anchor="mm")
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


def tone(freq, secs, vol=0.3, to=None):
    """A decaying beep, optionally sliding from freq to another pitch."""
    n, phase, out = int(secs * RATE), 0.0, []
    for i in range(n):
        phase += 2 * math.pi * (freq + ((to or freq) - freq) * i / n) / RATE
        out.append(vol * math.sin(phase) * min(1, i / 200) * (1 - i / n) ** 2)
    return out


def noise(secs, vol, shape):
    return [vol * random.uniform(-1, 1) * shape(i / (secs * RATE)) for i in range(int(secs * RATE))]


random.seed(1)  # same audio on every run
KEY = noise(0.025, 0.25, lambda t: (1 - t) ** 4)
POP = tone(520, 0.09, 0.3, 780)
BUZZ = [a + b for a, b in zip(tone(150, 0.45, 0.45), tone(159, 0.45, 0.45))]
WHOOSH = [a + b for a, b in zip(noise(0.45, 0.18, lambda t: math.sin(math.pi * t) ** 2), tone(250, 0.45, 0.15, 1400))]
DING = [a + b for a, b in zip(tone(880, 0.7), [0.0] * int(0.09 * RATE) + tone(1320, 0.61))]


def video():
    frames, sounds = [], []  # [image, frame count], [start second, samples]
    count = 0

    def hold(img, secs, sound=None):
        nonlocal count
        if sound:
            sounds.append((count / FPS, sound))
        n = max(1, round(secs * FPS))
        frames.append((img, n))
        count += n

    screen = []

    def show(line, caption, secs, sound, color=FG):
        screen.append(line)
        hold(terminal(screen, caption, font=LARGE, step=84, color=color), secs, sound)

    hold(card("dulaude", "Never stop at a Claude limit."), 1.2, DING)
    cmd = "dulaude"
    for i in range(1, len(cmd) + 1):
        hold(terminal([("$ " + cmd[:i], FG)], "Run dulaude", True, LARGE, 84), 0.07, KEY)
    screen.append(("$ " + cmd, FG))
    show(("> fix the payment bug", BLUE), "Work as usual", 0.6, POP)
    show(("● Working...", FG), "Work as usual", 0.6, POP)
    show(("✗ Usage limit hit", RED), "Limit hit?", 1.1, BUZZ, RED)
    show(("dulaude: default hit its limit, next is account-2", YELLOW), "Auto-switch", 1.3, WHOOSH, YELLOW)
    show(("> continue", BLUE), "Same session", 0.5, POP)
    show(("✓ Bug fixed", GREEN), "Keep working", 1.1, DING, GREEN)
    hold(card("dulaude", "Hit the limit. Keep going.", "github.com/nermalcat69/dulaude"), 1.8, DING)

    mix = [0.0] * int(count / FPS * RATE)
    for at, samples in sounds:
        for i, v in enumerate(samples, int(at * RATE)):
            if i < len(mix):
                mix[i] += v
    with tempfile.TemporaryDirectory() as tmp:
        audio = str(Path(tmp) / "audio.wav")
        with wave.open(audio, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(array.array("h", (int(max(-1, min(1, v)) * 32767) for v in mix)).tobytes())
        ff = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
             "-i", "-", "-i", audio, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
             "-shortest", "-movflags", "+faststart", str(OUT / "demo.mp4")],
            stdin=subprocess.PIPE)
        for img, n in frames:
            ff.stdin.write(img.tobytes() * n)
        ff.stdin.close()
        if ff.wait():
            raise SystemExit("ffmpeg failed")


terminal([("$ dulaude list", FG), *LIST, ("", FG), ("$ dulaude", FG), *TASK, *LIMIT, *SWITCH, *RESUME]) \
    .crop((100, 30, W - 100, 970)).save(OUT / "terminal.png", optimize=True)
video()
