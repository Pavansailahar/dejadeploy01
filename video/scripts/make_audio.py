"""Synthesizes the original music bed + UI cues for the DéjàDeploy demo (stdlib only).

Driven by src/timeline.json (written by build_timeline.py), so it follows the voice-over:
  Music: tense minor progression until the Memory ON scene, brighter major progression
         through the "Why?" scene, resolving chord on the end card.
  Cues:  soft whooshes on scene changes, clicks/ticks on UI moments, chimes on highlights.
  Ducking: the music dips ~10 dB while the narrator speaks (cues are left as they are).

Usage (from video/):  python -I scripts/make_audio.py public/audio/soundtrack.wav
"""
import array
import json
import math
import random
import struct
import sys
import wave

TL = json.load(open("src/timeline.json", encoding="utf-8"))
FPS = TL["fps"]
SC = {s["id"]: s for s in TL["scenes"]}
LN = {l["id"]: (s, l) for s in TL["scenes"] for l in s["lines"]}


def t_scene(sid, frame=0):
    return (SC[sid]["from"] + frame) / FPS


def t_line(lid, frame=0):
    s, l = LN[lid]
    return (s["from"] + l["start"] + frame) / FPS


SR = 44100
DUR = TL["total"] / FPS
N = int(SR * DUR)
ML = array.array("d", bytes(8 * N))  # music bus (ducked)
MR = array.array("d", bytes(8 * N))
CL = array.array("d", bytes(8 * N))  # cue bus
CR = array.array("d", bytes(8 * N))
BUS = [ML, MR]
random.seed(412)

TAB_N = 4096
TAB = [sum(math.sin(2 * math.pi * h * i / TAB_N) / (h * h) * (1 if (h // 2) % 2 == 0 else -1) for h in (1, 3, 5, 7))
       for i in range(TAB_N)]
SINE = [math.sin(2 * math.pi * i / TAB_N) for i in range(TAB_N)]


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def note(t0, dur, freq, amp, pan=0.0, attack=0.01, release=0.3, table=TAB, decay=None):
    """Sustained note (decay=None) or exponential pluck (decay=seconds)."""
    bl, br = BUS
    s0 = max(0, int(t0 * SR))
    s1 = min(N, int((t0 + (6 * decay if decay else dur + release)) * SR))
    inc = freq * TAB_N / SR
    ph = random.random() * TAB_N
    gl = amp * math.sqrt(0.5 * (1 - pan))
    gr = amp * math.sqrt(0.5 * (1 + pan))
    a_s, d_s, r_s = attack * SR, dur * SR, max(1.0, release * SR)
    k = math.exp(-1.0 / (decay * SR)) if decay else 0.0
    e_dec = 1.0
    for i in range(s0, s1):
        j = i - s0
        if decay:
            env = min(1.0, j / a_s) * e_dec
            e_dec *= k
        else:
            env = min(1.0, j / a_s) if j < a_s else 1.0
            if j > d_s:
                env *= max(0.0, 1 - (j - d_s) / r_s)
        v = table[int(ph) & (TAB_N - 1)] * env
        ph += inc
        bl[i] += v * gl
        br[i] += v * gr


def noise_sweep(t0, dur, amp, f0, f1):
    bl, br = BUS
    s0, s1 = int(t0 * SR), min(N, int((t0 + dur) * SR))
    y = 0.0
    for i in range(max(0, s0), s1):
        x = (i - s0) / (s1 - s0)
        a = 1 - math.exp(-2 * math.pi * (f0 + (f1 - f0) * x) / SR)
        y += a * (random.uniform(-1, 1) - y)
        v = y * math.sin(math.pi * x) ** 2 * amp * 0.707
        bl[i] += v
        br[i] += v


def click(t, amp=0.12, freq=1800):
    note(t, 0.0, freq, amp, attack=0.001, table=SINE, decay=0.018)
    bl, br = BUS
    s0 = int(t * SR)
    for i in range(max(0, s0), min(N, s0 + int(0.003 * SR))):
        v = random.uniform(-1, 1) * amp * 0.6
        bl[i] += v
        br[i] += v


def chime(t, n, amp=0.07, pan=0.0):
    f = midi(n)
    note(t, 0.0, f, amp, pan, attack=0.004, table=SINE, decay=0.9)
    note(t, 0.0, f * 2.0, amp * 0.35, pan, attack=0.004, table=SINE, decay=0.5)
    note(t, 0.0, f * 3.01, amp * 0.12, pan, attack=0.004, table=SINE, decay=0.3)


def pad_chord(t0, dur, notes, amp):
    for n in notes:
        for det, pan in ((-0.004, -0.6), (0.004, 0.6)):
            note(t0, dur, midi(n) * (1 + det), amp, pan, attack=1.6, release=2.2)


BEAT = 60 / 90

# ------------------------------------------------------------------ music
BUS = [ML, MR]
a_end, b_end = t_scene("on"), t_scene("end")
A = [([57, 60, 64, 69], 45), ([53, 57, 60, 65], 41), ([50, 53, 57, 62], 38), ([52, 56, 59, 64], 40)]
step = a_end / 4
for i, (ch, root) in enumerate(A):
    t0 = i * step
    pad_chord(t0, step, ch, 0.030 if i else 0.022)
    b = max(t0, t_scene("pr"))  # bass enters with the PR shot
    while b < t0 + step - 0.01:
        note(b, 0.0, midi(root), 0.16, attack=0.006, table=SINE, decay=0.28)
        b += BEAT

B = [([60, 64, 67, 72], 48), ([59, 62, 67, 71], 43), ([57, 60, 64, 69], 45), ([57, 60, 65, 69], 41)]
step = (b_end - a_end) / 4
for i, (ch, root) in enumerate(B):
    t0 = a_end + i * step
    pad_chord(t0, step, ch, 0.030)
    b = t0
    while b < t0 + step - 0.01:
        note(b, 0.0, midi(root), 0.17, attack=0.006, table=SINE, decay=0.3)
        b += BEAT / 2 if i >= 1 else BEAT
    arp = [ch[0] + 12, ch[1] + 12, ch[2] + 12, ch[3] + 12, ch[2] + 12, ch[1] + 12]
    a, k = t0 + 0.02, 0
    while a < t0 + step - 0.05:
        note(a, 0.0, midi(arp[k % len(arp)]), 0.045, -0.4 if k % 2 else 0.4, attack=0.004, decay=0.32)
        a += BEAT / 2
        k += 1

end_len = DUR - b_end
pad_chord(b_end, end_len - 2.5, [48, 60, 62, 64, 67, 72], 0.032)
note(b_end, end_len - 4.0, midi(36), 0.10, attack=0.05, release=2.5, table=SINE)

# ------------------------------------------------------------------ cues
BUS = [CL, CR]
for sid in ("pr", "off", "replay", "on", "why", "end"):
    noise_sweep(t_scene(sid) - 0.38, 0.6, 0.10, 300, 4200)
click(t_line("p2", 3), 0.07, 1400)              # diff highlight
click(t_line("p3", 5), 0.07, 1400)              # Memory OFF pill highlight
click(t_line("r1", 18), 0.13, 2000)             # Memory toggle OFF → ON
r_start = t_line("r2", -6)                       # Replay button press
_, r2 = LN["r2"]
r_end = t_line("r2", r2["dur"] - 20)
click(r_start, 0.14, 1200)
per = (r_end - r_start) / 6
for m in range(1, 6):                            # month tiles advance
    click(r_start + per * m, 0.05, 2600)
chime(r_end, 76, 0.06)                           # replay complete
chime(t_scene("on", 12), 64, 0.06)               # HIGH badge
for k, (lid, n) in enumerate((("n2", 76), ("n3", 79), ("n4", 83), ("n5", 84))):
    chime(t_line(lid), n, 0.065, pan=0.25 if k % 2 else -0.25)
for k, f in enumerate((26, 40, 54)):             # evidence chain chips
    click(t_scene("why", f), 0.06, 2200 + 200 * k)
for k, n in enumerate((72, 76, 79)):
    chime(t_line("e1", 2 * k), n, 0.07 - 0.01 * k)

# ------------------------------------------------------------------ ducking + master
DUCK = 0.45  # music gain while the narrator speaks (≈ -7 dB)
spans = sorted(((s["from"] + l["start"]) / FPS, (s["from"] + l["start"] + l["dur"]) / FPS) for s, l in LN.values())
merged = []
for a, b in spans:  # stay ducked through short pauses so the music doesn't pump between lines
    if merged and a - merged[-1][1] < 1.2:
        merged[-1][1] = max(merged[-1][1], b)
    else:
        merged.append([a, b])
duck = array.array("d", [1.0]) * N
ramp = int(0.35 * SR)
for a, b in merged:
    a, b = int(a * SR), int(b * SR)
    for i in range(max(0, a - ramp), min(N, b + ramp)):
        if i < a:
            g = 1 - (1 - DUCK) * (i - (a - ramp)) / ramp
        elif i > b:
            g = DUCK + (1 - DUCK) * (i - b) / ramp
        else:
            g = DUCK
        duck[i] = min(duck[i], g)

fade_in, fade_out = int(0.5 * SR), int(3.0 * SR)
L = array.array("d", bytes(8 * N))
R = array.array("d", bytes(8 * N))
peak = 0.0
for i in range(N):
    g = i / fade_in if i < fade_in else (max(0.0, (N - i) / fade_out) if i > N - fade_out else 1.0)
    L[i] = math.tanh((ML[i] * duck[i] + CL[i]) * g * 1.2)
    R[i] = math.tanh((MR[i] * duck[i] + CR[i]) * g * 1.2)
    peak = max(peak, abs(L[i]), abs(R[i]))
norm = 0.71 / peak
out = sys.argv[1] if len(sys.argv) > 1 else "soundtrack.wav"
with wave.open(out, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    frames = bytearray()
    for i in range(N):
        frames += struct.pack("<hh", int(L[i] * norm * 32767), int(R[i] * norm * 32767))
    w.writeframes(bytes(frames))

# Set the bed to -28 LUFS so the -16 LUFS voice-over sits clearly on top.
import os  # noqa: E402
import re  # noqa: E402
import subprocess  # noqa: E402

r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", out, "-af", "ebur128", "-f", "null", "-"],
                   capture_output=True, text=True)
lufs = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)[-1])
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out, "-af", f"volume={-28 - lufs:.2f}dB", out + ".tmp.wav"],
               check=True)
os.replace(out + ".tmp.wav", out)
print(f"wrote {out}: {DUR:.1f} s, bed {lufs:.1f} -> -28.0 LUFS")
