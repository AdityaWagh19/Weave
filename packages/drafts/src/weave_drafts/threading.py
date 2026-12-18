"""Deterministic column-signature shaft grouping (P4 T4.2, D-05)."""

from __future__ import annotations

from dataclasses import dataclass

from weave_domain.matrix import Matrix

from weave_drafts.errors import DraftConfigError


@dataclass(frozen=True, slots=True)
class ShaftGroup:
    """One shaft and the warp ends assigned to it."""

    shaft_id: int
    signature: str
    signature_index: int
    ends: tuple[int, ...]
    split_index: int
    split_count: int

    def to_document(self) -> dict[str, object]:
        return {
            "shaft_id": self.shaft_id,
            "signature": self.signature,
            "signature_index": self.signature_index,
            "ends": list(self.ends),
            "split_index": self.split_index,
            "split_count": self.split_count,
        }


@dataclass(frozen=True, slots=True)
class ShaftGrouping:
    """Deterministic grouping result and per-end threading."""

    groups: tuple[ShaftGroup, ...]
    threading: tuple[int, ...]
    distinct_signatures: tuple[str, ...]
    heddle_splits: int

    @property
    def shaft_count(self) -> int:
        return len(self.groups)

    def group_documents(self) -> list[dict[str, object]]:
        return [group.to_document() for group in self.groups]


def group_by_column_signature(
    matrix: Matrix,
    *,
    heddle_capacity: int | None = None,
) -> ShaftGrouping:
    """Group ends by identical column signature in first-occurrence order.

    Shaft IDs are assigned 1..N in deterministic order: distinct signatures in
    order of their first end index, and within each signature split chunks in
    end order. Ends with the same signature and no heddle splitting share one
    shaft. If ``heddle_capacity`` is configured, a group larger than the
    capacity is split into deterministic chunks of at most that size, producing
    multiple shafts with the same signature.
    """
    if heddle_capacity is not None and (
        isinstance(heddle_capacity, bool)
        or not isinstance(heddle_capacity, int)
        or heddle_capacity < 1
    ):
        raise DraftConfigError("heddle_capacity must be a positive integer or None")

    signature_order: list[bytes] = []
    members: dict[bytes, list[int]] = {}
    for end in range(matrix.columns):
        signature = matrix.column_signature(end)
        if signature not in members:
            signature_order.append(signature)
            members[signature] = []
        members[signature].append(end)

    threading = [0] * matrix.columns
    groups: list[ShaftGroup] = []
    next_shaft_id = 1
    for signature_index, signature in enumerate(signature_order, start=1):
        ends = members[signature]
        if heddle_capacity is None:
            chunks = [tuple(ends)]
        else:
            chunks = [
                tuple(ends[offset : offset + heddle_capacity])
                for offset in range(0, len(ends), heddle_capacity)
            ]
        split_count = len(chunks)
        for split_index, chunk in enumerate(chunks, start=1):
            shaft_id = next_shaft_id
            next_shaft_id += 1
            for end in chunk:
                threading[end] = shaft_id
            groups.append(
                ShaftGroup(
                    shaft_id=shaft_id,
                    signature=signature.decode("ascii"),
                    signature_index=signature_index,
                    ends=chunk,
                    split_index=split_index,
                    split_count=split_count,
                )
            )

    distinct = tuple(signature.decode("ascii") for signature in signature_order)
    heddle_splits = len(groups) - len(distinct)
    return ShaftGrouping(
        groups=tuple(groups),
        threading=tuple(threading),
        distinct_signatures=distinct,
        heddle_splits=heddle_splits,
    )


__all__ = ["ShaftGroup", "ShaftGrouping", "group_by_column_signature"]
