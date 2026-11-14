"""Document dates, found from structural cues only. A date is never invented."""

from __future__ import annotations

import re
from datetime import date

from sage.domain.dates import ISO_DATE, TEXT_DATE, parse_iso_date, parse_text_date
from sage.domain.documents import DateInfo, DateSource, ParsedDocument, PassageKind

# A date mentioned in prose only counts as an effective date after one of these cue words.
_CUE_BEFORE = re.compile(
    r"(?:from|since|effective|starting|starts|as of|until|before|after|on)\s*$", re.IGNORECASE
)
_CUE_WINDOW = 14


def extract_date_info(document: ParsedDocument) -> DateInfo:
    """Pick the best structural date and collect effective dates mentioned in the text.

    Priority: a labelled "last updated" line, then an HTML last-modified meta tag, then an
    "(updated ...)" title suffix, then the newest dated entry or forum post. A document with
    none of these is undated (`stated_date` is None).
    """
    effective = _effective_dates(document)
    metadata = document.metadata

    labelled = parse_iso_date(metadata.get("last_updated", ""))
    if labelled:
        return DateInfo(labelled, DateSource.LABELLED_LAST_UPDATED, 1.0, effective)
    meta = parse_iso_date(metadata.get("meta.last-modified", ""))
    if meta:
        return DateInfo(meta, DateSource.HTML_META, 1.0, effective)
    suffix = parse_iso_date(metadata.get("title_updated", ""))
    if suffix:
        return DateInfo(suffix, DateSource.TITLE_SUFFIX, 1.0, effective)

    entry_dates = [p.entry_date for p in document.passages if p.entry_date]
    if entry_dates:
        return DateInfo(max(entry_dates), DateSource.ENTRY_DATES, 0.8, effective)
    post_dates = [p.posted_at for p in document.passages if p.posted_at]
    if post_dates:
        return DateInfo(max(post_dates), DateSource.POST_DATES, 0.8, effective)
    return DateInfo(effective_dates=effective)


def _effective_dates(document: ParsedDocument) -> tuple[date, ...]:
    found: set[date] = set()
    for passage in document.passages:
        if passage.kind in {PassageKind.TITLE, PassageKind.CHANGELOG_ENTRY}:
            continue
        text = passage.text
        for match in ISO_DATE.finditer(text):
            if _CUE_BEFORE.search(text[max(0, match.start() - _CUE_WINDOW) : match.start()]):
                parsed = parse_iso_date(match.group(0))
                if parsed:
                    found.add(parsed)
        for match in TEXT_DATE.finditer(text):
            if _CUE_BEFORE.search(text[max(0, match.start() - _CUE_WINDOW) : match.start()]):
                parsed = parse_text_date(match.group(1), match.group(2), match.group(3))
                if parsed:
                    found.add(parsed)
    return tuple(sorted(found))
