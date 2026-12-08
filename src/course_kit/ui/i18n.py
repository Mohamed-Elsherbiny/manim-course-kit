"""Learner- and teacher-facing texts of the app shell, one table per course language.

The language comes from ``"language"`` in ``content/course.json`` (default ``"en"``). Every table
has the same keys and the same ``{placeholders}``; course content (titles, questions, narration)
is written in the course language by the course itself.
"""

from __future__ import annotations

from course_kit.registry import load_course

LANGUAGES = ("en", "fr")

TEXTS: dict[str, dict[str, str]] = {
    "en": {
        "role_learner": "Learner",
        "role_teacher": "Teacher",
        "course_part": "Course part",
        "role_label": "I am using the course as",
        "page_overview": "Overview",
        "page_check": "Knowledge check",
        "page_instructor": "Instructor guide",
        "chapter_label": "Chapter",
        "progress_text": "{done}/{total} chapters marked complete",
        "completion_note": (
            "Completion is self-reported and kept only in this browser session. Watch time is not tracked."
        ),
        "session": "Session",
        "reset_chapter": "Reset this chapter's activity",
        "download_progress": "Download my progress summary",
        "reset_all": "Reset all settings",
        "teacher_mode_note": (
            ":material/co_present: Teacher mode: chapter videos become silent animated slides with speaker notes, "
            "and the instructor guide and teacher exports are visible. This is a session switch, not access control."
        ),
        "media": "Media: {edition}",
        "overview_stats": (
            "{chapters} video chapters · about {minutes} min of video · {activities} interactive activities · "
            "knowledge check"
        ),
        "learn_to": "You will learn to",
        "how_works": "How each chapter works",
        "step_predict": "**Predict** — commit to an answer first",
        "step_present": "**Present** — silent animated slides that you explain yourself",
        "step_watch": "**Watch** — a short narrated video with captions and transcript",
        "step_explore": "**Explore** — run the experiment yourself",
        "step_reflect": "**Reflect** — check your understanding",
        "start_first": "Start with chapter 1",
        "go_check": "Go to the knowledge check",
        "continue_chapter": "Continue with chapter {n}",
        "chapters": "Chapters",
        "completed": "completed",
        "minutes_video": "~{minutes} min video",
        "open": "Open",
        "key_terms": "Key terms ({n})",
        "caption_track": "English",
        "silent_edition": "Silent edition: read the captions or the transcript below.",
        "narrated_synthesized": (
            "Narrated with a synthesized voice (Kokoro-82M, generated offline from the transcript)."
        ),
        "narrated_instructor": "Narrated by the instructor.",
        "video_caption": (
            "{voice} Captions can be toggled in the player (CC). Playback position is not guaranteed to survive "
            "reruns or navigation."
        ),
        "missing_video": (
            "The video for {chapter} has not been rendered yet (expected at `{path}`). Read the transcript; the "
            "interactive activity works without the video. Render it with `{command}`."
        ),
        "transcript": "Transcript",
        "slides_caption": (
            "Teacher edition: the animations play without narration or captions, one slide per narration cue, so you "
            "can explain them yourself. Speaker notes show the recorded narration as talking points and are hidden "
            "in full screen. Switch the role to Learner for the narrated video."
        ),
        "correct_prefix": "Correct. ",
        "not_quite": "Not quite. Suggested answer: “{answer}”. ",
        "chapter_caption": "{part} · Chapter {index} of {total} · {chapter}",
        "objective": "**Learning objective.** {text}",
        "step_predict_title": "1 · Predict",
        "lock_prediction": "Lock in prediction",
        "step_present_title": "2 · Present",
        "step_watch_title": "2 · Watch",
        "key_equations": "Key equations",
        "step_explore_title": "3 · Explore — {activity}: {title}",
        "try_this": "Try this",
        "teacher_note": "**Teacher note.** {text}",
        "step_reflect_title": "4 · Reflect",
        "check_answer": "Check answer",
        "finished_chapter": "I have finished this chapter (self-reported)",
        "kc_intro": (
            "{n} short questions. Answers are checked when you submit; nothing is stored beyond this session."
        ),
        "kc_submit": "Submit answers",
        "kc_correct": "Correct",
        "kc_suggested": "Suggested answer: {answer}",
        "kc_score": "Score",
        "kc_retry": "Try the questions again",
        "closing_statement": "Closing statement",
        "first_blank": "First blank",
        "second_blank": "Second blank",
        "back_overview": "Back to the overview",
        "pm_title": "{part} — progress summary",
        "pm_chapters": "Chapters marked complete (self-reported): {done} / {total}",
        "pm_complete": "complete",
        "pm_open": "open",
        "pm_prediction": "Prediction: {answer}",
        "pm_not_answered": "not answered",
        "pm_reflection_none": "Reflection: not answered",
        "pm_reflection": "Reflection: {answer} ({verdict})",
        "pm_correct": "correct",
        "pm_suggested": "suggested answer: {answer}",
        "pm_kc": "Knowledge check: {score} / {total}",
        "pm_kc_none": "Knowledge check: not submitted",
        "pm_closing": "Closing statement: {text}",
        "ig_intro": (
            "{chapters} chapters · about {minutes} min of video · {activities} activities. Suggested session: present "
            "and discuss one or two chapters, then let learners run the activity before revealing teacher views."
        ),
        "ig_presenting": (
            "**Presenting the chapters.** In teacher mode each chapter's *Present* step shows the animation as silent "
            "slides, one per narration cue: a slide plays its animation and then holds, so you set the pace and "
            "explain in your own words. Click the slide, then use → / Space / PageDown (or a presenter clicker) for "
            "the next slide, ← / PageUp to go back, K to pause, R to replay and F for full screen. The speaker notes "
            "beside the slide show the recorded narration as talking points; they are hidden in full screen. "
            "Learners keep the narrated, captioned video."
        ),
        "ig_chapters": "Chapters, activities and answer keys",
        "ig_objective": "**Objective.** {text}",
        "ig_prediction": "**Prediction prompt.** {question} — *{feedback}*",
        "ig_reflection": "**Reflection answer.** {answer} — {explanation}",
        "ig_activity": "**Activity {activity}: {title}.** {notes}",
        "ig_prompts": "Learner prompts: {prompts}",
        "ig_answer_key": "Knowledge-check answer key",
        "ig_col_question": "question",
        "ig_col_answer": "answer",
        "ig_col_why": "why",
        "ig_data_media": "Data and media",
        "ig_media": (
            "- Videos: `assets/video/{part}/`, captions `assets/captions/{part}/`, readable scripts "
            "`content/{part}/narration/*_script.md`. Media edition: {edition}.\n"
            "- Narration audio: `assets/audio/{part}/` (one WAV per caption cue). After editing a script, regenerate "
            "the changed cues with `course-kit narrate generate --part {part} --chapter ID` and re-render the chapter "
            "with `course-kit render`.\n"
            "- Completion, answers and settings live only in each learner's browser session; ask learners to "
            "download their progress summary if you want to collect it."
        ),
        "sp_aria_stage": "Animated slides; use the arrow keys to navigate",
        "sp_start": "Click or press → to start",
        "sp_first": "First slide (Home)",
        "sp_prev": "Previous slide (← or PageUp)",
        "sp_prev_label": "◀ Prev",
        "sp_pause": "Pause / resume the animation (K)",
        "sp_replay": "Replay this slide (R)",
        "sp_replay_label": "↻ Replay",
        "sp_next": "Next slide (→, Space or PageDown)",
        "sp_next_label": "Next ▶",
        "sp_notes_toggle": "Show or hide speaker notes (N)",
        "sp_notes_label": "Notes",
        "sp_full": "Full screen (F)",
        "sp_full_label": "⛶ Full screen",
        "sp_hint": (
            "Silent slides: each one plays its animation, then holds. Click the slide, then use <kbd>→</kbd>/"
            "<kbd>Space</kbd> next, <kbd>←</kbd> previous, <kbd>K</kbd> pause, <kbd>R</kbd> replay, <kbd>F</kbd> full "
            "screen. Presenter clickers (PageUp/PageDown) work too."
        ),
        "sp_speaker_notes": "Speaker notes",
        "sp_unavailable": "The slide deck for {chapter} is not available. Render and package the chapter video first.",
        "sp_cover_sub": "{n} animated slides · no narration",
        "sp_before_first": "Before slide 1",
        "sp_intro_note": "Introduce the chapter, then press → to play the first slide.",
        "sp_next_note": "Next: {title}",
        "sp_last_note": "Last slide of this chapter.",
        # pedagogical strategies (content_schema.STRATEGY_SPECS)
        "strategy_pwer": "Predict → Watch → Explore → Reflect",
        "strategy_poe": "Predict → Observe → Explain",
        "strategy_inquiry": "Inquiry-based learning",
        "strategy_worked_examples": "Worked examples, then independent practice",
        "strategy_problem_based": "Problem-based learning",
        "strategy_project_based": "Project-based learning",
        "strategy_mastery": "Mastery learning",
        "strategy_caption": "Learning approach: {name}",
        "step_title": "{n} · {name}",
        "step_activity": " — {activity}: {title}",
        "step_name_predict": "Predict",
        "step_name_watch": "Watch",
        "step_name_present": "Present",
        "step_name_explore": "Explore",
        "step_name_reflect": "Reflect",
        "step_name_observe": "Observe",
        "step_name_test": "Test it yourself",
        "step_name_explain": "Explain",
        "step_name_ask": "Ask",
        "step_name_investigate": "Investigate",
        "step_name_compare": "Compare with the explanation",
        "step_name_conclude": "Conclude",
        "step_name_study": "Study the worked example",
        "step_name_practice": "Practice",
        "step_name_apply": "Apply",
        "step_name_problem": "Problem",
        "step_name_learn": "Learn",
        "step_name_solve": "Solve",
        "step_name_milestone": "Project milestone",
        "step_name_master": "Mastery check",
        "how_observe": "**Observe** — watch what really happens",
        "how_test": "**Test it** — run the experiment and compare with your prediction",
        "how_explain": "**Explain** — write why your prediction held or not, then compare with a model explanation",
        "how_ask": "**Ask** — start from a question and commit to a hypothesis",
        "how_investigate": "**Investigate** — collect evidence with the experiment",
        "how_compare": "**Compare** — watch the explanation and compare it with your evidence",
        "how_conclude": "**Conclude** — write your conclusion, then compare with a model answer",
        "how_study": "**Study** — follow a worked example one step at a time",
        "how_practice": "**Practice** — solve similar questions on your own, with hints",
        "how_apply": "**Apply** — use the method in the experiment",
        "how_problem": "**Problem** — meet the problem before the theory",
        "how_learn": "**Learn** — a short video with what you need to solve it",
        "how_solve": "**Solve** — write your solution, then compare with a model solution",
        "how_milestone": "**Milestone** — complete this chapter's step of the project",
        "how_master": "**Master** — pass the mastery check to unlock the next chapter",
        "lock_hypothesis": "Lock in hypothesis",
        "inquiry_question": "**Question.** {text}",
        "your_answer": "Your answer (kept only in this session)",
        "reveal_model": "Show the model answer",
        "model_answer": "**Model answer.** {text}",
        "self_check": "Check your answer against these points:",
        "self_rating": "How close was your answer?",
        "rating_yes": "Close",
        "rating_partly": "Partly",
        "rating_no": "Not yet",
        "your_prediction": "Your prediction was: {answer}",
        "next_step": "Show the next step",
        "show_answer": "Show the answer",
        "answer_label": "**Answer.** {text}",
        "why": "Why: {text}",
        "practice_intro": "Try each question on your own first; open the hint only if you are stuck.",
        "hint": "Hint",
        "problem_notes": "My notes: what do we know, and what do we need to find out?",
        "milestone_task": "**Task.** {text}",
        "deliverable": "Deliverable: {text}",
        "milestone_notes": "Notes for this milestone",
        "mastery_intro": "Answer at least {percent} correctly to master this chapter and unlock the next one.",
        "mastery_submit": "Submit",
        "mastery_passed": "Mastered ({score}). The next chapter is unlocked.",
        "mastery_failed": "Not yet mastered ({score}; {percent} needed).",
        "mastery_remediation": "**Before you try again.** {text}",
        "mastery_retry": "Try again",
        "mastery_teacher_note": "Teacher mode: mastery locks are open.",
        "locked": "This chapter is locked: master chapter {n} ({title}) first.",
        "locked_check": "This page unlocks when every chapter is mastered.",
        "locked_complete": "Pass the mastery check to mark this chapter complete.",
        "go_to_chapter": "Go to chapter {n}",
        "driving_problem": "Driving problem",
        "driving_question": "**Driving question.** {text}",
        "driving_banner": "Driving question: {text}",
        "driving_answer_title": "Your answer to the driving question",
        "page_project": "Project",
        "go_project": "Go to the project",
        "project_deliverable": "**Deliverable.** {text}",
        "project_milestones": "Milestones",
        "project_col_chapter": "chapter",
        "project_col_task": "task",
        "project_col_done": "checklist",
        "project_rubric": "Self-assessment",
        "rubric_not_yet": "Not yet",
        "rubric_partly": "Partly",
        "rubric_fully": "Fully",
        "project_notes": "Project notes",
        "project_download": "Download my project summary",
        "pm_hypothesis": "Hypothesis: {answer}",
        "pm_response": "{name}: {answer}",
        "pm_rating": " (self-rating: {rating})",
        "pm_practice": "Practice: {score} / {total} correct",
        "pm_notes": "{name} notes: {text}",
        "pm_milestone": "Milestone checklist: {done} / {total}",
        "pm_mastery": "Mastery check: {score} ({status})",
        "pm_mastered": "mastered",
        "pm_not_mastered": "not yet mastered",
        "pm_mastery_none": "Mastery check: not attempted",
        "pm_driving": "Answer to the driving question: {text}",
        "pm_project": "Project: {title}",
        "pm_rubric": "{criterion}: {level}",
        "ig_inquiry": "**Inquiry question.** {question}",
        "ig_model": "**{name}.** {prompt} — model answer: {answer}",
        "ig_worked": "**Worked example ({steps} steps).** {problem} — answer: {answer}",
        "ig_practice": "**Practice answers.** {answers}",
        "ig_problem": "**Problem.** {text}",
        "ig_milestone": "**Milestone.** {task} — checklist: {items}",
        "ig_mastery": "**Mastery check** (pass mark {percent}). Answers: {answers}. Remediation: {remediation}",
        "ig_driving": "**Driving problem.** {scenario} {question} — model answer: {answer}",
        "ig_project": "**Project: {title}.** {brief} Deliverable: {deliverable}",
        "ig_rubric": "Rubric: {items}",
        "step_name_code": "Code it",
        "how_code": "**Code it** — implement the method in Python and check it, right in your browser",
        "code_intro": (
            "Write Python in the editor. It runs in your browser (the first run loads Python, which can take a "
            "minute); your code is kept only in this session. Run tries your code, Check runs the tests."
        ),
        "code_run": "Run",
        "code_check": "Check",
        "code_stop": "Stop",
        "code_reset": "Reset to the starter code",
        "code_loading": "Loading Python in your browser…",
        "code_packages": "Loading packages…",
        "code_running": "Running…",
        "code_output": "Output",
        "code_error": "Your code stopped with an error:",
        "code_passed": "All {total} checks passed.",
        "code_failed": "{score} of {total} checks passed. Read the messages, change your code and check again.",
        "code_stopped": "Stopped.",
        "code_load_failed": "Python could not be loaded from {url}. Check the network connection or ask your teacher.",
        "code_figure": "Figure produced by your code",
        "code_status_passed": "Exercise solved: every check passed.",
        "code_status_progress": "Last check: {score} of {total} passed.",
        "code_hints": "Hints ({n})",
        "code_hint": "Hint",
        "code_solution": "Show the solution",
        "code_solution_locked": "The solution becomes available after your first check.",
        "code_download": "Download the exercises as a Jupyter notebook",
        "code_download_solutions": "Download the notebook with solutions",
        "pm_code": "Coding exercises: {done} / {total} solved",
        "ig_code": "**Coding exercises.** {items} — solutions are on the chapter page in teacher mode",
        "nb_intro": (
            "Write your code in the cell under each exercise and run it, then run the check cell below it. "
            "Run the cells in order."
        ),
        "nb_summary": "{score} / {total} checks passed",
        "nb_packages": "Packages needed: {packages} (install them with pip if they are missing).",
    },
    "fr": {
        "role_learner": "Apprenant",
        "role_teacher": "Enseignant",
        "course_part": "Partie du cours",
        "role_label": "J'utilise le cours en tant que",
        "page_overview": "Vue d'ensemble",
        "page_check": "Test de connaissances",
        "page_instructor": "Guide de l'enseignant",
        "chapter_label": "Chapitre",
        "progress_text": "{done}/{total} chapitres marqués comme terminés",
        "completion_note": (
            "L'avancement est déclaré par l'apprenant et conservé uniquement dans cette session du navigateur. "
            "Le temps de visionnage n'est pas suivi."
        ),
        "session": "Session",
        "reset_chapter": "Réinitialiser l'activité de ce chapitre",
        "download_progress": "Télécharger mon bilan de progression",
        "reset_all": "Réinitialiser tous les réglages",
        "teacher_mode_note": (
            ":material/co_present: Mode enseignant : les vidéos deviennent des diapositives animées muettes avec "
            "notes de présentation, et le guide de l'enseignant ainsi que les exports enseignant sont visibles. "
            "C'est un réglage de session, pas un contrôle d'accès."
        ),
        "media": "Médias : {edition}",
        "overview_stats": (
            "{chapters} chapitres vidéo · environ {minutes} min de vidéo · {activities} activités interactives · "
            "test de connaissances"
        ),
        "learn_to": "Vous apprendrez à",
        "how_works": "Déroulement de chaque chapitre",
        "step_predict": "**Prédire** — engagez-vous d'abord sur une réponse",
        "step_present": "**Présenter** — des diapositives animées muettes que vous commentez vous-même",
        "step_watch": "**Regarder** — une courte vidéo commentée, avec sous-titres et transcription",
        "step_explore": "**Explorer** — menez l'expérience vous-même",
        "step_reflect": "**Réfléchir** — vérifiez votre compréhension",
        "start_first": "Commencer par le chapitre 1",
        "go_check": "Aller au test de connaissances",
        "continue_chapter": "Continuer avec le chapitre {n}",
        "chapters": "Chapitres",
        "completed": "terminé",
        "minutes_video": "~{minutes} min de vidéo",
        "open": "Ouvrir",
        "key_terms": "Termes clés ({n})",
        "caption_track": "Français",
        "silent_edition": "Édition muette : lisez les sous-titres ou la transcription ci-dessous.",
        "narrated_synthesized": (
            "Commentée par une voix de synthèse (Kokoro-82M, générée hors ligne à partir de la transcription)."
        ),
        "narrated_instructor": "Commentée par l'enseignant.",
        "video_caption": (
            "{voice} Les sous-titres s'activent dans le lecteur (CC). La position de lecture peut être perdue lors "
            "d'une navigation ou d'un rechargement."
        ),
        "missing_video": (
            "La vidéo de {chapter} n'a pas encore été générée (emplacement attendu : `{path}`). Lisez la "
            "transcription ; l'activité interactive fonctionne sans la vidéo. Générez-la avec `{command}`."
        ),
        "transcript": "Transcription",
        "slides_caption": (
            "Édition enseignant : les animations sont lues sans commentaire ni sous-titres, une diapositive par "
            "réplique, pour que vous les expliquiez vous-même. Les notes de présentation reprennent le commentaire "
            "enregistré et sont masquées en plein écran. Choisissez le rôle Apprenant pour la vidéo commentée."
        ),
        "correct_prefix": "Correct. ",
        "not_quite": "Pas tout à fait. Réponse suggérée : « {answer} ». ",
        "chapter_caption": "{part} · Chapitre {index} sur {total} · {chapter}",
        "objective": "**Objectif d'apprentissage.** {text}",
        "step_predict_title": "1 · Prédire",
        "lock_prediction": "Valider ma prédiction",
        "step_present_title": "2 · Présenter",
        "step_watch_title": "2 · Regarder",
        "key_equations": "Équations clés",
        "step_explore_title": "3 · Explorer — {activity} : {title}",
        "try_this": "À essayer",
        "teacher_note": "**Note pour l'enseignant.** {text}",
        "step_reflect_title": "4 · Réfléchir",
        "check_answer": "Vérifier la réponse",
        "finished_chapter": "J'ai terminé ce chapitre (déclaratif)",
        "kc_intro": (
            "{n} questions courtes. Les réponses sont corrigées à la validation ; rien n'est conservé au-delà de "
            "cette session."
        ),
        "kc_submit": "Valider les réponses",
        "kc_correct": "Correct",
        "kc_suggested": "Réponse suggérée : {answer}",
        "kc_score": "Score",
        "kc_retry": "Refaire les questions",
        "closing_statement": "Phrase de conclusion",
        "first_blank": "Premier blanc",
        "second_blank": "Second blanc",
        "back_overview": "Retour à la vue d'ensemble",
        "pm_title": "{part} — bilan de progression",
        "pm_chapters": "Chapitres marqués comme terminés (déclaratif) : {done} / {total}",
        "pm_complete": "terminé",
        "pm_open": "en cours",
        "pm_prediction": "Prédiction : {answer}",
        "pm_not_answered": "sans réponse",
        "pm_reflection_none": "Réflexion : sans réponse",
        "pm_reflection": "Réflexion : {answer} ({verdict})",
        "pm_correct": "correct",
        "pm_suggested": "réponse suggérée : {answer}",
        "pm_kc": "Test de connaissances : {score} / {total}",
        "pm_kc_none": "Test de connaissances : non soumis",
        "pm_closing": "Phrase de conclusion : {text}",
        "ig_intro": (
            "{chapters} chapitres · environ {minutes} min de vidéo · {activities} activités. Séance suggérée : "
            "présenter et discuter un ou deux chapitres, puis laisser les apprenants mener l'activité avant de "
            "dévoiler les vues enseignant."
        ),
        "ig_presenting": (
            "**Présenter les chapitres.** En mode enseignant, l'étape *Présenter* de chaque chapitre affiche "
            "l'animation sous forme de diapositives muettes, une par réplique : chaque diapositive joue son "
            "animation puis s'arrête, vous fixez donc le rythme et expliquez avec vos propres mots. Cliquez sur la "
            "diapositive, puis utilisez → / Espace / PageDown (ou une télécommande) pour avancer, ← / PageUp pour "
            "revenir, K pour mettre en pause, R pour rejouer et F pour le plein écran. Les notes de présentation "
            "reprennent le commentaire enregistré ; elles sont masquées en plein écran. Les apprenants gardent la "
            "vidéo commentée et sous-titrée."
        ),
        "ig_chapters": "Chapitres, activités et corrigés",
        "ig_objective": "**Objectif.** {text}",
        "ig_prediction": "**Question de prédiction.** {question} — *{feedback}*",
        "ig_reflection": "**Réponse de la réflexion.** {answer} — {explanation}",
        "ig_activity": "**Activité {activity} : {title}.** {notes}",
        "ig_prompts": "Pistes pour les apprenants : {prompts}",
        "ig_answer_key": "Corrigé du test de connaissances",
        "ig_col_question": "question",
        "ig_col_answer": "réponse",
        "ig_col_why": "pourquoi",
        "ig_data_media": "Données et médias",
        "ig_media": (
            "- Vidéos : `assets/video/{part}/`, sous-titres `assets/captions/{part}/`, scripts lisibles "
            "`content/{part}/narration/*_script.md`. Édition des médias : {edition}.\n"
            "- Audio du commentaire : `assets/audio/{part}/` (un WAV par réplique). Après modification d'un script, "
            "régénérez les répliques modifiées avec `course-kit narrate generate --part {part} --chapter ID` puis "
            "regénérez la vidéo avec `course-kit render`.\n"
            "- L'avancement, les réponses et les réglages restent dans la session du navigateur de chaque apprenant ; "
            "demandez-leur de télécharger leur bilan de progression si vous souhaitez le recueillir."
        ),
        "sp_aria_stage": "Diapositives animées ; utilisez les flèches pour naviguer",
        "sp_start": "Cliquez ou appuyez sur → pour commencer",
        "sp_first": "Première diapositive (Début)",
        "sp_prev": "Diapositive précédente (← ou PageUp)",
        "sp_prev_label": "◀ Préc.",
        "sp_pause": "Mettre en pause / reprendre l'animation (K)",
        "sp_replay": "Rejouer cette diapositive (R)",
        "sp_replay_label": "↻ Rejouer",
        "sp_next": "Diapositive suivante (→, Espace ou PageDown)",
        "sp_next_label": "Suiv. ▶",
        "sp_notes_toggle": "Afficher ou masquer les notes (N)",
        "sp_notes_label": "Notes",
        "sp_full": "Plein écran (F)",
        "sp_full_label": "⛶ Plein écran",
        "sp_hint": (
            "Diapositives muettes : chacune joue son animation, puis s'arrête. Cliquez sur la diapositive, puis "
            "<kbd>→</kbd>/<kbd>Espace</kbd> suivante, <kbd>←</kbd> précédente, <kbd>K</kbd> pause, <kbd>R</kbd> "
            "rejouer, <kbd>F</kbd> plein écran. Les télécommandes de présentation (PageUp/PageDown) fonctionnent aussi."
        ),
        "sp_speaker_notes": "Notes de présentation",
        "sp_unavailable": (
            "Les diapositives de {chapter} ne sont pas disponibles. Générez et empaquetez d'abord la vidéo du chapitre."
        ),
        "sp_cover_sub": "{n} diapositives animées · sans commentaire",
        "sp_before_first": "Avant la diapositive 1",
        "sp_intro_note": "Présentez le chapitre, puis appuyez sur → pour lancer la première diapositive.",
        "sp_next_note": "Suivante : {title}",
        "sp_last_note": "Dernière diapositive de ce chapitre.",
        # stratégies pédagogiques (content_schema.STRATEGY_SPECS)
        "strategy_pwer": "Prédire → Regarder → Explorer → Réfléchir",
        "strategy_poe": "Prédire → Observer → Expliquer",
        "strategy_inquiry": "Démarche d'investigation",
        "strategy_worked_examples": "Exemples résolus, puis pratique autonome",
        "strategy_problem_based": "Apprentissage par problèmes",
        "strategy_project_based": "Apprentissage par projet",
        "strategy_mastery": "Pédagogie de la maîtrise",
        "strategy_caption": "Démarche pédagogique : {name}",
        "step_title": "{n} · {name}",
        "step_activity": " — {activity} : {title}",
        "step_name_predict": "Prédire",
        "step_name_watch": "Regarder",
        "step_name_present": "Présenter",
        "step_name_explore": "Explorer",
        "step_name_reflect": "Réfléchir",
        "step_name_observe": "Observer",
        "step_name_test": "Testez vous-même",
        "step_name_explain": "Expliquer",
        "step_name_ask": "Questionner",
        "step_name_investigate": "Enquêter",
        "step_name_compare": "Comparer avec l'explication",
        "step_name_conclude": "Conclure",
        "step_name_study": "Étudier l'exemple résolu",
        "step_name_practice": "S'exercer",
        "step_name_apply": "Appliquer",
        "step_name_problem": "Problème",
        "step_name_learn": "Apprendre",
        "step_name_solve": "Résoudre",
        "step_name_milestone": "Jalon du projet",
        "step_name_master": "Test de maîtrise",
        "how_observe": "**Observer** — regardez ce qui se passe réellement",
        "how_test": "**Tester** — menez l'expérience et comparez avec votre prédiction",
        "how_explain": (
            "**Expliquer** — écrivez pourquoi votre prédiction tient ou non, puis comparez avec une explication modèle"
        ),
        "how_ask": "**Questionner** — partez d'une question et formulez une hypothèse",
        "how_investigate": "**Enquêter** — recueillez des indices grâce à l'expérience",
        "how_compare": "**Comparer** — regardez l'explication et comparez-la à vos observations",
        "how_conclude": "**Conclure** — rédigez votre conclusion, puis comparez avec une réponse modèle",
        "how_study": "**Étudier** — suivez un exemple résolu étape par étape",
        "how_practice": "**S'exercer** — résolvez seul des questions similaires, avec des indices",
        "how_apply": "**Appliquer** — utilisez la méthode dans l'expérience",
        "how_problem": "**Problème** — découvrez le problème avant la théorie",
        "how_learn": "**Apprendre** — une courte vidéo avec ce qu'il faut pour le résoudre",
        "how_solve": "**Résoudre** — rédigez votre solution, puis comparez avec une solution modèle",
        "how_milestone": "**Jalon** — réalisez l'étape du projet propre à ce chapitre",
        "how_master": "**Maîtriser** — réussissez le test de maîtrise pour débloquer le chapitre suivant",
        "lock_hypothesis": "Valider mon hypothèse",
        "inquiry_question": "**Question.** {text}",
        "your_answer": "Votre réponse (conservée uniquement dans cette session)",
        "reveal_model": "Afficher la réponse modèle",
        "model_answer": "**Réponse modèle.** {text}",
        "self_check": "Vérifiez votre réponse à l'aide de ces points :",
        "self_rating": "Votre réponse était-elle proche ?",
        "rating_yes": "Proche",
        "rating_partly": "En partie",
        "rating_no": "Pas encore",
        "your_prediction": "Votre prédiction était : {answer}",
        "next_step": "Afficher l'étape suivante",
        "show_answer": "Afficher la réponse",
        "answer_label": "**Réponse.** {text}",
        "why": "Pourquoi : {text}",
        "practice_intro": "Essayez d'abord chaque question seul ; n'ouvrez l'indice que si vous êtes bloqué.",
        "hint": "Indice",
        "problem_notes": "Mes notes : que savons-nous, et que devons-nous découvrir ?",
        "milestone_task": "**Tâche.** {text}",
        "deliverable": "Livrable : {text}",
        "milestone_notes": "Notes pour ce jalon",
        "mastery_intro": (
            "Répondez correctement à au moins {percent} des questions pour maîtriser ce chapitre et "
            "débloquer le suivant."
        ),
        "mastery_submit": "Valider",
        "mastery_passed": "Maîtrisé ({score}). Le chapitre suivant est débloqué.",
        "mastery_failed": "Pas encore maîtrisé ({score} ; {percent} requis).",
        "mastery_remediation": "**Avant de réessayer.** {text}",
        "mastery_retry": "Réessayer",
        "mastery_teacher_note": "Mode enseignant : les verrous de maîtrise sont ouverts.",
        "locked": "Ce chapitre est verrouillé : maîtrisez d'abord le chapitre {n} ({title}).",
        "locked_check": "Cette page se débloque quand tous les chapitres sont maîtrisés.",
        "locked_complete": "Réussissez le test de maîtrise pour marquer ce chapitre comme terminé.",
        "go_to_chapter": "Aller au chapitre {n}",
        "driving_problem": "Problème central",
        "driving_question": "**Question centrale.** {text}",
        "driving_banner": "Question centrale : {text}",
        "driving_answer_title": "Votre réponse à la question centrale",
        "page_project": "Projet",
        "go_project": "Aller au projet",
        "project_deliverable": "**Livrable.** {text}",
        "project_milestones": "Jalons",
        "project_col_chapter": "chapitre",
        "project_col_task": "tâche",
        "project_col_done": "liste de contrôle",
        "project_rubric": "Auto-évaluation",
        "rubric_not_yet": "Pas encore",
        "rubric_partly": "En partie",
        "rubric_fully": "Entièrement",
        "project_notes": "Notes du projet",
        "project_download": "Télécharger le bilan de mon projet",
        "pm_hypothesis": "Hypothèse : {answer}",
        "pm_response": "{name} : {answer}",
        "pm_rating": " (auto-évaluation : {rating})",
        "pm_practice": "Exercices : {score} / {total} corrects",
        "pm_notes": "Notes ({name}) : {text}",
        "pm_milestone": "Liste de contrôle du jalon : {done} / {total}",
        "pm_mastery": "Test de maîtrise : {score} ({status})",
        "pm_mastered": "maîtrisé",
        "pm_not_mastered": "pas encore maîtrisé",
        "pm_mastery_none": "Test de maîtrise : non tenté",
        "pm_driving": "Réponse à la question centrale : {text}",
        "pm_project": "Projet : {title}",
        "pm_rubric": "{criterion} : {level}",
        "ig_inquiry": "**Question d'investigation.** {question}",
        "ig_model": "**{name}.** {prompt} — réponse modèle : {answer}",
        "ig_worked": "**Exemple résolu ({steps} étapes).** {problem} — réponse : {answer}",
        "ig_practice": "**Corrigé des exercices.** {answers}",
        "ig_problem": "**Problème.** {text}",
        "ig_milestone": "**Jalon.** {task} — liste de contrôle : {items}",
        "ig_mastery": ("**Test de maîtrise** (seuil {percent}). Réponses : {answers}. Remédiation : {remediation}"),
        "ig_driving": "**Problème central.** {scenario} {question} — réponse modèle : {answer}",
        "ig_project": "**Projet : {title}.** {brief} Livrable : {deliverable}",
        "ig_rubric": "Grille d'évaluation : {items}",
        "step_name_code": "Codez",
        "how_code": "**Codez** — implémentez la méthode en Python et vérifiez-la, directement dans le navigateur",
        "code_intro": (
            "Écrivez du Python dans l'éditeur. Il s'exécute dans votre navigateur (la première exécution charge "
            "Python, ce qui peut prendre une minute) ; votre code n'est conservé que dans cette session. "
            "Exécuter essaie votre code, Vérifier lance les tests."
        ),
        "code_run": "Exécuter",
        "code_check": "Vérifier",
        "code_stop": "Arrêter",
        "code_reset": "Revenir au code de départ",
        "code_loading": "Chargement de Python dans le navigateur…",
        "code_packages": "Chargement des bibliothèques…",
        "code_running": "Exécution…",
        "code_output": "Sortie",
        "code_error": "Votre code s'est arrêté sur une erreur :",
        "code_passed": "Les {total} vérifications sont réussies.",
        "code_failed": (
            "{score} vérification(s) réussie(s) sur {total}. Lisez les messages, modifiez votre code et vérifiez "
            "à nouveau."
        ),
        "code_stopped": "Arrêté.",
        "code_load_failed": (
            "Python n'a pas pu être chargé depuis {url}. Vérifiez la connexion réseau ou demandez à l'enseignant."
        ),
        "code_figure": "Figure produite par votre code",
        "code_status_passed": "Exercice résolu : toutes les vérifications sont réussies.",
        "code_status_progress": "Dernière vérification : {score} sur {total} réussie(s).",
        "code_hints": "Indices ({n})",
        "code_hint": "Indice",
        "code_solution": "Afficher la solution",
        "code_solution_locked": "La solution sera disponible après votre première vérification.",
        "code_download": "Télécharger les exercices (notebook Jupyter)",
        "code_download_solutions": "Télécharger le notebook avec les solutions",
        "pm_code": "Exercices de code : {done} / {total} résolus",
        "ig_code": "**Exercices de code.** {items} — les solutions sont sur la page du chapitre en mode enseignant",
        "nb_intro": (
            "Écrivez votre code dans la cellule sous chaque exercice et exécutez-la, puis exécutez la cellule de "
            "vérification qui la suit. Exécutez les cellules dans l'ordre."
        ),
        "nb_summary": "{score} / {total} vérifications réussies",
        "nb_packages": "Bibliothèques nécessaires : {packages} (installez-les avec pip si elles manquent).",
    },
}


def language() -> str:
    try:
        lang = load_course().language
    except FileNotFoundError:
        return "en"
    return lang if lang in TEXTS else "en"


def table(lang: str | None = None) -> dict[str, str]:
    return TEXTS.get(lang or language(), TEXTS["en"])


def t(key: str, /, **values) -> str:
    """The text ``key`` in the course language, with ``{placeholders}`` filled from ``values``."""
    text = table()[key]
    return text.format(**values) if values else text
