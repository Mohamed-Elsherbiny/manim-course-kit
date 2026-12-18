"""Review cue artwork without importing Manim or contacting design providers."""

import hashlib
import json
from pathlib import Path

import streamlit as st

from course_kit._atomic import write_text_atomic
from course_kit.storyboard import load_storyboard
from course_kit.studio import data


def preview(root: Path, lesson, editing: bool):
    folder = root / "content" / lesson.part_id / "storyboards"
    if not (folder / f"{lesson.chapter_id}.json").exists():
        return
    try:
        chapter = data.chapter_spec(str(root), lesson.part_id, lesson.chapter_id)
        files = []
        board = load_storyboard(root, chapter, files.append)
        if board is None:
            return
        files.append(root / "content" / lesson.part_id / "narration" / f"{chapter.id}.json")
        hashes = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
        digest = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
        receipt = folder / "approvals" / f"{chapter.id}.json"
        if not receipt.resolve().is_relative_to(root.resolve()):
            raise ValueError("Approval path outside the course.")
        with st.expander("Storyboard review"):
            for segment in chapter.narration:
                cue = board.cues[segment.cue]
                st.text(f"{segment.cue} · {cue['mode']} · {segment.text}")
                for layer in cue["layers"]:
                    asset = board.assets[segment.cue, layer["id"]]
                    if asset:
                        if asset.suffix == ".mp4":
                            st.video(str(asset), muted=True)
                            continue
                        st.image(str(asset), caption=f"{layer['asset']} · {layer['slot']} · {layer['motion']}")
                    else:
                        st.warning(f"{layer['asset']} missing. Native fallback selected.")
            previous = json.loads(receipt.read_text(encoding="utf-8")) if receipt.exists() else {}
            if isinstance(previous, dict) and previous.get("digest") == digest:
                st.success("Storyboard approved for these inputs.")
            elif editing:
                if st.button(f"Approve storyboard · {digest[:12]}", key=f"approve_story_{digest}"):
                    write_text_atomic(receipt, json.dumps({"digest": digest}, indent=2) + "\n")
                    st.rerun()
            else:
                st.caption("Storyboard awaiting approval.")
    except (ValueError, OSError, KeyError) as error:
        st.error(f"Cannot preview storyboard. {error}")
