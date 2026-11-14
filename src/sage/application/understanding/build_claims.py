"""BuildClaims: documents to a verified, comparable claim store (Checkpoint 1, part 2).

Changelog documents become change events; every other public document becomes claims. Renames
create aliases that are applied before any comparison, and claims and events are then given
canonical keys so that statements about the same property can be compared across documents.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace

from sage.application.ports import ClaimLayerRepository, Embedder, StructuredGenerator
from sage.application.understanding.canonicalize import Canonicalizer, PairProfile, canonical_key
from sage.application.understanding.changelog import interpret_changelog
from sage.application.understanding.claims import (
    ExtractionOutcome,
    Rejection,
    extract_claims,
    rejection_summary,
)
from sage.application.understanding.entities import AliasTable, build_alias_table
from sage.application.understanding.layer import CanonicalGroup, ClaimLayer
from sage.application.understanding.scope_inference import infer_scope
from sage.domain.changes import ChangeEvent, UnparsedEntry
from sage.domain.claims import Claim, EnumerationClaim, Qualifiers
from sage.domain.documents import DocType
from sage.domain.normalize import value_signature


@dataclass(slots=True)
class ClaimsReport:
    documents: int = 0
    claims: int = 0
    rejected: dict[str, int] = field(default_factory=dict)
    events: int = 0
    unparsed_entries: int = 0
    aliases: int = 0
    enumerations: int = 0
    keys: int = 0
    multi_value_keys: int = 0
    numeric_coverage: float = 1.0
    failed_documents: list[str] = field(default_factory=list)
    model_splits: int = 0
    fallback_splits: int = 0


class BuildClaims:
    def __init__(
        self,
        repository: ClaimLayerRepository,
        embedder: Embedder,
        generator: StructuredGenerator,
        *,
        group_threshold: float,
    ) -> None:
        self._repository = repository
        self._embedder = embedder
        self._generator = generator
        self._group_threshold = group_threshold
        self._model_splits = 0
        self._fallback_splits = 0

    def run(self) -> ClaimsReport:
        report = ClaimsReport()
        claims: list[Claim] = []
        events: list[ChangeEvent] = []
        unparsed: list[UnparsedEntry] = []
        enumerations: list[EnumerationClaim] = []
        rejections: list[Rejection] = []
        entity_kinds: dict[str, str] = {}
        entry_texts: dict[str, str] = {}
        numbers_total = numbers_covered = 0

        inputs = sorted(self._repository.load_extraction_inputs(), key=lambda i: i.document.doc_id)
        report.documents = len(inputs)
        for item in inputs:
            doc_id = item.document.doc_id
            if item.doc_type is DocType.CHANGELOG:
                log = interpret_changelog(self._generator, item.document, item.texts)
                entry_texts.update(item.texts)
                events.extend(log.events)
                unparsed.extend(log.unparsed)
                rejections.extend(log.rejections)
                entity_kinds.update(log.entity_kinds)
                if log.error:
                    report.failed_documents.append(f"{doc_id}: {log.error}")
                continue
            outcome: ExtractionOutcome = extract_claims(
                self._generator, item.document, item.texts, item.doc_date
            )
            if outcome.error:
                report.failed_documents.append(f"{doc_id}: {outcome.error}")
            claims.extend(outcome.claims)
            enumerations.extend(outcome.enumerations)
            rejections.extend(outcome.rejections)
            numbers_total += outcome.numbers_total
            numbers_covered += outcome.numbers_covered

        aliases = build_alias_table(events)
        claims = [self._resolve_claim(c, aliases) for c in claims]
        events = [self._resolve_event(e, aliases) for e in events]
        claims, events, groups = self._assign_keys(claims, events)
        events, groups = self._scope_events(claims, events, groups, entry_texts)

        layer = ClaimLayer(
            claims=tuple(claims),
            events=tuple(events),
            unparsed=tuple(unparsed),
            enumerations=tuple(enumerations),
            aliases=aliases.aliases,
            entities=self._entities(claims, events, aliases, entity_kinds),
            groups=groups,
        )
        self._repository.save_claim_layer(layer)

        by_key: dict[str, set[str]] = defaultdict(set)
        for claim in claims:
            if claim.canonical_key:
                by_key[claim.canonical_key].add(value_signature(claim.value))
        report.claims = len(claims)
        report.rejected = rejection_summary(rejections)
        report.events = len(events)
        report.unparsed_entries = len(unparsed)
        report.aliases = len(aliases.aliases)
        report.enumerations = len(enumerations)
        report.keys = len(by_key)
        report.multi_value_keys = sum(1 for sigs in by_key.values() if len(sigs) > 1)
        report.numeric_coverage = numbers_covered / numbers_total if numbers_total else 1.0
        report.model_splits = self._model_splits
        report.fallback_splits = self._fallback_splits
        return report

    @staticmethod
    def _qualifiers(qualifiers: Qualifiers, aliases: AliasTable) -> Qualifiers:
        return tuple(sorted((k, aliases.resolve(v)) for k, v in qualifiers))

    def _resolve_claim(self, claim: Claim, aliases: AliasTable) -> Claim:
        return replace(
            claim,
            subject=aliases.resolve(claim.subject),
            qualifiers=self._qualifiers(claim.qualifiers, aliases),
        )

    def _resolve_event(self, event: ChangeEvent, aliases: AliasTable) -> ChangeEvent:
        return replace(
            event,
            subject=aliases.resolve(event.subject),
            scope=self._qualifiers(event.scope, aliases),
        )

    def _assign_keys(
        self, claims: list[Claim], events: list[ChangeEvent]
    ) -> tuple[list[Claim], list[ChangeEvent], dict[str, CanonicalGroup]]:
        pairs = [(c.subject, c.attribute) for c in claims]
        pairs += [(e.subject, e.attribute or "") for e in events]
        canonicalizer = Canonicalizer(self._embedder, self._generator, self._group_threshold)
        grouped = canonicalizer.group_pairs(pairs, _profiles(claims, events))
        groups: dict[str, CanonicalGroup] = {}

        def key_for(subject: str, attribute: str, qualifiers: Qualifiers) -> tuple[str, str]:
            info = grouped[(subject, attribute)]
            key = canonical_key(info.group_id, qualifiers)
            groups.setdefault(key, CanonicalGroup(info.group_id, info.subject, info.attribute))
            return key, info.group_id

        keyed_claims = []
        for c in claims:
            key, group = key_for(c.subject, c.attribute, c.qualifiers)
            keyed_claims.append(replace(c, canonical_key=key, group_id=group))
        keyed_events = []
        for e in events:
            key, group = key_for(e.subject, e.attribute or "", e.scope)
            keyed_events.append(replace(e, canonical_key=key, group_id=group))
        self._model_splits = canonicalizer.model_splits
        self._fallback_splits = canonicalizer.fallback_splits
        return keyed_claims, keyed_events, groups

    @staticmethod
    def _scope_events(
        claims: list[Claim],
        events: list[ChangeEvent],
        groups: dict[str, CanonicalGroup],
        entry_texts: dict[str, str],
    ) -> tuple[list[ChangeEvent], dict[str, CanonicalGroup]]:
        """Give an event with no scope the audience its entry names, and re-key it accordingly."""
        by_group: dict[str, list[Qualifiers]] = defaultdict(list)
        for claim in claims:
            if claim.group_id:
                by_group[claim.group_id].append(claim.qualifiers)
        scoped: list[ChangeEvent] = []
        for event in events:
            group = event.group_id or ""
            scope = infer_scope(
                event.scope, entry_texts.get(event.passage_id, ""), by_group.get(group, [])
            )
            if scope == event.scope or not event.canonical_key:
                scoped.append(event)
                continue
            key = canonical_key(group, scope)
            groups.setdefault(key, groups[event.canonical_key])
            scoped.append(replace(event, scope=scope, canonical_key=key))
        return scoped, groups

    @staticmethod
    def _entities(
        claims: list[Claim],
        events: list[ChangeEvent],
        aliases: AliasTable,
        entity_kinds: dict[str, str],
    ) -> tuple[tuple[str, str], ...]:
        found: Counter[tuple[str, str]] = Counter()
        for claim in claims:
            found[("subject", claim.subject)] += 1
            for dimension, value in claim.qualifiers:
                found[(dimension, value)] += 1
        for event in events:
            found[("subject", event.subject)] += 1
            for dimension, value in event.scope:
                found[(dimension, value)] += 1
        for alias in aliases.aliases:
            kind = entity_kinds.get(alias.alias, "entity")
            found[(kind, alias.entity)] += 1
        return tuple(sorted(found))


def _profiles(claims: list[Claim], events: list[ChangeEvent]) -> dict[tuple[str, str], PairProfile]:
    """What each (subject, attribute) pair states: value kinds and a few example values."""
    kinds: dict[tuple[str, str], set[str]] = defaultdict(set)
    dims: dict[tuple[str, str], set[str]] = defaultdict(set)
    samples: dict[tuple[str, str], list[str]] = defaultdict(list)
    stated: dict[tuple[str, str], set[tuple[str, str]]] = defaultdict(set)
    witnessed: dict[tuple[str, str], set[tuple[str, str, str]]] = defaultdict(set)

    def note(pair: tuple[str, str], quals: Qualifiers, value_kind: str, text: str) -> None:
        kinds[pair].add(value_kind)
        dims[pair].update(k for k, _ in quals)
        if len(samples[pair]) < 3:
            condition = ", ".join(f"{k}={v}" for k, v in quals)
            samples[pair].append(f"{condition}: {text}" if condition else text)

    for claim in claims:
        note(
            (claim.subject, claim.attribute),
            claim.qualifiers,
            claim.value.kind.value,
            claim.value_text,
        )
        condition = ",".join(f"{k}={v}".lower() for k, v in sorted(claim.qualifiers))
        signature = value_signature(claim.value)
        stated[(claim.subject, claim.attribute)].add((condition, signature))
        witnessed[(claim.subject, claim.attribute)].add((claim.doc_id, condition, signature))
    for event in events:
        value, text = (
            event.new_value or event.old_value,
            event.new_value_text or event.old_value_text,
        )
        if value is not None and text:
            note((event.subject, event.attribute or ""), event.scope, value.kind.value, text)
    return {
        pair: PairProfile(
            frozenset(found),
            "; ".join(samples[pair]),
            frozenset(dims[pair]),
            frozenset(stated[pair]),
            frozenset(witnessed[pair]),
        )
        for pair, found in kinds.items()
    }
