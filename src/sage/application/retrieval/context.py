"""Parent context for retrieval.

Passages are small (one bullet, one table row, one forum post), and a bullet such as
"Pro: 2 business days." says nothing about what it describes. The retrieval index therefore
sees each passage together with its document title and heading path. Citations still quote
the passage text alone; only the text used for matching carries the context.
"""

from __future__ import annotations

from collections.abc import Sequence


def contextual_text(title: str, heading_path: Sequence[str], text: str) -> str:
    """``Title > Heading > Subheading. passage text``; repeated titles are collapsed."""
    parts = [title.strip(), *(h.strip() for h in heading_path)]
    trail: list[str] = []
    for part in parts:
        if part and (not trail or part.casefold() != trail[-1].casefold()):
            trail.append(part)
    body = text.strip()
    if not trail:
        return body
    return f"{' > '.join(trail)}. {body}"
