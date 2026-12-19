# Experimental Canva assets

Export a PNG from Canva. From the course directory use a stable name per layer and include the actual reuse terms.

```sh
course-kit import-canva vehicle vehicle.png --design-id DESIGN_ID --page 1 --rights "Instructor artwork for this course"
```

Inside a NarratedScene use the local file like any other Manim image.

```python
from course_kit.visuals import canva_png
from manim import FadeIn, ImageMobject

with self.cue("c01"):
    vehicle = ImageMobject(str(canva_png(self, "vehicle"))).scale_to_fit_width(3)
    self.play(FadeIn(vehicle))
```

The importer writes assets/visuals/canva/vehicle/manifest.json and a PNG named by its SHA-256 digest. The manifest contains the source filename, design ID, page, dimensions and declared rights. Commit both files when permitted. Render from the local cache without credentials. For revisions repeat the import with the same name and inspect course-kit media plan. Previous image bytes remain available for rollback. Only scenes registering this asset depend on its manifest.

Export movable layers separately. Keep measurements, coordinate transforms and equations in Manim. Canva changes reach a course on the next import.

Use [storyboards](storyboards.md) for per-cue visual directions and shared style settings.

## Optional online sync

Review a design and select a page in the Canva connector, or supply an existing design ID. For an automated export, configure a Canva integration with design metadata and content read access and provide an OAuth access token privately in the authoring environment as `CANVA_ACCESS_TOKEN`. Connector sign-in does not supply this token to your shell. Keep it out of course files, prompts, command arguments and Streamlit. The local renderer needs no token.

```sh
course-kit sync-canva opener --design-id DESIGN_ID --page 1 --rights "Instructor artwork for this course"
```

This checks design metadata and reuses a verified cached PNG for the same design, updated_at timestamp, page and rights. A new export updates the manifest only after the PNG passes verification and the design revision is checked again. Rendering and storyboard validation use only local files. The CLI polls a job at most 30 times and retries transient reads at most twice. It does not retry job creation. If a job fails, inspect Canva before starting another. Use manual import for unsupported download hosts or damaged caches.

### Create a new design from a brand template

This optional command sends text fields to Canva and creates a new design on each invocation. Confirm that your account and integration can read the template dataset and create designs. Keep the JSON file local and use only material approved for Canva. For example, a template with a text field named Topic accepts `{"Topic": "Vehicle position estimation"}`.

```sh
course-kit sync-canva opener --template TEMPLATE_ID --fields fields.json --rights "Instructor artwork for this course"
```

Record the returned design ID for subsequent exports. The CLI checks text field compatibility before requesting autofill. It does not edit the source template. See Canva's [autofill](https://www.canva.dev/docs/connect/api-reference/autofills/create-design-autofill-job/) and [export](https://www.canva.dev/docs/connect/api-reference/exports/create-design-export-job/) documentation. Online jobs have been tested with simulated responses only.


## Reuse a cached design in Studio

After import-canva or sync-canva, check that the declared rights cover the second course. Run this in the original course with the actual credit.

```sh
course-kit reuse-canva vehicle --artist "Original creator"
```

Search by creator or design ID in the Illustration library. The command checks the PNG digest and copies the original rights, page, design ID and any provider revision into the local library. Repeat after a new export to keep both versions. Existing courses keep their own copies. No live Canva access is needed for this step.
