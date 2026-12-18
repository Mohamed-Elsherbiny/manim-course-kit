# course-kit

[![Open the MkDocs video guide](docs/studio/sample/guide.svg)](https://manim-course-kit-guide.mose-05.chatgpt.site/)

**[Quick course · PDF to narrated video](https://manim-course-kit-guide.mose-05.chatgpt.site/quick.html)** · [Download the latest Studio ZIP](https://github.com/Mohamed-Elsherbiny/manim-course-kit/archive/refs/heads/main.zip)

Open **Quick course** in Studio. Draft locally with Ollama or write the lesson yourself. Review the script, preview a Kokoro voice and select **Generate course** for a draft MP4, captions and a student website. No Copilot subscription is required.

[Create a lesson](https://manim-course-kit-guide.mose-05.chatgpt.site/create.html) · **[Watch Studio generate a video](https://manim-course-kit-guide.mose-05.chatgpt.site/render.html)** · [Publish with captions](https://manim-course-kit-guide.mose-05.chatgpt.site/publish.html)

[Development roadmap](ROADMAP.md) · [Current checkpoint](docs/progress.md) · [Upgrade and release guide](docs/release.md)

**Stable core 1.0.0** · [GitHub download](https://github.com/Mohamed-Elsherbiny/manim-course-kit/releases/tag/v1.0.0) · [Install and upgrade](docs/v1.md). Live Canva REST, general vision review and hosted rollout remain experimental for 1.1.

The shared engine behind narrated **Manim + Streamlit** courses. A course built with it consists of:

- pre-rendered **Manim Community Edition** chapter videos, each beat timed to a narration cue;
- **offline narration** synthesized with Kokoro-82M (or instructor recordings), cached per cue;
- browser-ready **MP4 + WebVTT captions** and measured cue timings;
- a **Streamlit app** whose chapter pages follow the **pedagogical strategy** chosen for each part
  (*Predict → Watch → Explore → Reflect* by default; also Predict–Observe–Explain, inquiry-based,
  worked examples with practice, problem-based, project-based and mastery learning), with a part
  overview, a knowledge check, a downloadable progress summary, an instructor guide and silent
  **teacher slides** (one per cue) built from the same video.

The course supplies only its subject matter: the numerical core, the Manim scenes, the interactive
activities and the content JSON. course-kit also contains the **Copier template** for new courses
(`copier.yml`, `template/`) and a **course factory** that builds a course from your own material.

## How it works

### 1. From your material to a course

The factory turns a folder of material into a course one checked step at a time: the agent writes,
deterministic checks verify, each passed step is a Git commit, then media is produced offline.

```mermaid
flowchart LR
    subgraph IN["📂 Your material"]
        direction TB
        M1["📊 Slides · 📄 PDF · 📝 Word"]
        M2["📓 Notebooks · 💻 Code"]
        M3["📈 CSV data · 🖼️ Images"]
        M4["🎯 brief.md (optional)"]
    end

    ING["🔄 Ingest<br/>markitdown · Office · notebooks<br/>→ sources/md + digest.md"]

    subgraph AG["🤖 Copilot agent, one step at a time"]
        direction TB
        A1["🗺️ Outline<br/>parts · chapters · activities<br/>+ a strategy per part"]
        A2["📐 Part specification"]
        A3["✍️ Chapter<br/>lesson.json · narration cues<br/>Manim scene · activity · tests"]
        A1 --> A2 --> A3
    end

    CHK{"✅ Checks<br/>validate · ruff · pytest"}
    FIX["🔧 Fix round<br/>(at most N)"]
    GIT["📌 Git commit<br/>per passed step"]

    subgraph MEDIA["🎬 Media, offline"]
        direction TB
        V1["🎙️ Kokoro-82M<br/>one WAV per cue"]
        V2["🎞️ Manim render<br/>each beat timed to its cue"]
        V3["📦 Package<br/>MP4 + WebVTT + timing"]
        V4["👀 Frame review<br/>by the agent"]
        V1 --> V2 --> V3 --> V4
    end

    APP["🖥️ Streamlit course app<br/>chapter steps of each part's strategy<br/>+ teacher slides"]

    IN --> ING --> A1
    A3 --> CHK
    CHK -- "fails" --> FIX --> CHK
    CHK -- "passes" --> GIT --> V1
    V4 --> APP
    APP -. "course-kit revise / build" .-> A1

    classDef input fill:#E8F1FB,stroke:#4A90D9,color:#1B2636
    classDef agent fill:#F3E8FB,stroke:#8E44AD,color:#1B2636
    classDef check fill:#FFF6DB,stroke:#D4A017,color:#1B2636
    classDef media fill:#E6F6EE,stroke:#27AE60,color:#1B2636
    classDef app fill:#FDEBE3,stroke:#D35400,color:#1B2636
    class M1,M2,M3,M4,ING input
    class A1,A2,A3 agent
    class CHK,FIX,GIT check
    class V1,V2,V3,V4 media
    class APP app
```

### 2. What one chapter's media is made of

Every generated file is derived from content you can edit. When something changes,
`course-kit media plan` follows these arrows and rebuilds only what is downstream of the change
(for example, editing one cue's text regenerates that cue's audio and re-renders that chapter,
nothing else).

```mermaid
flowchart LR
    N["💬 Narration cue text<br/>content/part/narration/S01.json"]
    L["📋 Lesson fields<br/>title · objective · questions"]
    P["🔤 Pronunciation +<br/>voice settings"]
    SC["🎨 Scene code + course core<br/>animations/ · src/ · data"]

    S["📜 Readable script<br/>S01_script.md"]
    W["🎙️ Cue audio<br/>S01_c01.wav … (cached by text + voice)"]
    T["⏱️ Timing<br/>S01_timing.json (+ render inputs)"]
    C["💬 Captions<br/>S01.vtt"]
    VID["🎬 Video<br/>S01.mp4"]
    UI["🖥️ Learner app +<br/>👩‍🏫 teacher slides"]

    N --> S
    L --> S
    N --> W
    P --> W
    W --> T
    N --> T
    SC --> T
    T --> C
    T --> VID
    C --> UI
    VID --> UI

    classDef src fill:#E8F1FB,stroke:#4A90D9,color:#1B2636
    classDef gen fill:#E6F6EE,stroke:#27AE60,color:#1B2636
    classDef out fill:#FDEBE3,stroke:#D35400,color:#1B2636
    class N,L,P,SC src
    class S,W,T,C,VID gen
    class UI out
```

### 3. The layers of the project

Learners only ever use the course's own app. Authors work through Course Studio or the command
line; anything that writes, renders, synthesizes or calls the agent runs as a plan they approved.

```mermaid
flowchart TB
    subgraph USERS["👥 Who uses it"]
        direction LR
        AU["✍️ Author / teacher"]
        LE["🎓 Learners"]
    end

    subgraph STUDIO["🛠️ Course Studio · course-kit studio (localhost:8601)"]
        direction LR
        SX["🗂️ Explorer"]
        SW["📖 Lesson workspace"]
        SA["🤖 Assistant · 🏗️ Build · 📋 Jobs"]
    end

    subgraph ORCH["⚙️ Orchestration · plans approved by digest"]
        direction LR
        O1["📝 Plans + approvals"]
        O2["🏃 Job worker<br/>logs · cancel · resume"]
        O3["🌿 Agent worktrees<br/>reviewed change sets"]
    end

    subgraph SERV["🔎 Authoring services · read-only + validated edits"]
        direction LR
        S1["inspect · list lessons"]
        S2["artifact status · build plan"]
        S3["validate · edit proposals"]
        S4["🧰 tool registry"]
    end

    subgraph ENG["🧱 Engine"]
        direction LR
        E1["registry + validate"]
        E2["🎙️ narration"]
        E3["🎞️ Manim scenes + packaging"]
        E4["🖥️ lesson app shell"]
        E5["🏭 factory + template"]
    end

    subgraph COURSE["📚 A course repository"]
        direction LR
        C1["content/*.json"]
        C2["animations/ · src/ · data/"]
        C3["assets/ video · captions · audio"]
        C4["streamlit_app.py"]
    end

    AU --> STUDIO
    AU -. "CLI: new · revise · build · media" .-> ORCH
    STUDIO --> SERV
    STUDIO --> ORCH
    ORCH --> SERV
    ORCH -- "uv run course-kit … in the course" --> ENG
    SERV --> ENG
    ENG --> COURSE
    LE --> C4
    C4 --> E4

    classDef studio fill:#FDEBE3,stroke:#D35400,color:#1B2636
    classDef orch fill:#F3E8FB,stroke:#8E44AD,color:#1B2636
    classDef serv fill:#FFF6DB,stroke:#D4A017,color:#1B2636
    classDef eng fill:#E6F6EE,stroke:#27AE60,color:#1B2636
    classDef course fill:#E8F1FB,stroke:#4A90D9,color:#1B2636
    class SX,SW,SA studio
    class O1,O2,O3 orch
    class S1,S2,S3,S4 serv
    class E1,E2,E3,E4,E5 eng
    class C1,C2,C3,C4 course
```

## Quick start: a new course

```powershell
# 1. Once per machine (details in "Installation" below)
uv tool install --python 3.12 "manim-course-kit[factory]"   # or --editable "path\to\manim-course-kit[factory]"
copilot login

# 2. Create the course from a folder of material: outline + a complete first chapter (video included)
#    --model chooses the AI model that writes the course (omit it, or use "auto", for Copilot's default;
#    the names your plan offers are listed by /model in an interactive `copilot` session)
course-kit new C:\path\to\materials C:\path\to\my_course --lang en --model claude-sonnet-4.5

# 3. Review it: the course app opens by itself; Course Studio shows content, media status and problems
cd C:\path\to\my_course
course-kit studio --edit                 # http://localhost:8601 (read-only until you enable editing)

# 4. Iterate on the preview, then build the rest
course-kit revise "what to change"
course-kit build                         # every remaining chapter (resumable; --limit N for a few)
                                         # reuses the model from step 2; --model NAME switches it from now on

# 5. After later edits, rebuild only what changed
uv run course-kit media plan
uv run course-kit media update --approve DIGEST   # DIGEST is printed by `media update` without --approve
```

Without Copilot, `uvx copier copy --vcs-ref HEAD <course-kit checkout> my_course` creates the
template's example course instead (see the end of the next section).

## Build a course from your material (course factory)

Put everything you want the course to use in one folder: PowerPoint, Word, Excel, PDF, LaTeX,
Markdown, notebooks, code examples, data files, images, ZIP archives. Optionally add a `brief.md`
(title, audience, goals, tone, notation, scope, wishes); it overrides what the agent infers. How the material is read:

- **Slides and documents** go through markitdown. Files it cannot open, such as decks protected by
  a sensitivity label or legacy `.ppt`/`.doc`, are read through PowerPoint or Word on your PC, with
  your own rights. Every slide is also exported as a picture, so figures are not lost.
- **Notebooks** keep their markdown, code and outputs; plots become images.
- **CSV/TSV data** become a summary (size, first rows, column ranges). The full file stays in
  `sources/raw/` for activities that want real data.
- **ZIP archives** are unpacked; identical files are listed once.
- **Videos and audio** are listed but not converted; describe them in `brief.md` if they matter.

Running `course-kit new` again on the same course re-reads only new, changed or previously failed
files. Then:

```powershell
course-kit new C:\path\to\materials C:\path\to\my_course --lang en     # or --lang fr
course-kit new C:\path\to\materials C:\path\to\my_course --strategy worked_examples   # or --strategy auto
```

This scaffolds the course from the template, converts the material to Markdown in `sources/`
(`sources/digest.md` lists everything), installs the course environment and lets the agent write
`docs/course_brief.md`, `docs/course_outline.md|json` (parts, chapters, activities, mapped to your
sources) and the Part 1 specification, then **build the first chapter completely**: lesson
content, narration, Manim scene, interactive activity and tests. The factory then synthesizes the
narration, renders a draft video, lets the agent review the video frames (and fix the layout),
writes `docs/factory_report.md` and opens the app on the result.

Review the preview in the app and the outline, then either iterate or build everything:

```powershell
cd C:\path\to\my_course
course-kit revise "Use the cart example from the slides in chapter 1; less algebra in the narration"
course-kit revise --file my_feedback.md
course-kit build                    # every remaining chapter and part, then docs/factory_report.md
course-kit build --limit 3          # only the next three chapters
course-kit build --quality final    # also render 1920x1080 videos at the end
course-kit progress                 # steps, time, premium requests, last failure
```

How it works and what to expect:

- **Agent.** Each step is one headless run of the GitHub Copilot CLI (`copilot -p`) in the course
  folder, using the course's own instructions and skills (`.github/`). The prompts are saved in
  `build/factory/prompts/`, transcripts and usage in `build/factory/logs|usage/`. The agent may
  edit files and run commands in the course but cannot push or rewrite Git history.
- **Checks after every step.** `course-kit validate`, `ruff` and `pytest` run automatically;
  failures go back to the agent (`--max-fix-rounds`, default 2). Render errors are fixed the same
  way. Every passed step is a Git commit (`factory: ...`), so `git log` / `git diff` show what
  each step did and anything can be reverted.
- **Resumable.** State lives in `build/factory/state.json`. If a step fails or you stop the
  command, fix the cause (if any) and run the same command again: finished steps are skipped.
- **Your material stays local** except what the agent reads and sends to GitHub Copilot, exactly
  as when you use Copilot Chat. Narration is synthesized offline. `sources/raw/` (copies of your
  files) and `sources/images/` (extracted pictures) are not committed; the Markdown conversions are.
- **Options.** `--no-media` (content and activities only, no LaTeX needed), `--no-narration`
  (silent captioned videos), `--no-review-frames`, `--model`, `--agent`, `--agent-command`,
  `--agent-timeout` (minutes per agent call), `--parts-hint "two parts of about eight chapters"`,
  `--strategy` (the [pedagogical strategy](#pedagogical-strategies) of every part, default `pwer`;
  `auto` lets the outline choose one per part and record why), `--exercises auto|always|never`
  ([coding exercises](#coding-exercises): `auto`, the default, adds them to chapters that teach a
  method learners should implement; `always` to every chapter; `never` to none).
  Options given once are remembered for later `build`/`revise` runs (and prefill Course Studio).
- **Choosing the agent and its model.** `--model NAME` picks the Copilot model (names depend on your
  Copilot plan; empty = the CLI's or your organization's default). `--agent command` runs any other
  agent program instead, given as a command template; it is split into arguments and never run
  through a shell, so the program must edit the course's files itself and exit 0:

  ```powershell
  course-kit build --agent command --model my-model --agent-command "my-agent --model {model} --message-file {prompt}"
  ```

  Placeholders: `{prompt}` (prompt file, absolute), `{prompt_rel}` (relative to the course), `{task}`
  ("Read the file ... and carry out the task it describes ..."), `{course}`, `{model}`, `{log}`. A
  JSON list (`["C:/Program Files/agent/agent.exe", "--file", "{prompt}"]`) avoids quoting problems.
  Unlike the Copilot backend, no tool is denied to the program; the prompt still forbids commits and
  pushes, and the checks after every step still apply.
- **Cost and time.** A chapter takes several agent calls (build, possible fixes, visual review)
  and some minutes of rendering. Every progress line starts with the wall-clock time, and every
  step reports how long it took:

  ```text
  [14:02:31] [step] chapter:part01:S02: chapter S02 Fitting a time constant
  [14:09:47]   agent finished in 6.8 min (ok)
  [14:10:33]   checks passed in 46 s
  [14:10:34] [done] chapter:part01:S02 in 8.1 min (agent 6.8 min, checks and commit 1.3 min) · elapsed 23.4 min
  [14:12:02]   narration of part01/S02: done in 1.5 min
  [14:15:40]   render part01/S02 (draft): done in 3.6 min
  ```

  Each command ends with the time per phase over all runs (scaffold, material, environment,
  outline, spec, chapter, media, review, wrapup, final) and the total, so you know how long the
  course took to create; `course-kit progress` and `docs/factory_report.md` ("Time" and "Steps")
  show the same figures with the premium requests. Generated content is a strong first draft:
  review it like a colleague's.
- **Language.** `--lang en|fr` sets `language` in `content/course.json`: the app shell is
  translated (`ui/i18n.py`), the narration uses an English (`af_heart`) or French (`ff_siwis`)
  Kokoro voice and the agent writes all learner-facing text in that language.
- **Adding material later.** Run `course-kit new <materials> <existing course>` again: only new or
  changed files are converted, then the preview steps that are already done are skipped. Ask for
  the outline change with `course-kit revise`.

Without the factory, `uvx copier copy --vcs-ref HEAD <course-kit checkout> my_course` creates the
example course only; build the parts with Copilot Chat and the skills (`add-course-part` ...).

## Installation

For v1.0.0 download the wheel from GitHub and follow the [installation steps](docs/v1.md). The following commands target the earlier PyPI channel.

course-kit is published on PyPI as **`manim-course-kit`** (the import name stays `course_kit`
and the command stays `course-kit`); the source is at
<https://github.com/Mohamed-Elsherbiny/manim-course-kit>. Install the command once, globally:

```powershell
$env:UV_NATIVE_TLS = "1"                                   # behind a TLS-inspecting proxy (the factory sets it itself)
uv tool install --python 3.12 "manim-course-kit[factory]"
copilot login                                              # once: the factory drives the Copilot CLI
```

To work on the engine itself, install from a checkout instead, editable, so engine changes apply
immediately:

```powershell
git clone https://github.com/Mohamed-Elsherbiny/manim-course-kit.git
uv tool install --python 3.12 --editable "path\to\manim-course-kit[factory]"
```

In an existing environment, `uv pip install manim-course-kit` (add `[render]`, `[narration]` or
`[factory]` as needed) installs the library.

Requirements: [uv](https://docs.astral.sh/uv/), the GitHub Copilot CLI (`winget install
GitHub.Copilot`), Git, and for videos a LaTeX distribution with `latex` and `dvisvgm` on `PATH`
(MiKTeX or TeX Live). Each course has its own environment that depends on `manim-course-kit`
from PyPI, from a checkout by path (editable), or from a Git URL (`course_kit_source` in the
template: `pypi`, `path` or `git`). `course-kit new` uses the path of an editable checkout, and
the GitHub tag for 1.0.0 and RC wheels, and otherwise the PyPI release that is installed (`>=` its version).

Courses created before 0.2.0 name the dependency `course-kit`. Because uv checks that a path or Git
source has the same name as its package, rename it to `manim-course-kit` in the course's
`pyproject.toml` (in `dependencies`, the `render`/`narration` groups and `[tool.uv.sources]`), then
run `uv lock`.

Inside a course, `uv run course-kit ...` uses that environment; outside, the global command works
for `new`, `build`, `revise` and `progress`.

The Kokoro model is downloaded once per machine into `%LOCALAPPDATA%\course-kit\models\kokoro-82m`
(shared by every course; a course's own `models/kokoro-82m` folder or `COURSE_TTS_MODEL_DIR` take
precedence).

## Course layout

```
content/course.json                       course title, parts, app texts (this file marks the course root)
content/narration_tts.json                Kokoro model, voice, speech and audio settings
content/pronunciation.json                spoken-only substitutions (never change captions)
content/tools.json                        optional course-declared tools (course-kit tools)
content/<part>/lesson.json                chapters, activities, strategy fields, knowledge check, glossary
content/<part>/narration/<chapter>.json   caption cues: {cue, beat, text}, plus equations and labels
content/<part>/narration/<chapter>_script.md   generated readable script (course-kit scripts)
animations/<part>.py                      one NarratedScene subclass per chapter
assets/audio/<part>/<chapter>_<cue>.wav   cue audio + narration_manifest.json
assets/video/<part>/<chapter>.mp4         packaged video (not committed)
assets/captions/<part>/<chapter>.vtt      captions + <chapter>_timing.json
build/                                    Manim output, timings, TTS cache, factory state/logs (not committed)
sources/                                  author material: md/ conversions, images/, index.json, digest.md (raw/ not committed)
docs/course_brief.md, docs/course_outline.md|json, docs/factory_report.md   factory plan and report
streamlit_app.py                          run(render_lab)
```

The course root is `$COURSE_ROOT` when set, otherwise the nearest directory at or above the working
directory that contains `content/course.json`.

### `content/course.json`

| Key | Meaning |
|---|---|
| `course_id`, `title` | identifier and sidebar heading |
| `language` | `en` (default) or `fr`: app shell texts and the language of the course content |
| `page_title`, `page_icon` | browser tab (optional) |
| `parts` | ordered map `part id → sidebar label` |
| `attribution` | optional Markdown shown on every part overview |
| `data_note` | optional instructor-guide line about data files; `{part_id}` is substituted |
| `runtime_modules` | extra modules `course-kit check` must find |
| `narration_preview` | `{"part": ..., "cues": ["CHAPTER/cue", ...]}` for `course-kit narrate preview` |
| `schema_version` | optional content schema version (integer; absent = 1, the only version so far); not the course-kit version |
| `pyodide_url` | optional base URL of the Pyodide distribution that runs [coding exercises](#coding-exercises) in the browser (default: jsDelivr CDN; point it at a local copy to work offline) |

### `content/<part>/lesson.json`

`part_id`, `title`, `short_title`, `media_edition`, `teaching_sequence`, `learning_outcomes`,
`glossary` (term → definition), `next_preview`, `chapters` (each: `id`, `title`, `scene_class`,
`objective`, `activity_id`, `target_duration_s`, `prediction` {question, options, feedback},
`reflection` {question, options, correct, explanation}), `activities` (id → {title, try_this,
teacher_notes, ...}) and `knowledge_check` {questions [{question, options, correct, explanation}],
closing_prompt with two `___` blanks}.

Optional metadata, checked by `course-kit validate` when present: a part's `strategy` (see
[Pedagogical strategies](#pedagogical-strategies); `"pwer"`, Predict → Watch → Explore → Reflect, is
the default) and per chapter `sources` (files under `sources/`,
for example `sources/md/notes.md.md`; never outside that folder), `prerequisites` (ids of earlier
chapters), `experiments` (the course's own experiment keys, opaque to course-kit) and `exercises`
(see [Coding exercises](#coding-exercises)). Every field,
its type and its default are listed in `docs/COMPATIBILITY_CONTRACT.md` (from `course_kit.content_schema`).

Narration text is plain speakable prose: equations and markup belong in `equations` / `labels`
(the speech pipeline rejects `\ ^ _ { } $ = < > | * # [ ]`).

### Pedagogical strategies

Each part chooses how its chapter pages teach with `"strategy"` in its `lesson.json`. Every chapter
keeps one narrated video and one activity; the strategy decides the steps around them and the extra
fields `course-kit validate` requires. Optional steps (in brackets) appear only when the chapter has
their field.

| `strategy` | Name | Chapter steps (optional in brackets) | Required fields |
|---|---|---|---|
| `pwer` | Predict → Watch → Explore → Reflect | predict → watch → explore → [code] → reflect | `prediction`, `reflection` |
| `poe` | Predict → Observe → Explain | predict → observe → test → [code] → explain → [reflect] | `prediction`, `explanation` |
| `inquiry` | Inquiry-based learning | ask → investigate → [code] → compare → conclude → [reflect] | `inquiry`, `prediction`, `conclusion` |
| `worked_examples` | Worked examples, then independent practice | watch → study → practice → apply → [code] → [reflect] | `worked_example`, `practice` |
| `problem_based` | Problem-based learning | problem → learn → investigate → [code] → solve → [reflect] | `problem`, `solution`, part `driving_problem` |
| `project_based` | Project-based learning | watch → explore → [code] → milestone → [reflect] | `milestone`, part `project` |
| `mastery` | Mastery learning | [predict] → watch → explore → [code] → master | `mastery` · chapters gated by mastery |

```mermaid
flowchart TB
    subgraph PWER["pwer (default)"]
        direction LR
        p1["🧠 Predict"] --> p2["🎬 Watch"] --> p3["🧪 Explore"] --> p4["💬 Reflect"]
    end
    subgraph POE["poe: Predict–Observe–Explain"]
        direction LR
        o1["🧠 Predict"] --> o2["🎬 Observe"] --> o3["🧪 Test it"] --> o4["✍️ Explain<br/>then the model answer"]
    end
    subgraph INQ["inquiry"]
        direction LR
        i1["❓ Ask<br/>question + hypothesis"] --> i2["🧪 Investigate<br/>evidence notes"] --> i3["🎬 Compare with<br/>the explanation"] --> i4["✍️ Conclude"]
    end
    subgraph WE["worked_examples"]
        direction LR
        w1["🎬 Watch"] --> w2["📖 Worked example<br/>one step at a time"] --> w3["🏋️ Practice<br/>graded, with hints"] --> w4["🧪 Apply"]
    end
    subgraph PBL["problem_based: one driving problem per part"]
        direction LR
        b1["🧩 Problem"] --> b2["🎬 Learn"] --> b3["🧪 Investigate"] --> b4["✍️ Solve"]
    end
    subgraph PRJ["project_based: a Project page ends the part"]
        direction LR
        j1["🎬 Watch"] --> j2["🧪 Explore"] --> j3["🚩 Milestone<br/>checklist + notes"]
    end
    subgraph MAS["mastery: the next chapter unlocks when mastered"]
        direction LR
        m1["🎬 Watch"] --> m2["🧪 Explore"] --> m3{"🏅 Mastery check<br/>score ≥ threshold?"}
        m3 -- "no: remediation, retry" --> m1
        m3 -- "yes" --> m4["🔓 Next chapter"]
    end
    PWER ~~~ POE ~~~ INQ ~~~ WE ~~~ PBL ~~~ PRJ ~~~ MAS
```

Field shapes (all in the chapter entry unless marked *part*):

- written answers `explanation`, `conclusion`, `solution`: `{prompt, model_answer, criteria?}`. The
  learner writes first, then reveals the model answer, ticks the criteria and rates their answer;
- `inquiry`: `{question, evidence_prompt?}` (the hypothesis is the chapter's `prediction`);
- `worked_example`: `{problem, steps: [{title?, work, why?}] (at least 2), answer}` (`work` may use
  `$...$` math); `practice`: graded questions `{question, options, correct, explanation, hint?}`;
- `problem`: `{statement, prompts?}`; *part* `driving_problem`: `{scenario, question, model_answer}`
  (shown on the overview and every chapter, answered on the knowledge-check page);
- `milestone`: `{task, checklist, deliverable?}`; *part* `project`: `{title, brief, deliverable,
  rubric: [{criterion, description}]}` (the Project page shows milestone progress and a rubric
  self-assessment, with its own download);
- `mastery`: `{threshold? (0 < t ≤ 1, default 0.8), questions (at least 2, graded), remediation}`.
  Later chapters, the Project page and the knowledge check stay locked for learners until the
  check passes; teacher mode opens them. The lock is a pedagogical aid kept in the browser session,
  not access control.

```json
{"part_id": "part01", "strategy": "worked_examples", "...": "...",
 "chapters": [{"id": "S01", "...": "...",
   "worked_example": {"problem": "A unit step moves the output from 0 to 2 ...",
                      "steps": [{"title": "Final value", "work": "$K = 2$", "why": "The output settles at K."},
                                {"title": "63 % point", "work": "$\\tau = 1.5$ s", "why": "One time constant."}],
                      "answer": "K = 2 and tau = 1.5 s"},
   "practice": [{"question": "A step of 2 moves the output to 6. What is K?", "options": ["3", "6"],
                 "correct": 0, "explanation": "K = 6 / 2 = 3.", "hint": "Use the first step."}]}]}
```

All answers stay in the learner's browser session; nothing is graded by an AI or stored. The
progress summary, the instructor guide (answer keys and model answers) and the readable scripts
follow the strategy; `pwer` parts are unchanged. To switch a part, add the new fields to every chapter
first, then change `strategy` (a proposal that would leave fields missing is blocked), or let Course
Studio's Assistant "Convert this part to a strategy" prepare everything as a reviewable change.
`course-kit new --strategy` picks the strategy for a new course; the template asks for it too, and
generated courses describe the strategies in `docs/pedagogical_strategies.md`.

### Coding exercises

Any chapter, whatever the strategy, can ask learners to **implement the method in Python**: its
optional `exercises` add a **Code it** step after the activity. Learners edit the starter code in a
code editor, **Run** it (printed output, errors with line numbers and Matplotlib figures are shown)
and **Check** it against exercise tests, whose assertion messages are the feedback. Hints are always
available; the solution unlocks after the first check (teacher mode shows it at once). The code
runs **in the learner's browser** with [Pyodide](https://pyodide.org) (Python in WebAssembly, in a
Web Worker with a Stop button): the Streamlit server never executes learner code. The standard
library, NumPy, SciPy, Matplotlib and pandas are available; extra pure-Python packages are installed
with micropip. The chapter's exercises also download as a Jupyter notebook (for Jupyter, JupyterLite
or Colab), with a solutions notebook in teacher mode.

```json
"exercises": [{
  "id": "gain",
  "title": "Estimate the gain from a step response",
  "prompt": "Write `estimate_gain(t, y, step)`: the steady-state gain $K$ of a step response.",
  "starter": "import numpy as np\n\ndef estimate_gain(t, y, step=1.0):\n    return 0.0  # TODO\n",
  "solution": "import numpy as np\n\ndef estimate_gain(t, y, step=1.0):\n    return float(np.mean(y[-20:])) / step\n",
  "tests": "import numpy as np\n\ndef test_gain():\n    t = np.linspace(0, 10, 201)\n    K = estimate_gain(t, 2 * (1 - np.exp(-t / 1.5)))\n    assert abs(K - 2) < 0.02, f'The gain is 2 (got {K:.3f}).'\n",
  "hints": ["Average the last samples of y."],
  "data": ["data/part01/step.csv"],
  "packages": []
}]
```

- `tests` defines top-level `test_*` functions, run after the learner's code in the same namespace;
  `data` lists small files under `data/` (at most 2 MB per exercise) copied next to the code;
- `course-kit validate` checks the shape, parses (never runs) the code and checks the data files;
  `course-kit exercises check` runs every solution (it must pass) and starter (it must fail a
  test) in the course environment, and generated courses run the same check in
  `tests/test_exercises.py`;
- `course-kit exercises notebooks [--solutions]` writes `notebooks/<part>/<chapter>.ipynb`;
- the first Run downloads Pyodide (about 10 to 20 MB, then cached by the browser). Set
  `pyodide_url` in `course.json` to a copy served next to the app for offline classrooms. Tests are
  visible in the page source: exercises are practice, not exams. The code and the check results
  stay in the browser session, like every other answer.

### `content/tools.json` (optional)

Course-declared tools for `course-kit tools` and the authoring services: each binds a read-only
engine tool (`validate`, `narration_status`) with fixed arguments. It never runs course code.

```json
{"format": 1,
 "tools": [{"name": "course_part2_audio", "title": "Audio of the recorded part",
            "uses": "narration_status", "arguments": {"part": "part02"}}]}
```

Names start with `course_`. `course-kit validate` reports invalid or duplicated declarations; they
are left out of the tool list.

## Hybrid animation

Use [cue storyboards](docs/storyboards.md) to place [Canva artwork](docs/canva.md), SVG geometry and muted clips alongside native Manim scenes. The [scientific helpers](docs/science.md) share numerical conventions and experiment checks with Streamlit labs.

## Multi-course hosting

Use the [shared Streamlit catalog](docs/catalog.md) to host several courses with one login and database. Add a folder and manifest entry per course. Access defaults to enrolled students and course reviewers.

## Command line

Run `course-kit deploy guide` from the generated course to [prepare a Streamlit deployment](docs/streamlit-cloud.md). Guest lessons need no Google login or database. Add `--classroom https://my-course.streamlit.app` for a sign-in configuration example.
See [Canva PNG import](docs/canva.md) for offline assets and selective rendering.

Run from the course root:

```powershell
uv run course-kit check                                       # packages, LaTeX, codecs, fonts, narration assets
uv run course-kit validate                                    # content checks: lessons, questions, cues, scenes, outline
uv run course-kit scripts                                     # regenerate readable *_script.md files
uv run course-kit exercises check                             # coding exercises: solutions pass, starters fail
uv run course-kit exercises notebooks --solutions             # the exercises as Jupyter notebooks (notebooks/<part>/)
uv run course-kit narrate status --part part01                # current / stale / missing per cue
uv run --group narration course-kit narrate setup             # once: download + verify Kokoro model and voice
uv run --group narration course-kit narrate preview           # 30-60 s preview with a quality report
uv run --group narration course-kit narrate generate --part part01 --all
uv run course-kit render --part part01 --chapter S01          # draft 854x480@15, then package
uv run course-kit render --part part01 --all --quality final  # 1920x1080@30
uv run course-kit probe assets/video/part01/S01.mp4
uv run course-kit frames assets/video/part01/S01.mp4 5 30     # PNG frames in build/frames
uv run course-kit tools list                                  # tools: read-only ones run, the others are planned
uv run course-kit tools describe narration_status            # arguments, effects, equivalent command
uv run course-kit tools run narration_status --arg part=part02 --json   # structured result
uv run course-kit tools run write_scripts --arg part=part01   # a tool that writes: prints its plan and digest (exit 3)
uv run course-kit tools run write_scripts --arg part=part01 --approve DIGEST   # runs the approved plan as a job
uv run course-kit media plan                                  # what is stale or missing, and what rebuilds it
uv run course-kit media update --approve DIGEST               # rebuild only that (scripts, cue audio, renders) as a job
uv run course-kit jobs list                                   # approved jobs (build/studio/jobs)
uv run course-kit studio --edit                               # Course Studio (see below)
uv run course-kit jobs show JOB_ID | log JOB_ID | cancel JOB_ID | resume JOB_ID --approve DIGEST
```

Synthesis is cached by spoken text + every model/voice/speech setting, so only changed cues are
regenerated; instructor recordings (WAVs not in the manifest) are never overwritten. The model
folder is shared per machine (see Installation).

## Python API

- `course_kit.registry`: `load_course()`, `available_parts()`, `load_part(part_id)` → `PartSpec` /
  `ChapterSpec` (paths of video, captions, timings, transcript and cue audio).
- `course_kit.video.scene` (Manim): `NarratedScene` with `with self.cue("c01"):` beats,
  `record_experiment(key, fingerprint)`, `record_input(path)` (a data file the scene reads: editing it
  makes the video stale; course modules are recorded automatically), `chapter_title()`; helpers `prose`, `named_tex`, `axes_box`,
  `curve`, `step_curve`, `markers`, `legend`; the dark palette `BG FG MUTED PANEL` and Okabe-Ito
  accents `SKY_BLUE ORANGE BLUISH_GREEN REDDISH_PURPLE YELLOW VERMILLION BLUE`; `CAPTION_SAFE_Y`.
- `course_kit.ui.app.run(render_lab)`: the whole app; `render_lab(activity_id)` draws one activity.
  Optional `hooks=AppHooks(...)` adds [account and assessment callbacks](docs/ui-hooks.md).
- `course_kit.ui.state`: `init` (create widget keys before the widget, no `value=`), `register`,
  `clear_prefix`, `keep_widget_state`, `teacher_mode`.
- `course_kit.ui.i18n`: `t(key, **values)` and the `en`/`fr` tables of every app-shell text.
- `course_kit.exercises` (standard library on import): `check(root, chapter)` runs each exercise's
  solution and starter in this process (`ExerciseCheck.ok`, `.problems()`); `run(root, exercise,
  code)`; `notebook(root, chapter, texts, solutions=False)` / `notebook_text(...)` build the Jupyter
  notebook; `RUNNER` is the test runner shared by the browser, the notebooks and `check`.
- `course_kit.ui.code_runner.code_runner(...)`: the browser code editor (Streamlit component, Pyodide).
- `course_kit.narration.tts`: settings, pronunciation lexicon, cache keys, manifests, audio levelling.
- `course_kit.validate.validate_course(root)`: the content problems reported by `course-kit validate`;
  `course_problems(root)` returns the same problems as `Problem` records (file, part, chapter, field).
- `course_kit.content_schema`: the content fields as data (`FIELDS`, `markdown_table`), the schema
  version, the supported strategies and `resolve_source(root, ref)` for chapter source paths.
- `course_kit.authoring` (services for tools such as Course Studio; standard library only,
  no Streamlit): `inspect_project(root)`, `inspect_course(root)`, `list_lessons(root)`,
  `inspect_lesson(root, chapter_id)`, `list_artifacts(root)` and `validate_project(root)`, plus
  `preview_cue_text` and `apply_proposal` (below). Each takes
  an explicit course root (never `$COURSE_ROOT` or the working folder), reads the files afresh and
  returns frozen dataclasses; only `apply_proposal` writes. Artifact statuses say whether they were `verified`,
  `inferred` or known by `presence` only (see `docs/COMPATIBILITY_CONTRACT.md`).

  ```python
  from course_kit.authoring import list_artifacts, list_lessons, validate_project

  for lesson in list_lessons("../my_course"):
      print(lesson.position, lesson.chapter_id, lesson.title)
  report = list_artifacts("../my_course")
  print(report.counts())  # {"script": {"current": 9}, "video": {"present": 9}, ...}
  print(validate_project("../my_course").ok)  # same problems as course-kit validate
  ```

  Validated change proposals (one operation so far: replace the text of a narration cue). Preview
  writes nothing. Applying is a separate decision taken after reviewing the proposal: the reviewer
  passes the proposal's `digest` as approval of that exact file change, and apply rechecks
  everything and replaces the one file atomically (ADR 0003):

  ```python
  from course_kit.authoring import apply_proposal, preview_cue_text

  # 1. Preview (nothing is written).
  proposal = preview_cue_text("../my_course", "S01", "c02", "The new narration for this cue.")

  # 2. Review: the diff, the problems the edit would add, and the expected artifact impacts.
  print(proposal.diff)  # one line of content/part01/narration/S01.json
  for d in proposal.introduced:  # an invalid proposal cannot be applied
      print("blocks:", d.message)
  for impact in proposal.impacts:  # e.g. script current -> stale (basis text), video present -> stale (render)
      print(impact.kind, impact.cue, impact.before, "->", impact.after, impact.basis)

  # 3. Decide: approval is explicit and names this proposal's digest.
  approved = proposal.valid and input(f"Apply {proposal.digest[:12]}? [y/N] ").strip().lower() == "y"

  # 4. Apply only after approval; then run the follow-up commands yourself, in the order listed
  #    (scripts, cue audio, then render at the recorded quality).
  if approved:
      result = apply_proposal("../my_course", proposal, approve=proposal.digest)
      print(result.written, result.verified)
      print("\n".join(proposal.follow_up))
  ```
- `course_kit.tools` (educational tool registry; standard library on import): `list_tools(root=None)`
  and `describe_tool(name)` list engine tools and the course's declared tools with their arguments
  (`ToolSpec.json_schema()`) and `effects`. `invoke_tool(root, name, arguments)` validates the
  arguments and runs read-only tools (`validate`, `narration_status`); the result's `lines` and
  `exit_code` equal the command's output, plus structured `data` and diagnostics. Commands that write,
  render, synthesize or run the agent run only through an approved plan (`course_kit.orchestration`,
  ADR 0004 and 0005).

  ```python
  from course_kit.tools import invoke_tool, list_tools

  print(list_tools("../my_course").names())
  result = invoke_tool("../my_course", "narration_status", {"part": "part02", "chapters": ["S10"]})
  print(result.status, result.exit_code, result.data["totals"])  # ok 0 {'current': 7}
  print("\n".join(result.lines))  # what `course-kit narrate status --part part02 --chapter S10` prints
  ```
- `plan_build(root, parts=..., chapters=..., quality=..., include_unverified=False)` lists the stale or
  missing scripts, cue audio, timing, captions and videos with their reasons, the files that can be
  reused, and the actions that rebuild the rest in engine order (`write_scripts`, `narration_generate`,
  `render_chapters` or only `package_videos`); `plan.to_calls()` feeds `orchestration.plan_tools`. Videos
  rendered before render inputs were recorded are `unverified` (freshness unknown, never reported
  current) and rebuilt only on request (ADR 0007). `get_build_status(root)` counts statuses.
- Field edits use the same preview → review → approve → apply mechanism:
  `preview_field_edit(root, FieldTarget(level, field, part_id=..., chapter_id=...), value)` for the
  fields in `course_kit.authoring.EDITABLE` (course `title`, `page_title`, `attribution`; part `title`,
  `learning_outcomes`, `teaching_sequence`; chapter `title`, `objective`, `prediction`, `reflection`,
  `sources`, `prerequisites`, `experiments`). Only that value's bytes change (an absent optional field is
  appended with the surrounding layout); `apply_proposal` accepts both proposal types.
- `course_kit.orchestration` (standard library on import): execution plans, approvals and jobs.
  `plan_tools(root, [(tool, arguments), ...])` validates every call and lists the steps (one per
  chapter for media tools), the approvals they need (for example `replace_media`, `run_course_code`,
  `send_to_agent`) and a `digest`. `submit_job(root, plan, approve=plan.digest)` runs the plan in a
  detached worker (`build/studio/jobs/<id>/`: status, step logs); `job_status`, `read_log`,
  `cancel_job` and `resume_job` follow it. Each command's result is checked afterwards with the
  read-only services (a rendered chapter's timing must be current). `plan_operation(root, name, args)`
  plans the assistant operations: `agent_revision`, `agent_explain` (the agent works in a Git worktree
  outside the course and its changes come back as a reviewable `ChangeSet`, applied with
  `assistant.apply_job_changes(root, job_id, approve=digest)`), `agent_cue_rewrite` (a new cue text for
  `preview_cue_text`) and `factory_next_chapter` (`course-kit build --limit 1`). This is not a
  sandbox: approved commands and agents run with your rights (ADR 0005, 0006).

  ```python
  from course_kit.orchestration import plan_tools, submit_job, wait_job

  plan = plan_tools(
      "../my_course",
      [
          ("narration_generate", {"part": "part01", "chapters": ["S01"]}),
          ("render_chapters", {"part": "part01", "chapters": ["S01"], "quality": "final"}),
      ],
  )
  print("\n".join(plan.describe()))  # steps, approvals, digest
  job = submit_job("../my_course", plan, approve=plan.digest)  # after the reviewer's decision
  print(wait_job("../my_course", job.job_id).status)
  ```
- `course_kit.factory`: `ingest.ingest(materials, course)`, `pipeline.Factory` (steps, checks, media,
  report) with an `Agent` (`agent.CopilotAgent`, or `agent.ScriptedAgent` in tests).

The app never imports Manim, PyAV or the speech stack, and never renders or synthesizes anything.

## Course Studio (authoring app)

### Try a lesson in the development version

Install [uv](https://docs.astral.sh/uv/) once. In a trusted checkout, double-click
**Course Studio.command** on macOS or **Course Studio.cmd** on Windows. The launcher
downloads dependencies on first use and starts a local editing session. Keep its window open.
You can also run `uv run --locked --no-dev --extra factory course-kit studio --edit`.
If a course is already open,
choose **Create a lesson** in the sidebar.

- **[Guided course](docs/guided.md)** creates a lesson from your own notes or a local model. Edit scenes,
  choose artwork and download a static website. Full course generation remains available below.
- **Offline exercise** works without a provider. Try the sensor example or enter your own notes,
  question and worked answer. Download the HTML and open it in a browser. The answer is included
  for practice. No response is collected. Save the download before leaving the session.
- **Course with Copilot** uses the existing first-chapter factory. Sign in with `copilot login`
  and use the factory prerequisites below. Add notes or trusted PDFs, slides, documents or text
  files (25 MB combined). Choose the audience, language, teaching approach and optional video.
  Review what will be sent before approving. The factory can run generated code and use paid quota.
  The reviewed request guides generation. The generated outline is available after the first build.
- Keep the tab open for progress. New builds use separate folders under `~/Course Kit`.
  After a reload, open the generated `course` folder in the sidebar. Check `build.log` in its
  parent for failures. **Guided workspace** shows one task at a time. Turn it off for all panels.
  Existing courses keep their original layout and editing permissions.


```powershell
uv run course-kit studio                                     # the current course, read-only, http://localhost:8601
uv run course-kit studio --course ..\course_a --course ..\course_b --edit
```

A separate local app (it never replaces or changes the course's own `streamlit_app.py`, which keeps
running on its port):

- **left**, the course explorer: every lesson with the status of its generated files (🟢 current,
  🟡 freshness unknown, 🔴 stale, ⚪ missing) and its validation problems;
- **center**, the lesson: content, narration with cue audio, the video with captions and teacher
  slides, the activity and a preview of the course's app, instructor material, the scene source and
  the validation results;
- **right**: the Assistant (ask the Copilot agent to revise a lesson, rewrite a cue, explain
  problems or convert a part to another pedagogical strategy; build the next outline chapter), Build
  (what is stale and the plan that rebuilds it) and Jobs (progress, logs, cancel, resume).

The Content tab shows the part's strategy, the chapter's steps and every strategy field (with an
editor and a warning for missing ones); the Instructor tab changes the part's strategy and its
`driving_problem` / `project`.

The Assistant's "Agent and model" section chooses the agent (Copilot, or another agent program by
command template) and the model for each request; it is prefilled with the course's factory settings.

Studio opens courses read-only and writes nothing until you act. With `--edit` and "Enable editing"
in the sidebar, every change is previewed first, with its diff, the validation problems it would
add or resolve, and the generated files it makes stale. It is applied only when you approve its
digest. AI changes are prepared in a Git worktree outside the course and reviewed as a diff; builds
and agents run as approved jobs (ADR 0005 to 0008). Studio listens on `localhost` only.

## Future improvements

Not implemented yet; listed so the extension points are clear.

- **Open-source and Hugging Face models as agents.** Today, `--agent command` (and the Studio
  Assistant) can already drive any agent program that edits files and runs commands. That includes
  programs that call an open-source model served locally (for example by Ollama, llama.cpp or a
  Hugging Face inference server), which also keeps your material on your machine. Planned: tested
  presets for one or two such agents, a backend that talks to an OpenAI-compatible endpoint
  directly, and usage reporting for them. A bare model is not enough: the agent loop (reading files,
  editing, running `course-kit validate`/`pytest`) is what makes a model usable here.
- **Changing the voice from Course Studio.** Today the voice is set in the course's
  `content/narration_tts.json` (`voice.name`, its `sha256` and `lang_code`, `speech.speed`; another
  pinned Kokoro revision through `model.repo_id`/`revision` and the file hashes), then
  `course-kit narrate setup` downloads and verifies it. Every cue's audio then becomes stale (the
  cache key includes the settings), so `course-kit media plan` lists new audio and a re-render for
  each chapter. Planned: a voice picker with a preview of one cue in Studio, and a proposal that
  writes the settings with the right hashes.
- **Other speech models.** Only Kokoro-82M is supported: the narration commands always create
  `KokoroEngine`. The rest of the pipeline is engine-independent (the `SpeechEngine` interface
  `synthesize(text)`, the per-cue cache, manifests, levelling and staleness tracking), so adding
  another offline engine (for example Piper, XTTS or Parler-TTS from Hugging Face) means a new
  engine module chosen by `engine` in `content/narration_tts.json`, with its own pinned download
  and verification. Until then, instructor recordings (WAVs in `assets/audio/`) replace synthesized
  cues without any code.

## Optional dependencies

- `manim-course-kit[render]`: Manim CE (bundles PyAV). Needs a LaTeX distribution with `latex` and
  `dvisvgm` on `PATH`.
- `manim-course-kit[narration]`: Kokoro 0.9.4, misaki, PyTorch (pin the versions recorded in
  `content/narration_tts.json`). French uses the espeak-ng library bundled with misaki.
- `manim-course-kit[factory]`: Copier (scaffolding) and markitdown (PowerPoint, Word, Excel, PDF, HTML and
  notebook conversion) for `course-kit new|revise|build`.

## Developing course-kit

```powershell
uv sync                                             # dev group: pytest, ruff, the factory extra
uv run pytest                                       # engine, app shell (AppTest), narration, factory
uv run ruff check . ; uv run ruff format --check .
```

The tests use the fixture course in `tests/fixture_course/` and a scripted agent; they never call
Copilot. Generic Copilot instructions and skills for courses live in `template/.github/`; copy
changes to existing courses with `uvx copier update --vcs-ref HEAD` (or by hand).

Before calling an engine change done, check the existing courses against this checkout (read-only;
it verifies which `course_kit` the course imports and never edits the course or its `uv.lock`):

```powershell
uv run python scripts/check_downstream.py ..\sysID_course                   # engine contracts + the course's pytest and ruff
uv run python scripts/check_downstream.py ..\sysID_course --contracts-only  # scripts, captions, audio keys, validate
uv run python scripts/check_downstream.py ..\sysID_course --candidate D:\worktrees\course-kit-branch
```

### Releasing

Version 1.0.0 is GitHub-only. Other releases are built and published by `.github/workflows/release.yml` with PyPI trusted publishing
(no API tokens). Bump `version` in `pyproject.toml`, add a `CHANGELOG.md` entry, then:

```bash
git tag v0.3.0 && git push origin v0.3.0      # builds and publishes to TestPyPI
gh release create v0.3.0 --generate-notes     # builds the tag and publishes to PyPI
```

The tag must match the version in `pyproject.toml`; the workflow checks it.

What courses may rely on is listed in `docs/COMPATIBILITY_CONTRACT.md`; the architecture snapshot,
roadmap and progress of the Course Studio work are in `docs/`.
