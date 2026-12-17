# Review a rendered lesson

Re-render the chapter with this revision and run `course-kit quality --part part01 --chapter S01` with the render extra. Inspect build/quality/part01/S01/report.json and the PNGs at 5%, 50% and 95% of each cue. The command exits nonzero for open findings or failed checks.

The renderer samples Text and MathTex geometry during motion and at the end of each cue. Checks flag bounds outside the frame, overlap over 15% of the smaller bounding box, type below 18 Manim units, contrast below 3 against the camera background, caption clearance, pace over 180 words per minute, audio overrun, missing experiment fingerprints, stale inputs, resolution and caption mismatches. An old render without geometry is unmeasured.

Treat geometry as a screening tool. It cannot see lettering inside artwork, panel background colors, subtle collisions between samples or mathematical correctness. Review the rendered result. A crossfade may deliberately overlap. To explain a finding add a JSON object in content/part01/quality/S01.json such as `{"c04/overlap/1,15":"Verified label crossfade at 22.8 seconds"}`. Use the cue, issue and detail from the report. Exceptions remain visible. Recheck them when the scene changes.

## Optional teaching review

By default no frames leave the machine. To send the chapter script, sampled frames and findings to a **local** vision server with a chat completions endpoint, add `--reviewer local --model MODEL` to the quality command. Default endpoint is http://127.0.0.1:11434/v1/chat/completions. To use a trusted remote service instead, explicitly select `--reviewer compatible --endpoint HTTPS_URL --model MODEL --call-cents 20 --budget-cents 40 --rounds 2` and supply COURSE_KIT_REVIEW_KEY privately. Only send approved teaching material. The local preset never receives the key.

One invocation requests one review after the deterministic checks. Up to 60 frames, 800 response tokens and three review rounds per chapter are supported. Reserve a conservative upper cost per call. Reservations include failed calls. These are local accounting limits, not provider billing enforcement. Set provider-side caps too. Logs in build/quality retain seconds, reported usage, unresolved advice and the original frame images. The reviewer has no course editing tools. Review the advice, apply corrections yourself in Studio and render again. Compare the original and new samples under Video → Quality review. Storyboard approval remains tied to the original input hashes.

Under Narration, enable editing for voice, speed and per-cue pronunciation. A replacement voice needs its real SHA-256 and a compatible language. Review the changed file before applying. Review assessment prompts and answer choices under Content and Instructor. Build shows downstream work and prior scene seconds when available. Jobs retains cancellation and resume controls.

## Reproduce the numerical review check

Run `uv run --locked --with av --with pillow python scripts/check_teaching.py` on Linux with Tesseract English, DejaVu Sans and OpenSSL installed. The script starts temporary loopback HTTP and certificate-verified HTTPS chat-completions endpoints. It never uses an external model or billing key. Both presets pass the same MP4 through the deterministic checks and the factory agent loop. Tesseract reads the rendered number and a rule compares it with the script. The overlapping boxes are seeded in scene metadata. The test requires detection, a clean corrected clip, distinct preserved evidence and a recorded failure for an unavailable model.

| Preset | Wrong gain and overlap | Corrected | Missing model | OCR usage |
| --- | ---: | ---: | ---: | --- |
| Local HTTP | 0.510 s | 0.398 s | 0.002 s | 6 frames |
| Compatible HTTPS | 0.359 s | 0.334 s | 0.004 s | 6 frames |

Single local run on 2026-12-17. The third request returned HTTP 404 in each case. The compatible path reserved three simulated cents including the failure. Actual external spend was zero. This exercises the wire protocol and numerical reading task. It does not measure a general vision model's teaching judgment or a provider's token charges.

Studio pairs frames by cue and phase. Older logs without these identifiers show no matching baseline. Regenerate evidence to compare edited cues. Reviews are advisory and do not write approvals.
