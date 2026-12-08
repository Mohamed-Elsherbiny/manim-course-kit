# ADR 0007: Render inputs, conservative freshness and incremental build plans

Status: accepted for Phase 5 (awaiting review) · 2026-12-07

## Context

Phase 2 could verify scripts, cue audio, timing and captions against the current content, but a
video was at best "present": edits to its scene, to the course's numerical core or to a dataset
were invisible. Builds were manual (`scripts`, `narrate generate`, `render` in the right order), and
the existing fingerprints are spread over the narration manifest (cue audio keys), the timing file
(cue texts, audio durations, `experiments`) and the scripts. Phase 5 asks for a dependency model that
reuses these instead of competing with them, rebuilds only what changed, never reports stale
artifacts as current, and cannot corrupt valid outputs when interrupted.

## Decision

1. **Render inputs in the timing file (additive).** `NarratedScene` writes an optional
   `"inputs": {"format": 1, "engine": <version>, "files": {path: sha256}}` block. It holds the scene
   module, every Python module under the course root that the render imported (outside `.venv/`,
   `build/` and installed packages), and every file the scene declared with the new
   `record_input(path)`. The packager already copies the timing dict, so the block reaches
   `assets/captions/<part>/<chapter>_timing.json`. `REQUIRED_TIMING_KEYS` is unchanged, and old
   timing files stay valid.
2. **Freshness from the existing comparisons plus the inputs** (`authoring.artifacts`):
   - a timing file whose recorded inputs changed is `stale` (verified; mismatch code `inputs`);
   - a video is `current` (inferred) when its timing is current and has a usable `inputs` block;
   - a video is `stale` (inferred) when its timing is stale;
   - a video whose timing has no inputs stays `present` (presence): **unknown, never current**.

   The downstream gate fails only on the `keys` and `cues` codes, so an un-rendered scene edit in a
   course does not fail the engine gate.
3. **Build plans (`authoring.plan_build`, read-only).** Per chapter, from `chapter_artifacts`:
   - stale or missing scripts → `write_scripts` per part;
   - stale cue audio, and missing cue audio of parts that use synthesis (their manifest lists cues)
     → `narration_generate` with the cues;
   - instructor recordings are never synthesized. A recording whose rendered text changed blocks the
     chapter's render ("re-record first");
   - timing missing, invalid or stale, a missing video, or regenerated audio → `render_chapters`
     (which re-packages);
   - stale captions with a current timing and a current render in `build/` → `package_videos` only;
   - quality: requested, else the one recorded in the timing file, else draft;
   - videos of unknown freshness are listed as `unverified` and rebuilt only with
     `include_unverified`;
   - actions follow the engine order (scripts, audio, then renders).

   `BuildPlan.to_calls()` feeds `orchestration.plan_tools`, so execution uses the approved job
   worker with its postconditions (ADR 0005). `get_build_status` summarizes the statuses.
4. **Interruption-safe writes** (`course_kit._atomic`): scripts, captions, packaged timing files,
   synthesized cue WAVs and the narration manifest are written through a temporary file in the same
   folder and `os.replace`, with exactly the bytes they had before. The packager keeps its order
   (video, captions, then the timing file last). An interruption leaves old files, or a new video
   whose old timing then reads as stale or unknown, never a partial file.
5. **Commands.** `course-kit media plan [--part] [--chapter] [--quality] [--include-unverified]
   [--json]` (exit 0 when up to date, 1 otherwise) and `course-kit media update ... [--approve DIGEST]
   [--detach]` (plan and digest, exit 3; with approval, a job).

## Not decided here (deferred)

- **Course-declared build rules and Python tools** (`implementation: {"kind": "python"}` in
  `content/tools.json`). Dataset generators would become rules with inputs and outputs, and an
  `experiment_fingerprints` role would compare the timing file's `experiments`. Running course code
  from the engine needs a decision on how course functions are called in the course environment.
  No course needs it yet: renders already record the course modules, so code changes are seen.
  Recorded data files are seen when scenes call `record_input`.

## Consequences

- Existing manifests, timing files, captions and scripts remain valid, byte for byte. Courses see
  "unverified" videos until they re-render with this engine: conservative, by design.
- A no-change build plan is empty and lists every reusable file. Narration, lexicon and scene edits
  invalidate only the chapters and cues they reach. Learner-app or styling code that no scene
  imports triggers nothing.
- Data files a scene reads without `record_input` are not tracked. The template documents the call.
