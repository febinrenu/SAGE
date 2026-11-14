"""Public passages for the retrieval index, each carrying its document and heading context."""

from __future__ import annotations

from collections.abc import Iterable

from sage.application.ports import PublicPassage
from sage.application.retrieval.context import contextual_text
from sage.infrastructure.persistence.models import Passage


class DjangoContextualPassageSource:
    """Same guarantee as the plain source (public, non-empty, quarantine already removed),
    with the document title and heading path prefixed for matching."""

    def iter_public_passages(self) -> Iterable[PublicPassage]:
        rows = (
            Passage.objects.filter(document__audience="public")
            .exclude(indexable_text="")
            .select_related("document")
            .order_by("passage_id")
        )
        for row in rows:
            yield PublicPassage(
                passage_id=row.passage_id,
                doc_id=row.document_id,
                indexable_text=contextual_text(
                    row.document.title, list(row.heading_path or []), row.indexable_text
                ),
            )
