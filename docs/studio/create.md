---
title: Create a course
heading: Create a course
label: 01 / CREATE
film: create
summary: Import the robot example, review three scenes and add a question.
alt: Guided course creation from a blank lesson to the saved robot position exercise.
---

## Open Studio

Download the [source ZIP](https://github.com/Mohamed-Elsherbiny/manim-course-kit/archive/refs/heads/main.zip) and install [uv](https://docs.astral.sh/uv/). Extract the project and run this in the folder containing `pyproject.toml`. This includes the render tools for the next step.

    uv run --locked --no-dev --extra factory --extra render course-kit studio --edit

If Manim installation fails, check the [platform prerequisites](https://docs.manim.community/en/stable/installation.html). Keep the terminal open.

## Follow the recording

1. Choose **Create a lesson → Guided course**. Enter **Robot position estimation** and the goal **Update a position estimate using a Kalman gain.**
2. Save [robot.txt](sample/robot.txt). Leave **Teaching notes** empty. Upload the file and click **Extract text locally**.
3. Keep **My own notes**. Choose **Use one scene per line**. Keep the three lines unchanged to match the supplied audio.
4. Ask **What is the updated position?** Enter **11 m** as correct and **14 m** as the alternative. Explain that 10 + 0.25 × (14 − 10) = 11 m.
5. Click **Approve and save course**. Note the new lesson folder under **Course Kit** in your home directory.

The lesson is saved when you see **Prediction** and **Reflection**. Next, add the voice files and render it.
