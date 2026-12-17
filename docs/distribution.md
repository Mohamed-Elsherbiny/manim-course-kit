# Course editions and offline materials

From a course directory with the authoring environment and matplotlib and python-pptx installed, choose a **new** output directory each time.

```sh
course-kit handouts --part part01 --chapter S01 --figure frame.png --out build/public-S01
course-kit handouts --part part01 --chapter S01 --keys --out ../restricted-S01
course-kit bundle --part part01 --chapter S01 --out build/S01.zip
```

The deck uses full-slide images with speaker notes. The PDF uses Matplotlib mathtext and falls back to formula source for unsupported commands. Inspect long equations and use an approved PNG. The learner notebook includes exercise tests, starter code and declared data. Inspect these for answer leakage. Keep instructor keys outside public repositories. Open predictions may have no single answer. Only exercises and authored reflection or prediction answers are included.

The ZIP targets a Moodle File resource with extracted files and index.html selected as main file. It includes local video, VTT captions, transcript and media hashes. Test playback, captions and seek in your Moodle instance. No SCORM tracking, grade return or Python lab is included. To compare copies on GitHub Releases, public Supabase Storage, S3-compatible hosts or a CDN, supply trusted public HTTPS object locations via --video-url and --caption-url. Both must support two-byte Range requests and byte-identical full downloads. No uploads or access keys are needed. Do not pass signed URLs or untrusted URLs. Browser CORS and host permissions require separate verification.

## Translation review

Keep separate English and French course directories. Translate narration, labels, lesson files and glossary. Preserve IDs and numerical inputs. Generate audio and render in each root independently. In the English directory run the following after a bilingual reviewer checks labels, artwork and vocabulary. The optional terms file is a JSON object mapping English strings to required French strings.

```sh
course-kit editions ../fr --terms terms.json --review ../review-01.json --record
course-kit editions ../fr --terms terms.json --review ../review-01.json
```

The second command rejects changes to either content tree. Rebuild stale media and record a new review after checking edits. The check compares order, equations, label counts, measured timings against each edition's script, captions and recorded experiment fingerprints. Literal term checks do not infer inflections or confirm translation quality.

### Kalman pilot evidence

The development check on 2026-12-17 used separate roots and four matching cue IDs. Both videos were 1920 × 1080 at 30 fps with AAC and four WebVTT cues. English lasted 30.833 s. French lasted 35.767 s with local eSpeak NG audio at 130 words per minute, a native French opener and translated Manim labels. The shared position experiment fingerprint was `9c252dd9d4cc6e64`. The English pilot retained two review flags. Slower speech and sequential label transitions cleared five initial warnings on the French draft. Its final 12 sampled frames had no open deterministic findings. This was a lesson-level test. The pilot assets and recordings are outside the kit repository.

The glossary check caught a missing occurrence of “prédiction”. An edit to the English objective made the saved review stale and restoring the original content restored the check. Review snapshots also bind each packaged video, timing file and caption track by SHA256. A new render requires a new review even if the script stays unchanged.

### Check a public object store

Name each file with its part and chapter, for example `part01-S01.mp4` and `part01-S01.vtt`. Pass `--storage storage.json` instead of individual URLs. Select one JSON object below. The S3 adapter uses path-style public reads. The external adapter also works for a virtual-hosted bucket URL. Uploads and credentials stay outside this check.

```json
{"provider":"github","owner":"example","repository":"course","tag":"v1.0"}
```

```json
{"provider":"supabase","project":"example","bucket":"lessons"}
```

```json
{"provider":"s3","base":"https://storage.example.org","bucket":"lessons"}
```

```json
{"provider":"external","base":"https://media.example.org/lessons"}
```

### Moodle import evidence

On 2026-12-17 the [Moodle 4.5 check](https://github.com/Mohamed-Elsherbiny/manim-course-kit/actions/runs/50164666800) installed a disposable site with PostgreSQL, created a synthetic course and extracted the generated archive into Moodle's draft file area. It created a File resource with index.html first, confirmed the four stored files and checked the video and caption links against the original SHA256 hashes. The profile URL and byte-range tests cover the supported read adapters with test responses. Provider permissions, browser CORS and playback on your own Moodle host still require deployment testing.
