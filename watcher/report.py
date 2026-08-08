"""Turn confirmed availability changes into one summary message per run."""

from dataclasses import dataclass

from .providers import CATEGORIES, CATEGORY_LABELS

# TMDB's terms require the watch-provider data to be attributed to JustWatch
# wherever it is shown. This string must survive into every rendered message.
ATTRIBUTION = "Powered by JustWatch"


@dataclass
class Report:
    subject: str
    body: str


def build_report(changes, region, warnings=None):
    """Build the run's message, or None when there is nothing worth sending.

    `changes` is a list of {title, link, alerts} where alerts is
    {category: set(provider)}. Warnings alone still justify a message — a
    silently failing watcher is worse than a noisy one.
    """
    warnings = list(warnings or [])
    if not changes and not warnings:
        return None

    lines = []
    if changes:
        lines.append(f"New ways to watch ({region}):")
        lines.append("")
        for change in changes:
            lines.append(change["title"])
            for category in CATEGORIES:
                providers = change["alerts"].get(category)
                if providers:
                    label = CATEGORY_LABELS[category]
                    lines.append(f"  {label}: {', '.join(sorted(providers))}")
            if change.get("link"):
                lines.append(f"  {change['link']}")
            lines.append("")

    if warnings:
        lines.append("Warnings:")
        lines.extend(f"  {warning}" for warning in warnings)
        lines.append("")

    lines.append("--")
    lines.append(ATTRIBUTION)

    return Report(subject=_subject(changes, warnings), body="\n".join(lines))


def _subject(changes, warnings):
    if not changes:
        return f"Movie watcher: {len(warnings)} warning(s)"
    if len(changes) == 1:
        return f"Now available: {changes[0]['title']}"
    return f"Now available: {len(changes)} movies"
