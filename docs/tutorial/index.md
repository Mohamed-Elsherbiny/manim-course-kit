# From your notes to a live course

[**Start the walkthrough →**](start.md) · [Example notes](sensor-fusion.txt)

Build a lesson about a robot that predicts a position of 10 m while its sensor reads 14 m.
By the end, you’ll have a saved course and a static website you can share with students.
The example uses plain text and needs no AI account, video renderer or paid design tool.

## Create the course

| Chapter | What you will do |
| --- | --- |
| [01 · Open Studio](start.md) | Choose Guided course and set the objective. |
| [02 · Import notes](import.md) | Turn three lines into three scenes. |
| [03 · Review scenes](scenes.md) | Verify the measurement, gap and estimate. |
| [04 · Write a question](question.md) | Add two answers and feedback. |
| [05 · Save the course](save.md) | Check the lesson in the workspace. |

## Deploy the website

| Chapter | What you will do |
| --- | --- |
| [06 · Choose a format](share.md) | Enable editing and open Share. |
| [07 · Export the website](export.md) | Create and download site.zip. |
| [08 · Run a local preview](serve.md) | Extract and serve the student files. |
| [09 · Deploy to Netlify](deploy.md) | Publish only the website folder. |
| [10 · Test as a student](verify.md) | Check navigation and practice questions. |

Each chapter includes written instructions. Recordings use a continuous counter for the 24 on-screen actions. The public upload is a separate decision and requires a hosting account. You can finish the practice exercise locally by going from chapter 08 to 10.

## Open the interactive MkDocs edition

From the repository root, run the following command using [uv](https://docs.astral.sh/uv/).

```sh
uvx --from mkdocs==1.6.1 mkdocs serve --dev-addr 127.0.0.1:8080
```

Open [the guide on port 8080](http://127.0.0.1:8080/). The MkDocs edition includes recording controls, a working student example and a local export folder checker. Keep port 8000 free for the student preview.

You can also download **course-kit-guide** under **Artifacts** in a successful [Studio guide build](https://github.com/Mohamed-Elsherbiny/manim-course-kit/actions/workflows/studio-guide.yml) while signed in to GitHub. Extract the ZIP and open `index.html`. Use the local server above for full-text search.

### For maintainers

To publish the guide itself, first check that this repository’s Pages site is available for the guide. Publishing will replace its current contents. Select **Settings → Pages → Source → GitHub Actions**. Under **Actions → Studio guide → Run workflow**, select **main**, check the publish option and run the workflow. Use the resulting Pages URL for the README button once you have verified it. This publishes the documentation and sample lesson only.
