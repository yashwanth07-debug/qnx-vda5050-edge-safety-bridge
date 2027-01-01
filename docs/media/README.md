# Demonstration video

A 2:38 narrated walkthrough of the recorded **Linux simulator** evidence in this
repository. It is Linux evidence footage, not QNX footage, and not a live QNX
run.

| File | What it is |
|---|---|
| [`demo.html`](demo.html) | Self-contained player page (poster, controls, scope warning). Open it in a browser to watch. |
| [`edge-safety-bridge-demo-720p.mp4`](edge-safety-bridge-demo-720p.mp4) | Web-optimised copy used by the player: 1280×720, H.264 High + AAC, 2:38, 7.2 MB, `faststart` |
| [`edge-safety-bridge-demo-1080p.mp4`](edge-safety-bridge-demo-1080p.mp4) | Original upload: 1920×1080, H.264 High + AAC, 2:38, 15.5 MB |
| [`poster.jpg`](poster.jpg) | Opening frame used as the player poster and the README preview image |

## How to watch

- **Local clone:** open `docs/media/demo.html` in a browser.
- **GitHub Pages:** open <https://yashwanth07-debug.github.io/qnx-vda5050-edge-safety-bridge/>.
  The workflow in `.github/workflows/pages.yml` publishes the player page and
  the 720p file.
- **Direct file:** `docs/media/edge-safety-bridge-demo-720p.mp4` or the 1080p
  original, in any video player.

## Why a player page

GitHub strips raw `<video>` tags from Markdown, and repository `.mp4` files are
served as downloads (`application/octet-stream`) rather than inline playback.
A small HTML page next to the file is the reliable way to keep the video
playable from the repository.

## Content

The slides follow
[`submission/demo-script-under-3-minutes.md`](../../submission/demo-script-under-3-minutes.md):
the problem, the local validation flow, scenarios A–G plus the supplemental
freeze scenario, the evidence counters (94/94 tests, 7/7 scenarios, 145 recorded
events), and the explicit scope statement that QNX 8.0 compilation and runtime
execution remain unverified.

Verify the numbers yourself:

```sh
./scripts/test.sh
./scripts/demo.sh --once --port 0 --evidence-dir /tmp/edge-review-evidence
./scripts/generate-report.sh evidence --verify
```
