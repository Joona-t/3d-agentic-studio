#!/usr/bin/env python3
"""3D Agentic Studio promo: compose the recorded shots (capture.mjs) and caption cards (card.html) with ffmpeg.
Ported from the fleet dashboard promo (~/fleet-dashboard/promo/render.py, 2026-11-12).

    python3 render.py cards                      on the Mac: draw every caption card and background PNG (needs Chrome)
    python3 render.py reel  [music [start m:ss]] -> out/studio-reel.mp4  1080x1920 (Reels, Shorts, TikTok)
    python3 render.py wide  [music [start m:ss]] -> out/studio-x.mp4     1920x1080 (X, YouTube)

The Mac draws the cards and records the shots; the reel and wide renders run anywhere with ffmpeg (the Forge: set
FFMPEG=~/render/ffenv/bin/ffmpeg) once out/ is copied there. Each beat is one ffmpeg run (background, the shot scaled
into place, a caption that fades in); the beats are joined with the concat demuxer. 30 fps, H.264 High, yuv420p, AAC.
"""
import hashlib
import os
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
FPS = 30
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
FFPROBE = os.environ.get("FFPROBE", FFMPEG.replace("ffmpeg", "ffprobe"))
MUSIC = HERE / "music" / "same-old-jeans-tour.mp3"     # NewJeans x tobi lou, "Same Old Jeans" (tour version), supplied by Joona
START = "13:05"                                        # Joona, 2026-12-05: "start it from the song that's 13:05"


def run(cmd):
    subprocess.run(cmd, check=True)


# cached card PNGs are keyed on the styles that drew them, so a style change never reuses a stale card
STYLE = hashlib.sha1(b"".join((HERE / f).read_bytes() for f in ("card.html", "bg.html", "bubblegum.css"))).hexdigest()[:8]


def png(url, out, w, h):
    rel = re.sub(r"^file://.*?((?:card|bg)\.html)", r"\1", url)        # the same key on the Mac and on Windows
    key = hashlib.sha1((STYLE + rel).encode()).hexdigest()[:10]
    out = out.with_name(f"{out.stem}-{key}{out.suffix}")
    if not out.exists():
        if sys.argv[1:2] != ["cards"]:
            sys.exit(f"missing card {out.name}: run `python3 render.py cards` on the Mac and copy out/ again")
        out.parent.mkdir(parents=True, exist_ok=True)
        run(["node", str(HERE / "capture.mjs"), "--png", url, str(out), str(w), str(h)])
    return out


def card(name, cw, ch, **q):
    return png(f"file://{HERE / 'card.html'}?" + urllib.parse.urlencode(q), OUT / "cards" / f"{name}-{cw}x{ch}.png", cw, ch)


def background(w, h):
    return png(f"file://{HERE / 'bg.html'}", OUT / "cards" / f"bg-{w}x{h}.png", w, h)


def beat(out, size, dur, clip=None, start=0.0, scale=None, at=(0, 0), caption=None, cap_at=(0, 0)):
    """One beat: the Neon Usagi background, the shot (seconds start..start+dur, scaled to width `scale`, placed at
    `at`), then the caption PNG at `cap_at`, fading in."""
    W, H = size
    inputs = ["-loop", "1", "-t", f"{dur}", "-i", str(background(W, H))]
    chain, last = [], "0:v"
    if clip:
        inputs += ["-f", "concat", "-safe", "0", "-i", str(clip)]
        f = f"[1:v]fps={FPS},trim=start={start}:duration={dur},setpts=PTS-STARTPTS,scale={scale}:-2:flags=lanczos"
        chain.append(f + "[c]")
        chain.append(f"[{last}][c]overlay={at[0]}:{at[1]}:shortest=1[b]")
        last = "b"
    if caption:
        n = 2 if clip else 1
        inputs += ["-loop", "1", "-t", f"{dur}", "-i", str(caption)]
        chain.append(f"[{n}:v]format=rgba,fade=t=in:st=0.12:d=0.3:alpha=1[t]")
        chain.append(f"[{last}][t]overlay={cap_at[0]}:{cap_at[1]}[b2]")
        last = "b2"
    chain.append(f"[{last}]fps={FPS},scale=out_range=tv,format=yuv420p,trim=duration={dur}[v]")
    run([FFMPEG, "-v", "error", "-y", *inputs, "-filter_complex", ";".join(chain), "-map", "[v]",
         "-c:v", "libx264", "-profile:v", "high", "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709",
         "-color_trc", "bt709", "-preset", "slow", "-crf", "17", "-r", str(FPS), str(out)])
    return out


def seconds(t):
    m, s = t.split(":")
    return int(m) * 60 + float(s)


def join(beats, out, music, start):
    """Concatenate the beats and lay the song under them (from `start`, 1.5 s fade out, -14 LUFS, -1.5 dBTP).
    The mux is cut with -t at the picture's length (never -shortest: the Forge's ffmpeg build can run on with it)."""
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{b.relative_to(lst.parent).as_posix()}'\n" for b in beats))   # relative: renders on another machine
    total = sum(float(subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(b)],
                                     capture_output=True, text=True, check=True).stdout) for b in beats)
    s = seconds(start)
    af = (f"[1:a]atrim={s:.3f}:{s + total:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.03,afade=t=out:st={total - 1.5:.3f}:d=1.5,"
          f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]")
    run([FFMPEG, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(music), "-filter_complex", af,
         "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{total:.3f}",
         "-movflags", "+faststart", str(out)])
    lst.unlink()
    print(f"{out}  {total:.2f} s")


SKIN = dict(skin="kr-neon")
CAPS = {        # one short line per beat; every claim is on the site itself (README of this folder lists where)
    "hook":   dict(k="3D Agentic Studio", t="Make your ideas|real with|an AI agent", s="a free beginner's guide · no coding or CAD needed"),
    "prints": dict(k="Real prints", t="Printed and|photographed", s="Pantheon lamp · Roman set · koi · dragon"),
    "viewer": dict(t="Spin the real files|in 3D", s="the meshes that go into the printer file"),
    "learn":  dict(k="Learn", t="The whole path,|in plain words", s="picture · agent · slicer · test print"),
    "models": dict(k="What I use", t="Claude, Codex|and local Qwen"),
    "make":   dict(k="Make your own", t="Prompts to give|your agent"),
    "themes": dict(k="Your way", t="7 themes,|7 reading fonts", s="OpenDyslexic · Lexend · Atkinson Hyperlegible"),
    "end":    dict(k="LoveSpark", t="Free.|No tracking.|Files included.", s="lovespark.love/3d-agentic-studio", a="center", bg="1"),
}
# (caption, shot, start s in the shot, beat length s)
BEATS = [("hook", "hero", 0.4, 3.4), ("prints", "prints", 0.3, 9.2), ("viewer", "viewer", 0.6, 4.6), ("learn", "learn", 0.3, 4.2),
         ("models", "models", 0.3, 3.4), ("make", "make", 0.3, 3.5), ("themes", "themes", 0.6, 7.4)]


def reel():
    d, S, B = OUT / "reel", (1080, 1920), OUT / "beats-reel"
    B.mkdir(parents=True, exist_ok=True)
    cap = lambda n: card(n + "-reel", 1080, 400, **{**SKIN, **CAPS[n], "size": "70", "ssize": "29"})
    # Caption at y 150-550, under the app's top bar; the site (a phone screen, 1080x1920 recorded) scaled to 760 wide below.
    beats = [beat(B / f"{i:02}.mp4", S, dur, d / f"{shot}.txt", st, 760, (160, 560), cap(c), (0, 150))
             for i, (c, shot, st, dur) in enumerate(BEATS, 1)]
    beats.append(beat(B / "99.mp4", S, 3.6, caption=card("end-reel", 1080, 1920, **{**SKIN, **CAPS["end"], "size": "76", "ssize": "30"})))
    join(beats, OUT / "studio-reel.mp4", MUSIC, START)


def wide():
    d, S, B = OUT / "wide", (1920, 1080), OUT / "beats-wide"
    B.mkdir(parents=True, exist_ok=True)
    cap = lambda n: card(n + "-wide", 600, 1080, **{**SKIN, **CAPS[n], "t": CAPS[n]["t"].replace("|", " "), "size": "56", "ssize": "25", "w": "full"})   # wide: the column wraps it
    beats = [beat(B / f"{i:02}.mp4", S, dur, d / f"{shot}.txt", st, 1240, (40, 191), cap(c), (1300, 0))
             for i, (c, shot, st, dur) in enumerate(BEATS, 1)]
    end = {**CAPS["end"], "t": "Free. No tracking.|Files included."}
    beats.append(beat(B / "99.mp4", S, 3.6, caption=card("end-wide", 1920, 1080, **{**SKIN, **end, "size": "84", "ssize": "34"})))
    join(beats, OUT / "studio-x.mp4", MUSIC, START)


def cards():
    for n in CAPS:
        if n != "end":
            card(n + "-reel", 1080, 400, **{**SKIN, **CAPS[n], "size": "70", "ssize": "29"})
            card(n + "-wide", 600, 1080, **{**SKIN, **CAPS[n], "t": CAPS[n]["t"].replace("|", " "), "size": "56", "ssize": "25", "w": "full"})   # wide: the column wraps it
    card("end-reel", 1080, 1920, **{**SKIN, **CAPS["end"], "size": "76", "ssize": "30"})
    card("end-wide", 1920, 1080, **{**SKIN, **CAPS["end"], "t": "Free. No tracking.|Files included.", "size": "84", "ssize": "34"})
    background(1080, 1920); background(1920, 1080)
    print("cards ok:", len(list((OUT / "cards").glob("*.png"))))


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "reel"
    if len(sys.argv) > 2:
        MUSIC = Path(sys.argv[2])
    if len(sys.argv) > 3:
        START = sys.argv[3]
    {"cards": cards, "reel": reel, "wide": wide}[mode]()
