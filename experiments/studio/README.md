# Local Studio comparison

This experiment uses the same validated lesson builder and static website exporter as Studio.
It has no account system or persistent project directory. Keep it on loopback. Run from this
folder inside the development checkout with Node, npm and uv.

```sh
npm ci
npm exec -- esbuild editor.jsx --bundle --minify --outfile=editor.js
uv run --with fastapi --with uvicorn --extra factory python -m uvicorn app:app --host 127.0.0.1 --port 8792
```

Open http://127.0.0.1:8792. Reloading discards edits. To compare fairly, use the sensor example
in both editors. In Studio select Guided course, use one scene per line and enter 12 m as the
other answer. Add a scene, undo, change the first hold, correct a sentence, and download the
text-only practice site. In Studio this last task includes saving the course and opening Share.

## Automated rehearsal

Headless Chromium on the same Debian CPU workspace with a loopback server and two starting
scenes. Five Playwright clicks per editor measured wall time from initiating the Add scene click
to scene 3 becoming visible. Undo followed each trial. Browser scheduling and control readiness
are included. These numbers cannot predict an instructor's completion time.

| Interface | Trial times in ms | Median | axe-core 4.14.1 on initial editing form |
| --- | --- | --- | --- |
| React and FastAPI | 42, 46, 37, 125, 69 | 46 | No violations detected |
| Streamlit | 267, 239, 230, 246, 273 | 246 | Minor role conflict on file upload |

React successfully downloaded a practice ZIP containing only index.html. It omits import, art,
model selection, full course navigation and rendering controls. Its additional build step, Node
lockfile and separate HTTP service all need maintenance. The production Studio keeps Streamlit.

## Instructor pilot still required

Counterbalance the order of the two editors across 3–5 instructors. Record independent completion,
minutes, requests for help, keyboard-only obstacles and incorrect exports by task. Check the
exported prompts, absence of the answer key and recovery after an accidental edit. Repeat with
a screen reader. Track engineering time for the same change to the shared lesson schema in each
editor. Decide on migration only after comparing those results, including the cost of feature parity.
