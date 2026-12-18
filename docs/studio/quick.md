---
title: Quick course
heading: From PDF to narrated video
label: 01 / QUICK COURSE
film: quick
summary: Upload a PDF, check the script, listen to a voice and generate a lesson in Studio.
alt: Ten steps showing a PDF upload, local draft, corrections, Heart preview, video rendering and downloads.
---

## Try the robot lesson

[Download the PDF](sample/robot.pdf) and [play the finished video](#finished). The recording shortens the waits. Studio already had the video tools and voice installed.

## Open Studio

1. Install [uv](https://docs.astral.sh/uv/) and extract the [latest source ZIP](https://github.com/Mohamed-Elsherbiny/manim-course-kit/archive/refs/heads/main.zip).
2. Open **Course Studio.command** on macOS or **Course Studio.cmd** on Windows. On Linux, run `uv run --locked --no-dev --extra factory course-kit studio --edit` in the extracted folder.
3. Choose **Quick course**. Upload the PDF or paste a passage. Studio reads up to 20 pages and 24,000 characters from searchable PDFs.

## Draft and check

For automatic drafting, run [Ollama](https://ollama.com/) with a downloaded chat model. For example, run `ollama pull qwen2.5:3b`, then click **Refresh local models**, select the model and click **Draft lesson**. The recording uses **robot-guide**, a local name for Qwen2.5 0.5B Instruct.

Without Ollama, fill in the fields yourself. For a ready-made example, click **Try a sensor estimation example** and choose **Write it myself** if prompted.

Check every line. The small model put the answer in the question. We edited the script and quiz before recording. Ask “What is the updated position?” and use **11 m** and **14 m**. The correction is a quarter of the four-metre gap.

## Listen and generate

1. Choose **Heart**, **Bella** or **Michael**. On the first run, allow downloads. Video tools and Kokoro voices can take several GB. Check [Manim prerequisites](https://docs.manim.community/en/stable/installation.html) if setup fails.
2. Click **Preview narration** and press play. Preview again if you change the first line or voice.
3. Click **Generate course**. Play the draft and download the MP4, captions and student website ZIP. **Open course** lets you continue editing.

Turn off **Include a narrated video** for a text-only website. You can skip voice setup and preview.

<span id="finished"></span>
