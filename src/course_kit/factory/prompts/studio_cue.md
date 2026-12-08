## Task: propose a new text for narration cue $cue of chapter $chapter_id ($chapter_title)

Do not edit any file of the course. Write your answer to `build/studio/answer.json` (create the
folder) as a JSON object `{"text": "..."}` with the new cue text, and nothing else in that file.

The author's instruction:

<instruction>
$instruction
</instruction>

The chapter's objective: $objective. The narration of the chapter, cue by cue (beat in brackets):

$cues

The cue to rewrite ($cue, beat `$beat`) currently says:

<current>
$current_text
</current>

The text must be plain speakable prose in $language_name (no markup, no equations or symbols that
cannot be read aloud: `\ ^ _ { } $$ = < > | * # [ ]` are rejected), fit the beat, and keep roughly
the current length unless the instruction says otherwise. You may skip the course checks: no file
of the course changes.
