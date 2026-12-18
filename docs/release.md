# Upgrading to the stable v1 core

Use the [GitHub wheel and installation guide](v1.md) with Python 3.12. The previous [candidate](rc1.md) remains available for comparison. Hosted and live provider checks are experimental for 1.1.

## Instructor walkthrough

1. Start with a trusted checkout. Use Python 3.12 and run `uv sync --locked`. Preview the [example app](../tests/fixture_course/app.py) from the repository root with `uv run streamlit run tests/fixture_course/app.py` after setting COURSE_ROOT to the absolute path of tests/fixture_course. Select D01 and try the activity. This example deliberately works without packaged media.
2. In your own course run `course-kit validate` and `course-kit exercises check`. Review the [storyboard](storyboards.md), [Canva assets](canva.md), [scientific inputs](science.md) and [frame report](quality.md). Review scientific computations separately from visual quality.
3. Preview learner, teacher and [instructor review](learning.md) views separately. Keep keys out of public output. Generate the [learner pack](distribution.md).
4. For a personal course, run Streamlit locally. For guest access, run `course-kit deploy guide` and follow the [hosting guide](streamlit-cloud.md). The host owner connects GitHub and selects the app branch. No database or identity provider is required for guest lessons.
5. For [classroom](classroom.md) tracking the owner configures identity, storage and reviewer grants. Test with synthetic accounts first. Repeat with a [second course](catalog.md) using overlapping chapter IDs and separate enrollments. Check playback and submission isolation after switching. Keep a compatible backup before changing a connected app.

## Upgrade and rollback

Use a clean disposable checkout of the 0.3 course. Record its commit, template revision, dependency lock, media hashes and database backup separately. Schema 1 remains compatible. The optional migration only declares the formerly implicit schema in content/course.json. It does not update the template or touch the database. Review the printed digest before applying each direction.

```sh
course-kit migrate
course-kit migrate --backup ../course-before.json --approve FORWARD_DIGEST
course-kit validate
course-kit migrate --restore --backup ../course-before.json
course-kit migrate --restore --backup ../course-before.json --approve REVERSE_DIGEST
```

Later manifest edits block automatic rollback. Reconcile those manually in a copy. For a Copier upgrade compare a freshly generated course with the old template, retain custom modules and review every change before committing. Rebuild stale lessons. Follow [reference migration](classroom-migration.md) and [recovery](streamlit-cloud.md#verify-a-guest-revision-and-rehearse-recovery) for stateful deployments.

## Contributor checks

Preserve the [compatibility contract](COMPATIBILITY_CONTRACT.md). Extend with optional keyword arguments. Before removing a public interface document the replacement, warn callers, add a regression test covering both paths and publish a migration window. Keep schema, database and distribution versions separate.

```sh
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv build --wheel --out-dir dist
uv venv --python 3.12 .wheel-test
uv pip install --python .wheel-test/bin/python dist/*.whl
.wheel-test/bin/python scripts/check_wheel.py
```

Use a new output directory with exactly one wheel. On Windows choose Scripts/python.exe in the environment. The wheel script checks bundled templates, guest navigation, a reversible 0.3 upgrade, SQLite recovery and course isolation. Use Python Playwright with Chromium installed and KIT_BROWSER_VIDEO set to an absolute local MP4 path for the keyboard and captions test in tests/test_learning.py. Check screen reader announcements, focus, captions, zoom and contrast manually as well.

## Release evidence and backlog

The development wheel passed the local fixture run in 1.24 seconds on Python 3.12.16. Use 20 seconds per AppTest run as a smoke timeout. The [draft benchmark](hybrid-benchmark.md) records single-run times. Measure repeated cold and warm runs on the same runner before setting render regression thresholds. Use no paid calls in CI. Keep live model review opt-in with a separately approved spend limit.

Publish the stable core only after the release commit passes both platform suites, clean wheel and browser checks, teaching review, upgrade render, Moodle import and disposable email staging. Track the independent experimental work in the [1.1 roadmap](../ROADMAP.md). Record each platform, revision, outcome and remaining work in [progress](progress.md). Before a release, update version, changelog and release notes together, rebuild and retest the exact wheel and record its digest and tag. Maintain regression fixtures for old schema files, account isolation, translated editions, storage access, browser changes and provider failures.

### Rehearse a shared deployment locally

After the clean wheel check, install Copier and Plotly into the same environment and run the following from the kit repository.

```sh
uv pip install --python .wheel-test/bin/python copier plotly
.wheel-test/bin/python scripts/check_catalog_wheel.py
```

The check creates two disposable courses from the installed template, initializes their Cloud profiles, confirms that incomplete courses fail the publication checks and visits S01 in each guest course. No hosting account is used. Repeat with real packaged media, reviewer grants and staging accounts for the hosted test.

### Automated regression budgets

The Ubuntu upgrade job starts at v0.3.0, edits a disposable course and applies the current template with Copier. It checks retained local edits and renders the first chapter with Manim and LaTeX. The first run took 11.06 seconds including verification of 12 sample frames. The 60-second limit allows roughly five times that baseline on shared runners. Dependency installation is timed separately. Caption drift, missing experiment fingerprints or missing samples fail the job. Inspect each visual warning before approving a course.

The first candidate wheel rehearsal took 1.30 seconds and three repeats took 0.83, 0.78 and 0.80 seconds. Keep the 20-second AppTest timeout for cold runners. The separate browser job checks keyboard interaction, captions and seeking. Use `scripts/check_guest.py` with KIT_BROWSER_VIDEO to run a temporary guest app with a known Git revision. For hosted evidence use the [staging command](streamlit-cloud.md#verify-a-guest-revision-and-rehearse-recovery). CI uses synthetic records, public packages and loopback review servers with a zero external model budget.
