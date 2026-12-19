# Test guided authoring and delivery

These controls apply to **Guided course** and the lesson CLI. They leave the course factory, existing Copilot configuration, external commands and installed courses unchanged.

## Pick the connection policy

Set `COURSE_KIT_CHAT_MODE` before starting Studio. Use `manual` to skip model inventory and block guided chat, `local` for direct HTTP connections to 127.0.0.1 or ::1 only, or the default `standard` to keep approved HTTPS providers available. Invalid values stop the request. A local server can forward traffic itself. This setting does not isolate your operating system or block other tools, package downloads or media hosting.

Use **Check text model** after choosing a model, or run the following with a downloaded model name.

```sh
course-kit lesson probe --model MODEL
course-kit lesson probe --model MODEL --endpoint http://127.0.0.1:8080/v1/chat/completions
```

The check asks for READY and never reads a course. A different answer can indicate a formatting issue. The check cannot verify vision, code execution or factual accuracy. Remote requests can incur fees and require the remote approval option. No fallback or automatic retry occurs. You can always type your own scenes.

## Review and publish

In **Share → Static website**, open the publishing requirements to download local reports. For recorded chapters, enable **Review rendered scenes**, select a chapter and jump to a narration cue. The preview uses the packaged MP4 with its measured VTT track. Whole-second seeking may include a fraction of the preceding cue. Rebuild stale captions before previewing. Large videos over 150 MiB use a local player instead.

From a course directory, generate the same reports without uploading files.

```sh
course-kit site --plan
course-kit site --cards
```

The plan lists expected object names, missing or empty files and video plus caption bytes. It excludes timing metadata from the byte total. It does not measure video quality, hosting cost or download speed. Resolve naming collisions before external export. Follow the [static publishing instructions](guided.md) to verify files against the public origin. Keep reports private until reviewed.

Cards reuse the activity prompt and reflection question. Check that the first task requires doing something and the second asks for reasoning. Correct ambiguous prompts before sharing. Explicit solution fields and teacher notes are excluded. Content in the prompts themselves remains visible.

Static lessons link to earlier prerequisites and offer three optional next steps. Choices stay in the page. They never imply a grade. For a synthetic teacher discussion, use one activity from one group at a time.

```python
from course_kit.practice import discussion

card = {"using": "Calculate gain", "explaining": "Why subtract the offset?"}
print(discussion(card, ["explain", None, "explain", "retry", "explain", "ready"]))
```

The prototype counts missing evidence separately and withholds suggestions below five responses. Three requests for practice take priority, followed by three requests for explanation. These are exploratory thresholds. There is no persistent learner model, automatic collection or dashboard integration. Use synthetic data until the study and privacy plan are reviewed.
