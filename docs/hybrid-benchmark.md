# Hybrid benchmark checkpoint

## Reproduce the comparison

Use two disposable copies of the same course revision, with the same narration, audio, data, dependencies and machine. Render all chapters in each copy at one quality. For each part run `course-kit render --part PART_ID --all --quality draft`. Preserve the original animations in the baseline. Add the approved storyboard and scene adaptations to the candidate.

1. In the baseline run `course-kit benchmark > ../baseline.json`.
2. In the candidate run `course-kit benchmark > ../candidate.json` and `course-kit benchmark --baseline ../baseline.json`.
3. Compare labeled frames at each cue's start, motion and end for legibility, units, visual collisions and caption clearance. Check numerical outputs in the corresponding lab. Record the machine and cache state. Alternate the order over repeated trials before comparing performance.

The report compares cue IDs and script text, experiment fingerprints and frame settings. It checks rebuilt WebVTT against the saved captions. Comparison requires nonempty MP4 files and unchanged recorded inputs in both snapshots. It does not decode videos or independently verify numerical truth. Scene time is wall time from scene setup to teardown, excluding interpreter startup, final packaging and upload. Older timing files have no scene measurement. Repeated uses count storyboard layers referencing the same file within one chapter. Manually loaded Python assets are outside that count.

## Kalman pilot, 2026-12-17

The same four-cue draft with a native title and a storyboard-driven Canva opener ran at 854 × 480 and 15 fps. Both variants retained the vehicle detail in the subsequent Manim plot. Both produced 30.733 s of video and matching experiment fingerprints. Scene time was 4.590 s for native and 3.614 s for hybrid. These are single runs with different cache histories, insufficient to claim a speedup. The separate final-quality pilot ran at 1920 × 1080 and 30 fps. Frame review caught a takeaway in the caption area, moved under the heading before the final render.

## Reference course baseline, 2026-12-17

These are durations from existing timing metadata. All 59 cue IDs and texts, regenerated WebVTT, slide counts and recorded experiment fingerprints matched the reference scripts and course computations. No student records were used.

| Chapter | Cues | Playback seconds | Pairing to benchmark |
| --- | ---: | ---: | --- |
| S01 | 9 | 132.267 | Rotating arm with least-squares residuals |
| S02 | 10 | 143.200 | Sensor acquisition with recursive estimates |
| P02S01 | 10 | 147.133 | Gyroscope with state prediction |
| P02S02 | 10 | 150.433 | IMU with sensor fusion |
| P03S01 | 10 | 139.333 | Radar with range and Jacobian |
| P03S02 | 10 | 148.933 | Robot with landmark dropout |

**05.5 remains open.** The working copy lacks packaged videos and narration audio. Some source hashes differ from the saved timing records. A fresh S01 render stopped at MathTex because LaTeX could not produce a log. The environment also lacks dvisvgm. Use a complete matching checkout, verify a minimal MathTex render, restore or synthesize the audio and prepare six approved designs. Rerender both variants before recording paired performance and visual results. Keep the reference course assets and runs in its own workspace.
