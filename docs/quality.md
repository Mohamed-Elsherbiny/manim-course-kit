# Review a rendered lesson

Re-render the chapter with this revision and run `course-kit quality --part part01 --chapter S01` with the render extra. Inspect build/quality/part01/S01/report.json and the PNGs at 5%, 50% and 95% of each cue. The command exits nonzero for open findings or failed checks.

The renderer samples Text and MathTex geometry during motion and at the end of each cue. Checks flag bounds outside the frame, overlap over 15% of the smaller bounding box, type below 18 Manim units, contrast below 3 against the camera background, caption clearance, pace over 180 words per minute, audio overrun, missing experiment fingerprints, stale inputs, resolution and caption mismatches. An old render without geometry is unmeasured.

Treat geometry as a screening tool. It cannot see lettering inside artwork, panel background colors, subtle collisions between samples or mathematical correctness. Review the rendered result. A crossfade may deliberately overlap. To explain a finding add a JSON object in content/part01/quality/S01.json such as `{"c04/overlap/1,15":"Verified label crossfade at 22.8 seconds"}`. Use the cue, issue and detail from the report. Exceptions remain visible. Recheck them when the scene changes.
