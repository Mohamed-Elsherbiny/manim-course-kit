# Manim Course Kit 1.0.0rc1

This GitHub prerelease is for evaluation in a separate Python 3.12 environment. The stable PyPI channel stays on the previous release. Keep a backup of your course and classroom database before testing.

## Install

Download the wheel and SHA256SUMS from the release. Check the digest, then run these commands in the download directory with your virtual environment active.

```sh
python -m pip install ./manim_course_kit-1.0.0rc1-py3-none-any.whl
course-kit --help
```

For course creation and PDF or PowerPoint exports use `python -m pip install "./manim_course_kit-1.0.0rc1-py3-none-any.whl[factory,handouts]"`. Rendering, narration and classroom providers have their own optional dependencies. Generated courses reference this GitHub tag.

## What to try

- Compose Canva artwork and Manim diagrams with cue timing, captions and evidence frames.
- Use prediction prompts, transcript search and instructor-reviewed numerical feedback.
- Generate learner and instructor materials separately. Check English and French editions for stale scripts or media.
- Preview a shared course catalog. Use the publishing wizard and rehearse a SQLite restore before switching a deployment.

## Known limitations

The six-chapter migration and paired renders, live Canva REST jobs, paid model review, SMTP and account mapping, remote storage and Moodle, and hosted multi-course rollback still need verification. Guest lessons work without identity and database setup. A hosted classroom requires provider configuration. Do not migrate production based on this prerelease alone.

[Installation, upgrade and rollback](https://github.com/Mohamed-Elsherbiny/manim-course-kit/blob/v1.0.0rc1/docs/release.md) · [Outstanding work](https://github.com/Mohamed-Elsherbiny/manim-course-kit/blob/v1.0.0rc1/ROADMAP.md)
