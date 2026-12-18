# 01 · Open Studio

[All chapters](index.md)

![Choose Guided course and enter the title and objective.](media/start.gif)

Install [uv](https://docs.astral.sh/uv/) and extract the [Course Kit source ZIP](https://github.com/Mohamed-Elsherbiny/manim-course-kit/archive/refs/heads/main.zip). Open **Course Studio.command** on macOS or **Course Studio.cmd** on Windows. Keep its window open while you work.

Alternatively, run this from the extracted project folder. First launch downloads dependencies.

```sh
uv run --locked --no-dev --extra factory course-kit studio --edit
```

1. In **Create a lesson**, choose **Guided course**. If Studio opens an existing project, select **Create a lesson** in the sidebar first.
2. Enter `Robot position estimation` as the lesson title.
3. Enter `Update a position estimate using a Kalman gain.` as the objective.

**Check** that the next section says **Draft the lesson**.

---

[**Import three lines of notes →**](import.md)
