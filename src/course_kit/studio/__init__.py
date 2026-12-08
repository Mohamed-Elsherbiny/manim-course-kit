"""Course Studio: the local authoring app on top of the authoring services and the orchestration layer.

``course-kit studio`` starts it as its own Streamlit process (:mod:`course_kit.studio.launch`, standard
library only). The app (:mod:`course_kit.studio.views`) reads courses through
:mod:`course_kit.authoring` with explicit roots, never imports course code, writes nothing when it
opens a course, and runs anything expensive (renders, synthesis, agents, the course's own app) only
after an explicit, approved action, in separate processes (ADR 0008).
"""
