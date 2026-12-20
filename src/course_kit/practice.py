"""Optional local practice guidance. Ratings are self-reports, never grades."""

from collections import Counter

RATINGS = ("retry", "explain", "ready")


def guidance(card, rating=None):
    if rating is None:
        return "Try the activity before deciding what to review.", card["using"]
    if rating == "retry":
        return "Revisit the example, change one input and try again.", card.get("practice") or card["using"]
    if rating == "explain":
        return "Explain why the result changed.", card["explaining"]
    if rating == "ready":
        return "Try a new example without hints.", card.get("transfer") or "What assumption could change the result?"
    raise ValueError("Choose retry, explain or ready, or leave the self-check blank.")


def discussion(card, ratings):
    """Summarise one isolated group from one course and activity. Suppress sparse categories."""
    counts = Counter(ratings)
    if set(counts) - {None, *RATINGS}:
        raise ValueError("Unexpected self-check.")
    answered = sum(counts[key] for key in RATINGS)
    result = {"total": answered + counts[None], "answered": answered, "missing": counts[None]}
    if answered < 5:
        return dict(result, prompt="Too few responses for a group suggestion.")
    if counts["retry"] >= 3:
        prompt = card.get("practice") or card["using"]
    elif counts["explain"] >= 3:
        prompt = card["explaining"]
    else:
        prompt = "Ask for two different explanations before choosing the next activity."
    return dict(result, prompt=prompt)
