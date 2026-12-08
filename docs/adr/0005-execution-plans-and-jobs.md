# ADR 0005: Execution plans, approvals and jobs run by a detached worker

Status: accepted for Phase 4 (awaiting review) · 2026-12-07

## Context

Phase 3 made every command discoverable with its effects but ran only read-only tools. The course
agent and Course Studio need to run the others (scripts, synthesis, renders, packaging, the
factory) without a person typing commands, while keeping the author in control: nothing that writes,
runs course code, synthesizes, downloads or calls the Copilot service may run without an explicit
decision. Long operations must survive a Streamlit rerun, report progress, stop on request and
resume after a failure without redoing finished work. All of this must keep the existing commands,
content and media contracts unchanged.

## Decision

1. **Plans before execution.** `orchestration.plan_tools(root, calls)` validates every call with the
   Phase 3 argument validator (fresh course reads) and returns an `ExecutionPlan`: steps, approvals,
   limits, the `basis` (SHA-256 of every `content/**/*.json` and `animations/*.py`) and a `digest`
   over all of it. Media tools (`render_chapters`, `narration_generate`, `package_videos`) become one
   step per chapter. Planning writes nothing.
2. **Approvals are derived, not chosen.** Each step's approval categories follow from the tool's
   declared effects (`write:content` → `write_content`, `write:artifacts` → `replace_media`, `render`
   → `run_course_code`, `agent` → `send_to_agent`, ...) plus `destructive` for
   `overwrite_recordings`. A plan without approvals is read-only.
3. **Approval is the digest.** `submit_job(root, plan, approve=digest)` refuses a wrong digest, a
   modified plan (digest recomputed) and a plan whose basis no longer matches the course. Approving
   the digest approves exactly these steps, arguments and limits on this content.
4. **One detached worker per job.** The job lives in `build/studio/jobs/<job_id>/` (`plan.json`,
   `job.json` with `format: 1`, `steps/<step>.log`, `worker.log`). The worker
   (`python -m course_kit.orchestration.worker`) runs steps in order:
   - read-only catalog tools in-process (`invoke_tool`);
   - other tools as the course's own command, built as an argument vector (never a shell string):
     `uv run --frozen [--group G] course-kit ...` in a course with `pyproject.toml` and `uv.lock` (the
     group only when the course defines it), else this interpreter's `python -m course_kit.cli`; the
     factory always runs from the engine's environment, like `course-kit build`;
   - operations (agent requests, the next factory chapter) through their registered function.

   Each command's **postcondition** is checked with the read-only services (scripts current, cue
   audio current or recorded, timing current and a video present, captions current). Exit code 0
   without a current result is a failure. The worker stops at the first failure, writes `job.json`
   atomically, beats every 2 s, and never raises.
5. **Limits and cancellation.** `Limits` (steps, step and job timeouts, agent calls, fix rounds) are
   part of the digest. A `cancel` file stops the worker, which kills the running command's process
   tree; if the worker does not stop within a few seconds, `cancel_job` kills it. On Windows,
   liveness uses `OpenProcess`/`GetExitCodeProcess` with the process creation time, so a reused PID
   is not mistaken for the worker (`os.kill(pid, 0)` would terminate a process there).
6. **One writing job per course.** A plan with approvals takes `build/studio/active.lock`
   (exclusive create). A lock whose job is no longer active (finished, or its worker died) is taken
   over. A running job whose worker died reads as `interrupted`.
7. **Resume without repeating finished work.** `resume_job(root, job_id, approve=digest)` reruns the
   steps that did not succeed. After each successful step the job records the content basis; when
   the course changed since then (anything but the job's own results), the job becomes `stale` and
   must be planned again.
8. **Command surface.** `course-kit tools run NAME` prints the plan and its digest for a tool that is
   not read-only (exit 3) and runs it with `--approve DIGEST` (following the job, or `--detach`);
   `course-kit jobs list|show|log|cancel|resume`. Existing commands are unchanged.

## Consequences

- Studio and the agent can run builds and agents with one approval model, from any process, and
  survive reruns, interruptions and failures.
- This is **not a sandbox**: an approved command runs with the user's rights, and course scenes and
  generators are arbitrary Python. Approvals make the decision explicit; they do not contain code.
- Job files live under the course's ignored `build/` folder and are created only by an explicit
  submit. Planning, listing and reading jobs write nothing.
- The Phase 3 descriptors now say "runs only through an approved execution plan"; `narrate preview`
  and `course-kit new|revise` stay command-line only. `invoke_tool` still refuses non-read tools.
