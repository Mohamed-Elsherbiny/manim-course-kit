---
title: Render a video
heading: Render a video
label: 03 / RENDER
film: render
summary: Add narration, watch Manim build an MP4 and play all three scenes in Studio.
alt: Studio checks three recordings, prepares a draft job, renders the chapter and plays the resulting video.
---

## Add the sample voice

[Download the three WAV files](sample/voice.zip). Extract **voice.zip** into the new lesson folder beside **streamlit_app.py**. The first file should be at:

    assets/audio/part01/S01_c01.wav

The folder should also contain **S01_c02.wav** and **S01_c03.wav**. These are prerecorded synthetic lines for [robot.txt](sample/robot.txt). Use your own matching recordings if you change the text.

## Build and preview

1. Click **Refresh** in Studio. Enable **Guided workspace** if needed, then **Enable editing for this course**.
2. Open **Narration**. Look for three green **recording** entries. If one is missing, check the file names and folder before continuing.
3. Select **Build → chapter → draft**. Click **Prepare build job**.
4. Check the planned actions. For this example you should see **Render and package chapters**. Approve only a course you trust, then choose **Approve … and start**.
5. Wait for **succeeded**. The recording shortens the wait. Click **Preview**, scroll to the player and press **Play**.

If the job fails, open **Jobs** and inspect the log. If you see **Everything in scope is up to date**, go straight to **Preview**.

The finished file is **assets/video/part01/S01.mp4**. Switch from **draft** to **final** for a higher-resolution render.
