## Task: visual review of chapter $chapter_id (draft render)

The factory rendered the draft video `assets/video/$part_id/$chapter_id.mp4`. These PNG frames
show the end of every narration cue (the static hold of each beat), in order:

$frames

View every frame (they are images; open them with your file viewing tool). Look for: text or
formulas overlapping each other or the plot, content cut off at the frame edges, content in the
bottom caption band (below `CAPTION_SAFE_Y`), text too small to read at 854x480, leftovers from a
previous beat, empty or nearly empty frames, labels missing from curves, colors used without a
label, and text not in $language_name.

If you find problems, fix `animations/$part_id.py` (and the narration only when a beat must
change). If everything is fine, change nothing. Write your findings, frame by frame, to
`docs/reviews/${chapter_id}_frames.md` (create the folder if needed).
