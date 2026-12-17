"""Levels the rendered video's audio to -16 LUFS with a -1 dBFS peak limiter (video stream copied).

Usage (from video/):  python -I scripts/master.py out/dejadeploy-demo.mp4
"""
import os
import re
import subprocess
import sys

src = sys.argv[1]
tmp = src + ".master.mp4"


def loudness(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True)
    i = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)[-1])
    p = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r.stderr)[-1])
    return i, p


i0, _ = loudness(src)
gain = -16.0 - i0
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-c:v", "copy",
                "-af", f"volume={gain:.2f}dB,alimiter=limit=0.891:level=false", "-c:a", "aac", "-b:a", "192k", tmp],
               check=True)
os.replace(tmp, src)
i1, p1 = loudness(src)
print(f"mastered {src}: {i0:.1f} -> {i1:.1f} LUFS, true peak {p1:.1f} dBFS")
