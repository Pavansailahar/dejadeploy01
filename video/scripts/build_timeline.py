"""Trims + levels the raw TTS clips and builds src/timeline.json from narration.json.

Each scene is stretched so every narrated line fits: a line starts at its minStart (or
minAfterPrev after the previous line's start), never before the previous line ends + gap.
Usage (from video/):  python -I scripts/build_timeline.py
"""
import json
import math
import os
import re
import subprocess
import wave

FPS = 30
TARGET_LUFS = -16.0  # voice-over level; the music bed sits well below this
RAW, OUT = "public/voice/raw", "public/voice"

cfg = json.load(open("narration.json", encoding="utf-8"))
lines = [ln for sc in cfg["scenes"] for ln in sc["lines"]]
os.makedirs(OUT, exist_ok=True)
tmp = os.path.join(OUT, "trim")
os.makedirs(tmp, exist_ok=True)

trim = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03,areverse,"
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse")
for ln in lines:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{RAW}/{ln['id']}.wav", "-af", trim,
                    f"{tmp}/{ln['id']}.wav"], check=True)

# Measure loudness of all speech together, then apply one shared gain (keeps lines consistent).
inputs = sum((["-i", f"{tmp}/{ln['id']}.wav"] for ln in lines), [])
concat = "".join(f"[{i}:a]" for i in range(len(lines))) + f"concat=n={len(lines)}:v=0:a=1,ebur128[o]"
res = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *inputs, "-filter_complex", concat, "-map", "[o]",
                      "-f", "null", "-"], capture_output=True, text=True)
integrated = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", res.stderr)[-1])
gain = TARGET_LUFS - integrated
for ln in lines:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{tmp}/{ln['id']}.wav",
                    "-af", f"volume={gain:.2f}dB,alimiter=limit=0.89:level=false", "-ar", "48000",
                    f"{OUT}/{ln['id']}.wav"], check=True)

timeline = {"fps": FPS, "scenes": []}
cursor = 0
for sc in cfg["scenes"]:
    out_lines, prev_start, prev_end = [], None, None
    for ln in sc["lines"]:
        with wave.open(f"{OUT}/{ln['id']}.wav") as w:
            dur = math.ceil(w.getnframes() / w.getframerate() * FPS)
        start = ln.get("minStart", 0)
        if prev_start is not None:
            start = max(start, prev_start + ln.get("minAfterPrev", 0), prev_end + cfg["gapFrames"])
        out_lines.append({"id": ln["id"], "start": start, "dur": dur, "text": ln["text"],
                          "caption": ln.get("caption", True)})
        prev_start, prev_end = start, start + dur
    length = max(sc["minLen"], prev_end + cfg["tailFrames"])
    timeline["scenes"].append({"id": sc["id"], "from": cursor, "len": length, "lines": out_lines})
    cursor += length
timeline["total"] = cursor
json.dump(timeline, open("src/timeline.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

for f in os.listdir(tmp):
    os.remove(os.path.join(tmp, f))
os.rmdir(tmp)
print(f"speech {integrated:.1f} LUFS -> gain {gain:+.1f} dB; total {cursor} frames = {cursor / FPS:.1f} s")
for sc in timeline["scenes"]:
    print(f"  {sc['id']:7} from {sc['from'] / FPS:5.1f}s len {sc['len'] / FPS:4.1f}s  " +
          ", ".join(f"{l['id']}@{l['start']}+{l['dur']}" for l in sc["lines"]))
