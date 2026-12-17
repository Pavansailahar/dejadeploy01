# DéjàDeploy demo video (Remotion)

Final render: [`out/dejadeploy-demo.mp4`](out/dejadeploy-demo.mp4) — 1920×1080, 30 fps, ~80 s, AI voice-over with matching subtitles.

## What is real and what is illustrated

| Time | Content |
|---|---|
| 0:00–0:06 | Title card (motion graphic) |
| 0:06–0:21 | **Live app capture** — `/pr/412` of the running console (`scripts/record.mjs`) |
| 0:21–1:13 | **Illustrations** built from the PayKaro dataset and documented output, labelled on screen |
| 1:13–1:21 | End card (motion graphic) |

The illustrated scenes exist because the capture machine had no Hindsight / LLM keys, so the
app could only run in degraded mode. With keys in `.env`, re-record those scenes from the live app.

## Pipeline

```bash
npm ci
npm run record    # optional: re-capture PR #412 stills from http://localhost:3000 (Edge + playwright-core)
npm run build     # voice -> timeline -> music/cues -> render -> loudness master
```

| Step | Script | Output |
|---|---|---|
| `voice` | `scripts/make_voice.ps1` | One WAV per line of `narration.json` (Windows built-in speech, offline) |
| `timeline` | `scripts/build_timeline.py` | Trims/levels voice to -16 LUFS, writes `src/timeline.json` (scene lengths fit the narration) |
| `audio` | `scripts/make_audio.py` | Original music bed + UI cues, ducked under the voice, -28 LUFS |
| `render` | Remotion | `out/dejadeploy-demo.mp4` |
| `master` | `scripts/master.py` | Final mix to -16 LUFS, -1 dBFS true peak |

Edit narration and subtitles in [`narration.json`](narration.json): `text` is the on-screen subtitle,
`spoken` is the same sentence spelled for the voice.
