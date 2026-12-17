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

## Paired draft renders, 2026-12-17

The private rehearsal used the checksum-verified RC1 wheel, Python 3.12 and the course render lock on three Ubuntu runners, one per part. Each lesson reused one original local SVG at its opening and at the scientific beat in the table above. This tests the same local asset path available to exported designs. No Canva API was called.

Each pair used identical silent draft timing because the original narration tracks were unavailable as separate files. The packaged narrated videos were checked separately. Do not compare these draft durations with the narrated baseline above. Scene times include warm-cache effects because native ran first. Use repeated trials in alternating order before drawing conclusions about speed.

| Chapter | Draft seconds per variant | Native scene seconds | Hybrid scene seconds | Native / hybrid warnings |
| --- | ---: | ---: | ---: | --- |
| S01 | 163.467 | 46.210 | 40.957 | 108 / 108 small type, 9 / 9 overlap, 0 / 22 captions |
| S02 | 175.667 | 51.251 | 48.921 | 128 / 128 small type |
| P02S01 | 183.600 | 34.663 | 29.439 | 6 / 6 small type |
| P02S02 | 182.600 | 34.038 | 29.820 | 11 / 11 small type, 1 / 1 overlap |
| P03S01 | 166.333 | 37.318 | 29.246 | 18 / 18 small type, 2 / 2 captions |
| P03S02 | 180.667 | 37.818 | 33.934 | 97 / 97 small type |

Check both introductory lessons and the robot lesson at learner playback size. Inspect caption clearance in the radar lesson and overlap in the fusion lesson. Counts are automated findings across sampled frames and may repeat the same issue. Production approval still requires reviewing the artwork with narration at final resolution.

All 12 renders matched the original experiment fingerprints. Each pair matched playback duration, with WebVTT verified against the corresponding draft and three sampled frames per cue (354 frames in total). The first lesson exposed a measurement discrepancy. Native RC1 uses a caption boundary at 86.2% of the canvas height. The default storyboard uses 930/1080, roughly 86.11%. The working branch now derives both from the same style, retaining custom caption zones.

Repeating part one with identical boundaries produced 22 caption warnings in each S01 variant and zero in both S02 variants. The discrepancy was a measurement effect. Inspect the 22 shared S01 findings before publishing that lesson.
