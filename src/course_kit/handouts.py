"""Generate one audience's materials in a new directory."""

import io
import textwrap
from pathlib import Path

from course_kit.exercises import notebook_text
from course_kit.registry import load_course, load_part, project_root


def pages(ch, figure):
    for cue in ch.narration:
        lines = textwrap.wrap(cue.text, 76)
        for start in range(0, len(lines), 9):
            yield cue.beat.replace("_", " ").capitalize(), "\n".join(lines[start : start + 9]), None
    for eq in ch.equations:
        yield ch.title, f"${eq}$", None
    if figure:
        yield ch.title, "", figure


def slides(ch, out, figure):
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.figure import Figure
    from matplotlib.image import imread
    from pptx import Presentation
    from pptx.util import Inches

    deck = Presentation()
    deck.slide_width = Inches(12)
    deck.slide_height = Inches(6.75)
    with PdfPages(out / "notes.pdf") as pdf:
        for index, (title, body, image) in enumerate(pages(ch, figure), 1):
            fig = Figure(figsize=(12, 6.75), facecolor="#fbfaf6")

            def fit(text, y, size, color, math=False, fig=fig):
                artist = fig.text(
                    0.065, y, text, fontsize=size, color=color, va="top", linespacing=1.35, parse_math=math
                )
                from matplotlib.backends.backend_agg import FigureCanvasAgg

                renderer = FigureCanvasAgg(fig).get_renderer()
                try:
                    box = artist.get_window_extent(renderer)
                except ValueError:
                    artist.set_parse_math(False)
                    box = artist.get_window_extent(renderer)
                artist.set_fontsize(
                    size
                    * min(1, fig.bbox.width * 0.87 / max(1, box.width), fig.bbox.height * 0.62 / max(1, box.height))
                )

            fit(title, 0.87, 26, "#105d62")
            fit(body, 0.72, 20, "#102d44", body.startswith("$") and body.endswith("$"))
            fit(f"{ch.part_id}   /   {ch.id}       •       {index}", 0.09, 12, "#105d62")
            if image:
                ax = fig.add_axes((0.06, 0.14, 0.88, 0.59))
                ax.imshow(imread(image))
                ax.axis("off")
            pdf.savefig(fig)
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=140)
            slide = deck.slides.add_slide(deck.slide_layouts[6])
            slide.shapes.add_picture(buf, 0, 0, width=deck.slide_width)
            slide.notes_slide.notes_text_frame.text = f"{title}\n{body}"
    deck.save(out / "slides.pptx")


def export(root, ch, out, keys=False, figure=None):
    from course_kit.ui.i18n import table

    if keys and (out.resolve() == root.resolve() or out.resolve().is_relative_to(root.resolve())):
        raise ValueError("Keep instructor files outside the course")
    out.mkdir(parents=True, exist_ok=False)
    texts = table(load_course(root).language)
    name = "solutions" if keys else "exercises"
    (out / f"{name}.ipynb").write_text(notebook_text(root, ch, texts, solutions=keys), encoding="utf-8")
    sheet = [f"# {ch.title}"]
    for q in (ch.prediction, ch.reflection):
        if q.get("question"):
            sheet.extend([q["question"], *["- " + s for s in q.get("options", [])]])
            if keys:
                if isinstance(q.get("correct"), int):
                    sheet.append(q["options"][q["correct"]])
                sheet.append(q.get("explanation", ""))
    for ex in ch.exercises:
        sheet.extend([ex["prompt"], "```python\n" + ex["solution" if keys else "starter"] + "\n```"])
    (out / f"{name}.md").write_text("\n\n".join(sheet), encoding="utf-8")
    if not keys:
        revision = [f"# {ch.title}", ch.objective, *ch.labels, *[f"${eq}$" for eq in ch.equations]]
        (out / "revision.md").write_text("\n\n".join(revision), encoding="utf-8")
        slides(ch, out, figure)


def command(args):
    root = project_root()
    ch = next((c for c in load_part(args.part, root).chapters if c.id == args.chapter), None)
    if not ch:
        raise ValueError("Unknown chapter")
    export(root, ch, args.out, args.keys, args.figure)
    return 0


def add_parsers(sub):
    p = sub.add_parser("handouts", help="Export a chapter to a new directory")
    for arg in ("part", "chapter", "out"):
        p.add_argument("--" + arg, required=True, type=Path if arg == "out" else str)
    p.add_argument("--figure", type=Path)
    p.add_argument("--keys", action="store_true", help="Only instructor keys, outside course")
    p.set_defaults(func=command)
