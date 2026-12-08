### Pedagogical strategy of this part: `project_based` (project-based learning)

Set `"strategy": "project_based"` at the top level of `content/<part>/lesson.json`. The learner
builds one artifact across the part; every chapter contributes a milestone:

- Part field `project` (required): `title`, `brief` (the context and goal), `deliverable` (what is
  handed in) and a `rubric` of criteria with descriptions (the learner self-assesses each one on a
  Project page shown after the last chapter).
- Each chapter: **Watch**, **Explore**, then a **Project milestone** (`milestone.task`, a
  `checklist` of concrete actions and an optional `deliverable` for this milestone), optional
  **Reflect**. Milestones build on each other in chapter order.

```json
"project": {"title": "A level controller for the tank",
            "brief": "You will model the tank, identify its parameters and design a controller ...",
            "deliverable": "A short report with the model, the fitted parameters and step responses.",
            "rubric": [{"criterion": "Model", "description": "The model fits the recorded data."},
                       {"criterion": "Controller", "description": "The closed loop meets the spec."}]},
...
"milestone": {"task": "Fit the tank model to the recorded data.",
              "checklist": ["Load the record", "Fit the gain and time constant", "Plot the residuals"],
              "deliverable": "A plot of the fit"}
```

Every chapter needs `milestone`; the part needs `project`.
