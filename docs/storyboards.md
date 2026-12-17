# Direct a chapter with a storyboard

A storyboard is optional. Existing Manim chapters need no changes. To start, use a real part and chapter ID from the course.

```sh
course-kit storyboard init --part part01 --chapter S01
course-kit storyboard check --part part01 --chapter S01
course-kit validate
```

Initialization only creates missing files. It writes one shared `content/visual_style.json` and one `content/part01/storyboards/S01.json` with native cues. Check prints the live narration beside each visual mode. Keep cue IDs in narration order, exactly once. When the script gains or loses a cue, update the board explicitly. Text changes need no copying.

## Style version 1

Use a positive 16:9 canvas such as 1920 × 1080. All rectangles are integer pixels measured from the top left as [x, y, width, height]. The caption rectangle reserves space for the player. Layout slots must fit inside the canvas and clear the captions. A stage slot is required. Alternative slots may overlap each other. Palette roles include background, text and accent as six-digit hex colors. Typography specifies a family and positive title and body sizes in Manim units.

## Cue version 1

For the Kalman pilot the first cue introduces the vehicle. [Import the title PNG](canva.md) under the name opener, then replace the matching cue object in the generated board. Use the actual pixel dimensions of your export.

```json
{
  "cue": "c01",
  "mode": "hybrid",
  "data_source": null,
  "layers": [
    {
      "id": "vehicle-title",
      "provider": "canva",
      "asset": "opener",
      "size": [596, 336],
      "slot": "stage",
      "anchor": "center",
      "motion": "fade",
      "fallback": "native"
    }
  ]
}
```

Keep c02 through c04 native with empty layers for the prediction, measurement and update. Manim computes the curves and labels from the course's numerical core. Set data_source to a declared chapter experiment ID when applicable. It identifies the source without executing expressions from JSON.

Layer IDs are unique within each cue. Use lowercase letters, digits, hyphens and underscores for asset and layer names. Providers are canva, local or generated. Align inside a named slot with center, left, right, top or bottom. Motion is still or fade. Fallback is native for optional art and error for required art. Native cues must have no layers. Hybrid cues need at least one.

For local or generated artwork, place a PNG under `assets/visuals/local/NAME.png` or `assets/visuals/generated/NAME.png` and use NAME as the asset. Generated means a previously prepared file. No image generation or external request occurs during a render. For Canva use a cached import. Image size must match the PNG exactly. Missing optional artwork allows native rendering. A corrupt file, broken manifest or inconsistent dimensions stops validation even for an optional layer.

## Render and review

`NarratedScene` loads a chapter's board at setup and uses the style background. Existing Python controls equations, labels and graphs. Use `self.storyboard.style["palette"]` and `self.storyboard.style["typography"]` for custom labels in a storyboard-enabled chapter. A scene can still override its background.

At cue entry Manim fits each image inside its slot without stretching. The fade takes 0.4 seconds inside the cue clock. Art stays until the cue ends, including the narration wait. The cue body can animate each object independently by ID. Do not draw the same imported image again in the scene. The native fallback is the scene code you provide. For example, in a cue with only the vehicle-title layer, use

```python
with self.cue("c01"):
    if "vehicle-title" not in self.story_art:
        self.add(Text("A Kalman filter in one update"))
```

Remove any native objects yourself when transitioning to the next cue. A required layer fails early when missing. In Course Studio open **Video → Storyboard review** to inspect the script and source art. Enable editing to approve the displayed inputs. Approval saves a local digest under storyboards/approvals. Changing the board, script, style or artwork invalidates that approval. Approval is a review record and does not block draft rendering.

```sh
course-kit render --part part01 --chapter S01 --quality draft
course-kit media plan --quality final
course-kit render --part part01 --chapter S01 --quality final
```

Rendering measures cue timing again. Packaging builds WebVTT and the teacher player reads the same cue intervals. The media planner detects a new storyboard, modified dependencies and newly available optional artwork. Check the rendered result for overlaps with native objects, since the layout checker only knows about declared slots.
