"""Shared skill extraction for resume text and prepared job text."""

from collections.abc import Mapping, Sequence
import re
import unicodedata

import spacy
from spacy.matcher import PhraseMatcher
from spacy.tokens import Span
from spacy.util import filter_spans

from interfaces import ISkillExtractor
from skill_aliases import SKILL_ALIASES


class SkillExtractor(ISkillExtractor):
    """Find vocabulary terms and return canonical skill names.

    Matching is case-insensitive and token-based.
    """

    def __init__(
        self,
        skill_aliases: Mapping[str, Sequence[str]] | None = None,
    ) -> None:
        vocabulary = (
            SKILL_ALIASES
            if skill_aliases is None
            else skill_aliases
        )

        # A blank English pipeline is sufficient for this matcher.
        # No downloaded spaCy language model is required.
        self._nlp = spacy.blank("en")

        self._matcher = PhraseMatcher(
            self._nlp.vocab,
            attr="LOWER",
        )

        self._canonical_by_match_id: dict[int, str] = {}

        self._build_patterns(vocabulary)

    @staticmethod
    def _normalize(text: str) -> str:
        """Normalize common text variations before tokenization."""
        text = unicodedata.normalize("NFKC", text)

        text = text.translate(
            str.maketrans(
                {
                    "\u2010": "-",  # Hyphen
                    "\u2011": "-",  # Nonbreaking hyphen
                    "\u2012": "-",  # Figure dash
                    "\u2013": "-",  # En dash
                    "\u2014": "-",  # Em dash
                    "\u2212": "-",  # Minus sign
                }
            )
        )

        # Treat tabs, line breaks, and repeated spaces consistently.
        return re.sub(r"\s+", " ", text).strip()

    def _build_patterns(
        self,
        vocabulary: Mapping[str, Sequence[str]],
    ) -> None:
        if not isinstance(vocabulary, Mapping):
            raise TypeError(
                "skill_aliases must be a mapping of canonical "
                "skill names to alias sequences."
            )

        # Detect identical token patterns assigned to different skills.
        pattern_owners: dict[tuple[str, ...], str] = {}

        for index, (canonical, aliases) in enumerate(
            vocabulary.items()
        ):
            if (
                not isinstance(canonical, str)
                or not canonical.strip()
                or canonical != canonical.strip()
            ):
                raise ValueError(
                    "Canonical skill names must be nonempty "
                    "strings without surrounding whitespace."
                )

            if (
                not isinstance(aliases, Sequence)
                or isinstance(aliases, (str, bytes))
            ):
                raise TypeError(
                    f"Aliases for {canonical!r} must be a "
                    "sequence of strings."
                )

            patterns = []

            # Include the canonical name automatically.
            for phrase in (canonical, *aliases):
                if not isinstance(phrase, str):
                    raise TypeError(
                        f"Aliases for {canonical!r} must "
                        "contain only strings."
                    )

                normalized = self._normalize(phrase)

                if not normalized:
                    raise ValueError(
                        f"Empty alias found for {canonical!r}."
                    )

                pattern = self._nlp.make_doc(normalized)

                # Match PhraseMatcher's LOWER attribute.
                token_key = tuple(
                    token.lower_ for token in pattern
                )

                owner = pattern_owners.get(token_key)

                if owner is not None:
                    if owner != canonical:
                        raise ValueError(
                            f"Alias {phrase!r} is assigned to "
                            f"both {owner!r} and {canonical!r}."
                        )

                    # Repeated aliases for the same skill
                    # do not need another pattern.
                    continue

                pattern_owners[token_key] = canonical
                patterns.append(pattern)

            if patterns:
                label = f"SKILL_{index}"

                self._matcher.add(
                    label,
                    patterns,
                )

                match_id = self._nlp.vocab.strings[label]

                self._canonical_by_match_id[
                    match_id
                ] = canonical

    def extract(self, text: str) -> list[str]:
        """Return unique canonical skills, preferring longer overlaps."""
        if not isinstance(text, str):
            raise TypeError("text must be a string.")

        normalized = self._normalize(text)

        if not normalized:
            return []

        doc = self._nlp.make_doc(normalized)

        # Preserve each match's location and skill identifier.
        spans = [
            Span(
                doc,
                start,
                end,
                label=match_id,
            )
            for match_id, start, end in self._matcher(doc)
        ]

        # Keep the longest match when matched phrases overlap.
        # Separate mentions elsewhere in the text are preserved.
        filtered_spans = filter_spans(spans)

        matched_skills = {
            self._canonical_by_match_id[span.label]
            for span in filtered_spans
        }

        return sorted(
            matched_skills,
            key=str.casefold,
        )
