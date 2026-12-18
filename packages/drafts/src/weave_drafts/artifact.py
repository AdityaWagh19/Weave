"""Immutable, canonical, hash-linked DraftArtifact (P4 T4.1/T4.7).

Draft IDs and shaft/treadle IDs are 1-based (conventions match the golden draft
reference). The direct lift plan is the canonical execution form; tie-up and
treadling are an optional additional realization, and both must agree when
present.
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, cast

from weave_domain.canonical import canonical_json, sha256_hex
from weave_domain.registry import LoomProfile
from weave_patterns.artifact import Frozen, freeze_data, thaw_data

from weave_drafts.errors import DraftArtifactError, DraftError
from weave_drafts.options import (
    REALIZATION_COMBINED,
    REALIZATION_DIRECT,
    REALIZATION_OUTPUTS,
    ReedMetadata,
)

DRAFT_SCHEMA_VERSION = "1.0"
DRAFT_COMPILER_VERSION = "0.1.0"
DRAFT_ALGORITHM = "signature-grouping"
DRAFT_ALGORITHM_VERSION = "1.0"
DOMAIN_REVIEW_STATUS = "domain-review-pending"

_HASH_RE = re.compile(r"^[0-9a-f]{64}$")
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_DRAFT_ID_RE = re.compile(r"^drf_[0-9a-f]{24}$")
_TREADLE_KEY_RE = re.compile(r"^[1-9][0-9]*$")


def _as_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise DraftArtifactError(f"{name} must be an integer")
    return value


def _normalize_int_sequence(
    value: object,
    name: str,
    *,
    minimum: int = 1,
    strictly_increasing: bool = False,
) -> tuple[int, ...]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise DraftArtifactError(f"{name} must be a sequence of integers")
    items: list[int] = []
    for index, item in enumerate(value):
        number = _as_int(item, f"{name}[{index}]")
        if number < minimum:
            raise DraftArtifactError(f"{name}[{index}] must be >= {minimum}")
        items.append(number)
    if strictly_increasing and any(
        right <= left for left, right in itertools.pairwise(items)
    ):
        raise DraftArtifactError(
            f"{name} must contain unique shaft IDs in ascending order"
        )
    return tuple(items)


@dataclass(frozen=True, slots=True)
class DraftArtifact:
    """Immutable draft with canonical identity/hash and 1-based IDs."""

    pattern_hash: str
    loom_profile: LoomProfile
    threading: Sequence[int]
    lift_plan: Sequence[Sequence[int]]
    provenance: Mapping[str, Frozen] | None = None
    tie_up: Mapping[str, Sequence[int]] | None = None
    treadling: Sequence[int] | None = None
    reed: ReedMetadata | Mapping[str, object] | None = None
    pattern_id: str | None = None
    profile_selection: str = "explicit"
    realization: str | None = None
    rows: int | None = None
    columns: int | None = None
    shaft_count: int | None = None
    treadle_count: int | None = None
    schema_version: str = DRAFT_SCHEMA_VERSION
    compiler_version: str = DRAFT_COMPILER_VERSION
    algorithm: str = DRAFT_ALGORITHM
    algorithm_version: str = DRAFT_ALGORITHM_VERSION
    warnings: Sequence[str] = ()
    draft_id: str = ""

    def __post_init__(self) -> None:
        if self.schema_version != DRAFT_SCHEMA_VERSION:
            raise DraftArtifactError(
                f"unsupported draft schema version {self.schema_version!r}; "
                f"expected {DRAFT_SCHEMA_VERSION!r}"
            )
        for name in ("compiler_version", "algorithm", "algorithm_version"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value:
                raise DraftArtifactError(f"{name} must be a non-empty string")
        if not isinstance(self.pattern_hash, str) or not _HASH_RE.fullmatch(
            self.pattern_hash
        ):
            raise DraftArtifactError("pattern_hash must be a lowercase SHA-256 hex digest")
        if self.pattern_id is not None and (
            not isinstance(self.pattern_id, str) or not _ID_RE.fullmatch(self.pattern_id)
        ):
            raise DraftArtifactError("pattern_id is not a valid stable identifier")
        if not isinstance(self.loom_profile, LoomProfile):
            raise DraftArtifactError("loom_profile must be a LoomProfile")
        if self.profile_selection not in ("auto", "explicit"):
            raise DraftArtifactError("profile_selection must be 'auto' or 'explicit'")
        if isinstance(self.warnings, (str, bytes)):
            raise DraftArtifactError("warnings must be a sequence of strings")
        warnings = tuple(self.warnings)
        if any(not isinstance(item, str) for item in warnings):
            raise DraftArtifactError("warnings must contain only strings")
        object.__setattr__(self, "warnings", warnings)

        if self.provenance is None:
            provenance: Mapping[str, Frozen] = MappingProxyType({})
        else:
            if not isinstance(self.provenance, Mapping):
                raise DraftArtifactError("provenance must be a mapping")
            try:
                frozen = freeze_data(dict(self.provenance))
            except ValueError as error:
                raise DraftArtifactError(f"provenance is not canonical: {error}") from error
            if not isinstance(frozen, Mapping):
                raise DraftArtifactError("provenance must be a mapping")
            provenance = frozen
        recorded_warnings = provenance.get("warnings")
        if recorded_warnings is not None:
            if not isinstance(recorded_warnings, (tuple, list)):
                raise DraftArtifactError("provenance.warnings must be a sequence of strings")
            provenance_warnings = tuple(recorded_warnings)
            if provenance_warnings != warnings:
                raise DraftArtifactError(
                    "provenance.warnings does not match the artifact warnings"
                )
        object.__setattr__(self, "provenance", provenance)

        threading = _normalize_int_sequence(
            self.threading, "threading", minimum=1
        )
        if not threading:
            raise DraftArtifactError("threading must contain at least one warp end")
        threaded_shafts = set(threading)
        max_shaft = max(threaded_shafts)
        if threaded_shafts != set(range(1, max_shaft + 1)):
            raise DraftArtifactError(
                "threading shaft IDs must be contiguous 1..shaft_count"
            )
        if self.shaft_count is None:
            shaft_count = max_shaft
        else:
            shaft_count = _as_int(self.shaft_count, "shaft_count")
            if shaft_count != max_shaft:
                raise DraftArtifactError(
                    f"shaft_count {shaft_count} does not match threading shafts 1..{max_shaft}"
                )
        object.__setattr__(self, "threading", threading)
        object.__setattr__(self, "shaft_count", shaft_count)
        valid_shafts = set(range(1, shaft_count + 1))

        if isinstance(self.lift_plan, (str, bytes)) or not isinstance(
            self.lift_plan, Sequence
        ):
            raise DraftArtifactError("lift_plan must be a sequence of shaft sets")
        plan_rows: list[tuple[int, ...]] = []
        for pick, raw_shafts in enumerate(self.lift_plan):
            shafts = _normalize_int_sequence(
                raw_shafts,
                f"lift_plan[{pick}]",
                minimum=1,
                strictly_increasing=True,
            )
            unknown = set(shafts) - valid_shafts
            if unknown:
                raise DraftArtifactError(
                    f"lift_plan[{pick}] references unknown shaft ID(s): "
                    + ", ".join(str(item) for item in sorted(unknown))
                )
            plan_rows.append(shafts)
        if not plan_rows:
            raise DraftArtifactError("lift_plan must contain at least one pick")
        lift_plan = tuple(plan_rows)
        object.__setattr__(self, "lift_plan", lift_plan)

        computed_rows = len(lift_plan)
        computed_columns = len(threading)
        if self.rows is not None:
            rows = _as_int(self.rows, "rows")
            if rows != computed_rows:
                raise DraftArtifactError(
                    f"recorded rows {rows} do not match lift_plan length {computed_rows}"
                )
        if self.columns is not None:
            columns = _as_int(self.columns, "columns")
            if columns != computed_columns:
                raise DraftArtifactError(
                    f"recorded columns {columns} do not match threading length "
                    f"{computed_columns}"
                )
        object.__setattr__(self, "rows", computed_rows)
        object.__setattr__(self, "columns", computed_columns)

        tie_up_present = self.tie_up is not None
        treadling_present = self.treadling is not None
        if tie_up_present != treadling_present:
            raise DraftArtifactError(
                "tie_up and treadling must be provided together or both be absent"
            )
        if not tie_up_present:
            if self.treadle_count not in (None, 0):
                raise DraftArtifactError(
                    "treadle_count must be 0 or None for a direct-lift-only draft"
                )
            derived_treadle_count = 0
            tie_up_normalized: Mapping[str, tuple[int, ...]] | None = None
            treadling_normalized: tuple[int, ...] | None = None
            derived_realization = REALIZATION_DIRECT
        else:
            assert self.tie_up is not None
            assert self.treadling is not None
            tie_up_normalized, derived_treadle_count = self._normalize_tie_up(
                self.tie_up, valid_shafts
            )
            treadling_normalized = self._normalize_treadling(
                self.treadling, computed_rows, tie_up_normalized, derived_treadle_count
            )
            for pick, lift_set in enumerate(lift_plan):
                treadle_key = str(treadling_normalized[pick])
                if lift_set != tie_up_normalized[treadle_key]:
                    raise DraftArtifactError(
                        f"lift_plan[{pick}] does not equal tie_up[{treadle_key}] "
                        "from treadling"
                    )
            if self.treadle_count is not None:
                recorded = _as_int(self.treadle_count, "treadle_count")
                if recorded != derived_treadle_count:
                    raise DraftArtifactError(
                        f"treadle_count {recorded} does not match tie_up size "
                        f"{derived_treadle_count}"
                    )
            derived_realization = REALIZATION_COMBINED
        if tie_up_present:
            object.__setattr__(self, "tie_up", tie_up_normalized)
            object.__setattr__(self, "treadling", treadling_normalized)
        object.__setattr__(self, "treadle_count", derived_treadle_count)
        if self.realization is None:
            object.__setattr__(self, "realization", derived_realization)
        elif self.realization not in REALIZATION_OUTPUTS or (
            self.realization != derived_realization
        ):
            raise DraftArtifactError(
                f"realization {self.realization!r} does not match the draft data "
                f"({derived_realization!r})"
            )

        reed = self.reed
        if reed is not None and not isinstance(reed, ReedMetadata):
            if not isinstance(reed, Mapping):
                raise DraftArtifactError("reed must be ReedMetadata, an object, or None")
            try:
                reed = ReedMetadata.from_document(reed)
            except ValueError as error:
                raise DraftArtifactError(f"malformed reed metadata: {error}") from error
        object.__setattr__(self, "reed", reed)

        identity = self.hashed_document()
        expected_id = "drf_" + sha256_hex(identity)[:24]
        if not self.draft_id:
            object.__setattr__(self, "draft_id", expected_id)
        elif not isinstance(self.draft_id, str) or not _DRAFT_ID_RE.fullmatch(
            self.draft_id
        ):
            raise DraftArtifactError("draft_id is not a valid stable identifier")
        elif self.draft_id != expected_id:
            raise DraftArtifactError(
                f"draft_id {self.draft_id!r} does not match the draft identity "
                f"({expected_id!r})"
            )

    def _normalize_tie_up(
        self,
        raw_tie_up: Mapping[str, Sequence[int]],
        valid_shafts: set[int],
    ) -> tuple[Mapping[str, tuple[int, ...]], int]:
        if not isinstance(raw_tie_up, Mapping):
            raise DraftArtifactError("tie_up must be a mapping")
        parsed: dict[int, tuple[int, ...]] = {}
        for raw_key, raw_shafts in raw_tie_up.items():
            if not isinstance(raw_key, str) or not _TREADLE_KEY_RE.fullmatch(raw_key):
                raise DraftArtifactError(
                    "tie_up keys must be canonical 1-based treadle IDs"
                )
            treadle_id = int(raw_key)
            if treadle_id in parsed:
                raise DraftArtifactError(f"duplicate treadle ID {treadle_id}")
            shafts = _normalize_int_sequence(
                raw_shafts,
                f"tie_up[{raw_key}]",
                minimum=1,
                strictly_increasing=True,
            )
            unknown = set(shafts) - valid_shafts
            if unknown:
                raise DraftArtifactError(
                    f"tie_up[{raw_key}] references unknown shaft ID(s): "
                    + ", ".join(str(item) for item in sorted(unknown))
                )
            parsed[treadle_id] = shafts
        if not parsed:
            raise DraftArtifactError("tie_up must contain at least one treadle")
        ids = sorted(parsed)
        if ids != list(range(1, len(ids) + 1)):
            raise DraftArtifactError("tie_up treadle IDs must be contiguous 1..treadle_count")
        normalized = {
            str(treadle_id): parsed[treadle_id]
            for treadle_id in ids
        }
        return MappingProxyType(normalized), len(ids)

    def _normalize_treadling(
        self,
        raw_treadling: Sequence[int],
        rows: int,
        tie_up: Mapping[str, tuple[int, ...]],
        treadle_count: int,
    ) -> tuple[int, ...]:
        treadling = _normalize_int_sequence(raw_treadling, "treadling", minimum=1)
        if len(treadling) != rows:
            raise DraftArtifactError(
                f"treadling length {len(treadling)} does not match pick count {rows}"
            )
        for pick, treadle_id in enumerate(treadling):
            if treadle_id > treadle_count or str(treadle_id) not in tie_up:
                raise DraftArtifactError(
                    f"treadling[{pick}] references unknown treadle ID {treadle_id}"
                )
        used = set(treadling)
        expected = set(range(1, treadle_count + 1))
        if used != expected:
            raise DraftArtifactError(
                "every tie-up treadle must be referenced by the treadling"
            )
        return treadling

    @property
    def profile_id(self) -> str:
        return self.loom_profile.profile_id

    @property
    def profile_version(self) -> str:
        return self.loom_profile.profile_version

    @property
    def profile_hash(self) -> str:
        return self.loom_profile.content_hash()

    @property
    def draft_hash(self) -> str:
        return self.content_hash()

    @property
    def has_treadle_realization(self) -> bool:
        return self.tie_up is not None and self.treadling is not None

    @property
    def is_direct_only(self) -> bool:
        return not self.has_treadle_realization

    def loom_profile_ref(self) -> dict[str, str]:
        return {
            "profile_id": self.loom_profile.profile_id,
            "profile_version": self.loom_profile.profile_version,
            "profile_hash": self.loom_profile.content_hash(),
        }

    def hashed_document(self) -> dict[str, Any]:
        """Canonical identity document without derived draft ID/hash."""
        tie_up_doc: dict[str, list[int]] | None = None
        if self.tie_up is not None:
            tie_up_doc = {
                key: list(shafts)
                for key, shafts in sorted(
                    self.tie_up.items(), key=lambda item: int(item[0])
                )
            }
        treadling_doc: list[int] | None = None
        if self.treadling is not None:
            treadling_doc = list(self.treadling)
        reed_doc: dict[str, object] | None = None
        if isinstance(self.reed, ReedMetadata):
            reed_doc = self.reed.to_document()
        return {
            "artifact_type": "draft",
            "schema_version": self.schema_version,
            "pattern_id": self.pattern_id,
            "pattern_hash": self.pattern_hash,
            "loom_profile": self.loom_profile.to_document(),
            "loom_profile_ref": self.loom_profile_ref(),
            "profile_selection": self.profile_selection,
            "realization": self.realization,
            "rows": self.rows,
            "columns": self.columns,
            "shaft_count": self.shaft_count,
            "treadle_count": self.treadle_count,
            "threading": list(self.threading),
            "lift_plan": [
                list(shafts) for shafts in self.lift_plan
            ],
            "tie_up": tie_up_doc,
            "treadling": treadling_doc,
            "reed": reed_doc,
            "compiler_version": self.compiler_version,
            "algorithm": self.algorithm,
            "algorithm_version": self.algorithm_version,
            "warnings": list(self.warnings),
            "provenance": thaw_data(self.provenance or MappingProxyType({})),
        }

    def content_hash(self) -> str:
        return sha256_hex(self.hashed_document())

    def artifact_hash(self) -> str:
        return self.content_hash()

    def to_document(self) -> dict[str, Any]:
        document = self.hashed_document()
        document["draft_id"] = self.draft_id
        document["draft_hash"] = self.content_hash()
        return document

    def canonical_json(self) -> str:
        return canonical_json(self.to_document())

    def verify(self) -> bool:
        try:
            DraftArtifact(
                pattern_hash=self.pattern_hash,
                loom_profile=self.loom_profile,
                threading=tuple(self.threading),
                lift_plan=tuple(tuple(row) for row in self.lift_plan),
                provenance=self.provenance,
                tie_up=self.tie_up,
                treadling=self.treadling,
                reed=self.reed,
                pattern_id=self.pattern_id,
                profile_selection=self.profile_selection,
                realization=self.realization,
                rows=self.rows,
                columns=self.columns,
                shaft_count=self.shaft_count,
                treadle_count=self.treadle_count,
                schema_version=self.schema_version,
                compiler_version=self.compiler_version,
                algorithm=self.algorithm,
                algorithm_version=self.algorithm_version,
                warnings=self.warnings,
                draft_id=self.draft_id,
            )
        except (DraftError, TypeError, ValueError):
            return False
        return True

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> DraftArtifact:
        if not isinstance(document, Mapping):
            raise DraftArtifactError("draft artifact document must be an object")
        unknown = set(document) - _DOCUMENT_FIELDS
        if unknown:
            raise DraftArtifactError(
                "unknown draft artifact field(s): "
                + ", ".join(sorted(str(key) for key in unknown))
            )
        try:
            artifact_type = document.get("artifact_type", "draft")
            if artifact_type != "draft":
                raise DraftArtifactError(f"unsupported artifact_type {artifact_type!r}")
            schema_version = _require_string(
                document.get("schema_version", DRAFT_SCHEMA_VERSION),
                "schema_version",
            )
            recorded_id = _require_string(document["draft_id"], "draft_id")
            recorded_hash = _require_string(document["draft_hash"], "draft_hash")
            if not _HASH_RE.fullmatch(recorded_hash):
                raise DraftArtifactError(
                    "draft_hash must be a lowercase SHA-256 hex digest"
                )
            pattern_hash = _require_string(document["pattern_hash"], "pattern_hash")
            raw_profile = document["loom_profile"]
            if not isinstance(raw_profile, Mapping):
                raise DraftArtifactError("loom_profile must be an object")
            try:
                profile = LoomProfile.from_document(raw_profile)
            except (TypeError, ValueError) as error:
                raise DraftArtifactError(f"malformed loom_profile: {error}") from error
            if "loom_profile_ref" in document:
                ref = document["loom_profile_ref"]
                if not isinstance(ref, Mapping) or set(ref) != {
                    "profile_id",
                    "profile_version",
                    "profile_hash",
                }:
                    raise DraftArtifactError(
                        "loom_profile_ref must contain exactly profile_id, "
                        "profile_version and profile_hash"
                    )
                expected_ref = {
                    "profile_id": profile.profile_id,
                    "profile_version": profile.profile_version,
                    "profile_hash": profile.content_hash(),
                }
                if dict(ref) != expected_ref:
                    raise DraftArtifactError(
                        "recorded loom_profile_ref does not match loom_profile"
                    )
            raw_threading = document["threading"]
            if not isinstance(raw_threading, list):
                raise DraftArtifactError("threading must be a list")
            raw_plan = document["lift_plan"]
            if not isinstance(raw_plan, list) or any(
                not isinstance(row, list) for row in raw_plan
            ):
                raise DraftArtifactError("lift_plan must be a list of lists")
            raw_tie_up = document.get("tie_up")
            if raw_tie_up is not None and (
                not isinstance(raw_tie_up, Mapping)
                or any(
                    not isinstance(key, str) or not isinstance(value, list)
                    for key, value in raw_tie_up.items()
                )
            ):
                raise DraftArtifactError("tie_up must be an object of shaft lists")
            raw_treadling = document.get("treadling")
            if raw_treadling is not None and not isinstance(raw_treadling, list):
                raise DraftArtifactError("treadling must be a list or null")
            raw_warnings = document.get("warnings", [])
            if not isinstance(raw_warnings, list) or any(
                not isinstance(item, str) for item in raw_warnings
            ):
                raise DraftArtifactError("warnings must be a list of strings")
            raw_provenance = document.get("provenance", {})
            if not isinstance(raw_provenance, Mapping):
                raise DraftArtifactError("provenance must be an object")
            raw_reed = document.get("reed")
            if raw_reed is not None and not isinstance(raw_reed, Mapping):
                raise DraftArtifactError("reed must be an object or null")
            raw_pattern_id = document.get("pattern_id")
            if raw_pattern_id is not None and not isinstance(raw_pattern_id, str):
                raise DraftArtifactError("pattern_id must be a string or null")
            raw_realization = document.get("realization")
            if raw_realization is not None and not isinstance(raw_realization, str):
                raise DraftArtifactError("realization must be a string or null")
            raw_selection = document.get("profile_selection", "explicit")
            if not isinstance(raw_selection, str):
                raise DraftArtifactError("profile_selection must be a string")
            recorded_rows = _optional_int(document, "rows")
            recorded_columns = _optional_int(document, "columns")
            recorded_shafts = _optional_int(document, "shaft_count")
            recorded_treadles = _optional_int(document, "treadle_count")
            artifact = cls(
                pattern_hash=pattern_hash,
                loom_profile=profile,
                threading=raw_threading,
                lift_plan=raw_plan,
                provenance=raw_provenance,
                tie_up=cast("Mapping[str, Sequence[int]] | None", raw_tie_up),
                treadling=cast("Sequence[int] | None", raw_treadling),
                reed=cast("ReedMetadata | Mapping[str, object] | None", raw_reed),
                pattern_id=raw_pattern_id,
                profile_selection=raw_selection,
                realization=raw_realization,
                rows=recorded_rows,
                columns=recorded_columns,
                shaft_count=recorded_shafts,
                treadle_count=recorded_treadles,
                schema_version=schema_version,
                compiler_version=_require_string(
                    document.get("compiler_version", DRAFT_COMPILER_VERSION),
                    "compiler_version",
                ),
                algorithm=_require_string(
                    document.get("algorithm", DRAFT_ALGORITHM), "algorithm"
                ),
                algorithm_version=_require_string(
                    document.get("algorithm_version", DRAFT_ALGORITHM_VERSION),
                    "algorithm_version",
                ),
                warnings=raw_warnings,
                draft_id=recorded_id,
            )
        except DraftError:
            raise
        except (KeyError, TypeError, ValueError) as error:
            raise DraftArtifactError(f"malformed draft artifact: {error}") from error
        if artifact.content_hash() != recorded_hash:
            raise DraftArtifactError("recorded draft_hash does not match the artifact")
        return artifact


_DOCUMENT_FIELDS = frozenset(
    {
        "artifact_type",
        "schema_version",
        "draft_id",
        "draft_hash",
        "pattern_id",
        "pattern_hash",
        "loom_profile",
        "loom_profile_ref",
        "profile_selection",
        "realization",
        "rows",
        "columns",
        "shaft_count",
        "treadle_count",
        "threading",
        "lift_plan",
        "tie_up",
        "treadling",
        "reed",
        "compiler_version",
        "algorithm",
        "algorithm_version",
        "warnings",
        "provenance",
    }
)


def _require_string(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise DraftArtifactError(f"{name} must be a string")
    return value


def _optional_int(document: Mapping[str, Any], name: str) -> int | None:
    if name not in document or document[name] is None:
        return None
    value = document[name]
    if isinstance(value, bool) or not isinstance(value, int):
        raise DraftArtifactError(f"{name} must be an integer or null")
    return value


__all__ = [
    "DOMAIN_REVIEW_STATUS",
    "DRAFT_ALGORITHM",
    "DRAFT_ALGORITHM_VERSION",
    "DRAFT_COMPILER_VERSION",
    "DRAFT_SCHEMA_VERSION",
    "DraftArtifact",
]
