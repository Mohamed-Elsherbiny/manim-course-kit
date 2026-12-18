# Extending a course app

Pass only the callbacks your course needs. The default entry point remains `run(render_lab)`.

```python
import streamlit as st
from course_kit.ui.app import run
from course_kit.ui.extensions import AppHooks


def reflection(part, chapter):
    st.text_area("What changed your prediction?", key=f"notes_{part.part_id}_{chapter.id}")


def account(course):
    if st.sidebar.checkbox("Show my notes"):
        st.title(f"My notes for {course.title}")
        for key in sorted(st.session_state):
            if key.startswith("notes_"):
                st.text(st.session_state[key])
        return True
    return False


run(render_lab, hooks=AppHooks(account_page=account, after_chapter=reflection))
```

This example uses transient Streamlit widget state. For durable notes, save drafts separately before leaving the chapter. Each rerun calls account_page(course) after the sidebar. Return True when your own page has taken over navigation. Course code must authorize account data access independently of the teaching mode.

For an existing submission adapter, supply editor(course, chapter, exercise, **kwargs) and forward kwargs to your component. Return its event dictionary with a unique event, action and current code. A check can also report score, total and passed. A submit action should snapshot the current editor contents, even if they changed since Check. Keep pending confirmation in per-session state, deduplicate by event and use a stable submission ID on retries.

The built-in event handler precedes after_exercise(course, chapter, exercise). Use chapter.part_id for the submission. Draw confirmation here on every rerun. Use after_chapter(part, chapter) for written reflection before the completion controls. Locked chapters skip these callbacks. The shell restores the previous callback context on exit, including exceptions and reruns.
