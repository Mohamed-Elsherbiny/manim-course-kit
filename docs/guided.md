# Create a guided lesson

[**Open the live MkDocs guide**](https://manim-course-kit-guide.mose-05.chatgpt.site/) · [Watch the full render and playback](https://manim-course-kit-guide.mose-05.chatgpt.site/render.html)

From a trusted checkout, launch **Course Studio.command** on macOS or **Course Studio.cmd**
on Windows with uv installed. Alternatively use `uv run --locked --extra factory course-kit studio --edit`.
Open **Create a lesson → Guided course**. The first version makes a single English lesson.
It includes prediction, a narrated-scene template, a written exercise and a reflection question.

## Create your first course from a text file

Build a one-lesson course about a robot that predicts 10 m while its sensor reads 14 m.
You can follow along without an AI account, a voice model or a video renderer.

Use [sensor-fusion.txt](examples/sensor-fusion.txt) in the repository’s `docs/examples` folder.
On GitHub, open the file and choose **Download raw file**. Start with a blank lesson in Studio.
If a course is already open, choose **Create a lesson** in the sidebar.

[Skip to the written steps](#follow-along) · [Open the 47-second GIF](examples/create-course.gif)

![Course Studio walkthrough showing how to import three lines of notes, review each scene, add a question and save the robot position course.](examples/create-course.gif)

### Follow along

1. Choose **Guided course** under **What would you like to make?**
2. Enter `Robot position estimation` in **Lesson title**.
3. For **What should students be able to do?**, enter `Update a position estimate using a Kalman gain.`
4. Leave **Teaching notes** empty. Under **Optional lecture file**, click **Upload** or **Browse files** and select `sensor-fusion.txt`. Entering the same notes twice would duplicate the scenes.
5. Click **Extract text locally**.
6. Check that **Choose the passage to include** shows three lines. Keep **Draft narration with** set to **My own notes**.
7. Click **Use one scene per line**.
8. Check **Scene 1** for the prediction (10 m) and the sensor reading (14 m).
9. Check **Scene 2** for the difference (4 m).
10. Check **Scene 3** for the result (11 m). Keep the default timing and leave illustrations off.
11. In **Question**, enter `What is the updated position?`
12. In **Correct answer**, enter `11 m`.
13. In **Another answer**, enter `14 m`.
14. In **Explanation after answering**, enter `10 + 0.25 × (14 − 10) = 11 m.`
15. Click **Approve and save course**. Studio creates a new folder under `~/Course Kit`.
16. In **Lesson**, confirm that **Robot position estimation** opens and **Reflection** marks **11 m** as correct.

The course is saved locally. Video generation is a separate step under **Build**.
To adapt this example, start a new lesson and upload your own text file with one sentence per line, up to 12 nonempty lines.

## Other authoring options

1. Try the sensor example or add a title, goal and notes. You can extract a passage from a searchable
   PDF, slides, Word document or text file. Check the extraction, especially equations.
2. Choose **My own notes** for manual authoring. Use one nonempty line per scene. Alternatively
   choose Ollama or a compatible chat server, enter the installed model name and inspect the text
   before requesting a proposal. In Ollama mode, use **Check downloaded models** to list the
   local inventory and size without downloading anything. Review the result for repetition, accuracy and narration markup.
3. Edit, move, duplicate, remove or add scenes. Use Undo to restore the previous order.
   Preview the estimated captions and download draft.vtt to review wording before rendering.
   Use measured WebVTT from the final render for publication. Longer audio extends the scene.
   The illustration library stores a local copy with source, permission and hash under
   `~/Course Kit/Illustrations`. Use simple SVG shapes or PNG files, including manual Canva exports.
   Select **Illustrate** on each scene that needs the chosen image.
4. Write the question, correct answer, distractor and explanation. Download a JSON script before
   leaving the page to resume later. Re-select artwork after restoring. Saving creates a fresh
   project under `~/Course Kit`. Existing projects and Python scenes remain untouched.
5. Enable editing in the saved project to build a video. Review the job before running it.
   The desktop launcher installs the authoring dependencies. Manim, native rendering dependencies
   and a configured voice environment are separate. See the [render setup](../README.md).
6. In **Share → Static website**, review activity prompts and download the ZIP. A text edition
   is available before rendering. Unzip into a static host's publishing folder. For GitHub Pages
   use a dedicated publishing branch or Pages artifact. For Netlify select the extracted directory.
   Keep the source project private. Check the learner pages before publication. This export copies
   prompts and narration as written, so remove confidential text yourself. It does not collect
   grades or run Python. Keep the Streamlit app for simulations.

## Command line

Run these commands in the installed environment. Ollama must already serve the selected model.
The outline command prints a proposal. The create command expects the reviewed JSON downloaded
from Studio. The model never supplies executable code.

```sh
course-kit lesson outline notes.txt --model YOUR_MODEL
course-kit lesson create lesson.json --output ./courses
```

Local chat endpoints use HTTP on 127.0.0.1 or ::1. A remote endpoint requires HTTPS and
`--allow-remote`. Bind an optional bearer key to a specific URL by setting both
`COURSE_KIT_AUTHOR_KEY` and `COURSE_KIT_AUTHOR_ENDPOINT` outside the repository.
Never put secrets in notes or URLs. A provider may charge for each request. There is no automatic
provider fallback. The existing Copilot and command backends remain available for coding tasks.

From the course directory, preview the static export before writing a new archive.

```sh
course-kit site --preview
course-kit site --text-only --out reading.zip
course-kit site --out with-video.zip
course-kit site --profile public-media.json --out lightweight.zip
```

For external media, upload public MP4 and VTT objects separately using names such as
`part01-S01.mp4` and `part01-S01.vtt`. Set the profile to
`{"provider":"external","base":"https://media.example.org/course"}` or use the existing
GitHub Releases, S3 or Supabase adapter. Configure CORS and byte ranges. Verification downloads
each object to compare hashes and may incur bandwidth charges. The ZIP contains only HTML in this mode.
Avoid committing media to the website repository. Redeploy a previous ZIP to roll back a static site
and keep the corresponding external media revision available.

## Rehearsal on 18 December 2026

A Debian 13 CPU workspace with about 9.7 GiB RAM ran llama-cpp-python 0.3.38 with three threads
and a 2,048-token context. The [Qwen2.5 0.5B Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF)
Q4_K_M file matched the publisher's SHA-256
`74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.
The model metadata lists Apache 2.0. The local chat request including model startup took 4.5 seconds.
It produced repeated headings and markup. Validation rejected the first script. Three selected,
cleaned sentences correctly illustrated a sensor correction from 10 m towards 14 m at gain 0.25.

The test used Kokoro ONNX audio files as imported WAVs, independently of the bundled voice installer.
A repeat synthesis test was stopped by automatic review over unexpected telemetry. The remaining
render tests used existing WAV files with outbound connections blocked. Manim 0.19 rendered both
the reviewed local-model and manual examples with the same SVG. Removing the SVG caused a render
failure. Restoring it and rebuilding produced H.264/AAC video with three WebVTT cues per example
(15.87 s and 10.73 s). Nine sampled frames per lesson produced no deterministic findings. Changing
one copied illustration invalidated only its own course. These checks cover no general vision model.

Chromium opened the two Streamlit lessons and static exports under separate project paths and
verified seeking and captions on the static pages. A separate generated PDF supplied an editable scene.
Live connected providers, hosted rollback, a fully disconnected voice installation, native launchers
and the instructor usability study still need separate verification.


## Independent media origin and selective renders

A separate loopback HTTPS server served the MP4 and VTT objects to Chromium on a different
origin. The exporter verified byte ranges and full digests for both files. The archive contained
only index.html. Playback under a nested path, seeking to six seconds and all three subtitle cues
worked. Removing the media produced a 404 and no ZIP. This leaves public CDN and host configuration
unverified. In a separate test the build planner requested one render after one copied SVG changed.
The rerender cleared the stale status and the other course's video modification time did not change.


Try the [motor and robot lesson scripts](../examples/learning_cards/README.md) with the offline practice notebook. For a cached manual or connected Canva export, [copy its credit and rights into Studio](canva.md#reuse-a-cached-design-in-studio) before choosing the illustration.
