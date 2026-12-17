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
