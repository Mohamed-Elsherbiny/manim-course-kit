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
