"""Deterministic creative realization: validation -> draft -> simulation."""

from __future__ import annotations

from dataclasses import dataclass

from weave_compiler import WeaveIR
from weave_drafts import (
    DraftCapabilityError,
    DraftError,
    DraftOptions,
    DraftResult,
    ProfileLike,
    generate_draft,
)
from weave_language import DesignSpec
from weave_simulator import (
    SimulationError,
    SimulationResult,
    SimulatorOptions,
    simulate_draft,
)
from weave_validation import ValidationOptions, ValidationReport, validate_pattern_from_ir

from weave_design.lowering import CapabilityLimitation, LoweringResult, lower_pattern

REALIZATION_SCHEMA_VERSION = "1.0"
LIMITATION_DRAFT_CAPABILITY = "DRAFT_CAPABILITY"
LIMITATION_DRAFT_FAILED = "DRAFT_FAILED"
LIMITATION_SIMULATION_FAILED = "SIMULATION_FAILED"
LIMITATION_VALIDATION_FAILED = "PATTERN_VALIDATION_FAILED"


def _draft_alternative(error: DraftCapabilityError) -> str:
    resource = error.resource
    if resource == "shafts":
        required = error.required_shafts or error.required
        if required is not None:
            return (
                f"Use a loom profile with at least {required} shaft(s), or reduce "
                "the number of distinct motif column signatures."
            )
        return "Use a loom profile with more shafts or simplify the motif placement."
    if resource == "treadles":
        required = error.required_treadles or error.required
        if required is not None:
            return (
                f"Use a loom profile with at least {required} treadle(s), or use a "
                "direct lift plan realization with more distinct lift capacity."
            )
        return "Use a loom profile with more treadles or simplify the motif placement."
    if resource == "repeat":
        return (
            "Reduce generated dimensions or motif placement complexity so the "
            "pattern fits the loom's repeat bounds."
        )
    if resource == "max_picks":
        return "Reduce the woven length in picks or use a loom profile with more picks."
    if resource == "empty_lift_sets":
        return (
            "Adjust motif effects so every pick raises at least one shaft (for "
            "example use warp_over or invert instead of weft_over on whole picks)."
        )
    return (
        "Adjust the loom profile/constraints or simplify the motif placement so a "
        "supported draft exists."
    )


@dataclass(frozen=True, slots=True)
class RealizationResult:
    """Lowered pattern plus validation, draft, simulation and limitations."""

    lowering: LoweringResult
    validation: ValidationReport | None
    draft_result: DraftResult | None
    simulation: SimulationResult | None
    limitations: tuple[CapabilityLimitation, ...]
    schema_version: str = REALIZATION_SCHEMA_VERSION

    def __post_init__(self) -> None:
        if self.schema_version != REALIZATION_SCHEMA_VERSION:
            raise ValueError(
                f"unsupported realization schema version {self.schema_version!r}"
            )
        if not isinstance(self.lowering, LoweringResult):
            raise ValueError("lowering must be a LoweringResult")
        object.__setattr__(self, "limitations", tuple(self.limitations))

    @property
    def pipeline_complete(self) -> bool:
        return (
            self.validation is not None
            and self.validation.ok
            and self.draft_result is not None
            and self.simulation is not None
            and self.simulation.ok
        )

    @property
    def status(self) -> str:
        if not self.pipeline_complete:
            return "failed"
        if self.limitations:
            return "limited"
        return "ok"

    @property
    def ok(self) -> bool:
        return self.status == "ok"

    def to_document(self) -> dict[str, object]:
        validation: dict[str, object] | None = None
        if self.validation is not None:
            validation = {
                "report_id": self.validation.report_id,
                "status": self.validation.status.value,
                "ok": self.validation.ok,
                "report_hash": self.validation.report_hash(),
            }
        draft: dict[str, object] | None = None
        if self.draft_result is not None:
            draft = {
                "draft_id": self.draft_result.draft.draft_id,
                "draft_hash": self.draft_result.draft.artifact_hash(),
                "profile_id": self.draft_result.draft.loom_profile.profile_id,
                "verification_status": self.draft_result.verification.status.value,
            }
        simulation: dict[str, object] | None = None
        if self.simulation is not None:
            simulation = {
                "simulation_id": self.simulation.simulation_id,
                "status": self.simulation.status.value,
                "matches": self.simulation.matches,
                "ok": self.simulation.ok,
                "simulation_hash": self.simulation.simulation_hash,
            }
        return {
            "artifact_type": "creative_realization",
            "schema_version": self.schema_version,
            "status": self.status,
            "ok": self.ok,
            "pipeline_complete": self.pipeline_complete,
            "lowering": self.lowering.to_document(),
            "validation": validation,
            "draft": draft,
            "simulation": simulation,
            "limitations": [item.to_document() for item in self.limitations],
        }


def realize_design(
    ir: WeaveIR,
    *,
    spec: DesignSpec | None = None,
    lowering: LoweringResult | None = None,
    profile: ProfileLike = None,
    draft_options: DraftOptions | None = None,
    validation_options: ValidationOptions | None = None,
    simulation_options: SimulatorOptions | None = None,
) -> RealizationResult:
    """Run lowering, deterministic validation, draft generation and simulation."""
    effective_lowering = lowering or lower_pattern(ir, spec=spec)
    limitations = list(effective_lowering.limitations)

    try:
        validation = validate_pattern_from_ir(
            effective_lowering.pattern,
            ir,  # type: ignore[arg-type]
            options=validation_options,
        )
    except Exception as error:  # validation boundary: return structured limitation
        limitations.append(
            CapabilityLimitation(
                code=LIMITATION_VALIDATION_FAILED,
                message=f"pattern validation could not run: {error}",
                scope="validation",
                severity="error",
                alternative="Check constraints and pattern bounds, then validate again.",
                details={"error_type": type(error).__name__},
            )
        )
        return RealizationResult(
            lowering=effective_lowering,
            validation=None,
            draft_result=None,
            simulation=None,
            limitations=tuple(limitations),
        )
    if not validation.ok:
        findings = [finding.message for finding in validation.findings]
        limitations.append(
            CapabilityLimitation(
                code=LIMITATION_VALIDATION_FAILED,
                message=(
                    f"lowered pattern failed validation with {len(findings)} finding(s)"
                    + (": " + "; ".join(findings[:3]) if findings else ".")
                ),
                scope="validation",
                severity="error",
                alternative=(
                    "Adjust constraints, repeat, dimensions or motif placement to "
                    "satisfy the validation findings."
                ),
                details={"report_id": validation.report_id},
            )
        )
        return RealizationResult(
            lowering=effective_lowering,
            validation=validation,
            draft_result=None,
            simulation=None,
            limitations=tuple(limitations),
        )

    try:
        draft_result = generate_draft(
            effective_lowering.pattern,
            profile=profile,
            options=draft_options,
            validation_options=validation_options,
        )
    except DraftCapabilityError as error:
        limitations.append(
            CapabilityLimitation(
                code=LIMITATION_DRAFT_CAPABILITY,
                message=error.message,
                scope="draft",
                severity="error",
                alternative=_draft_alternative(error),
                details=error.to_document(),
            )
        )
        return RealizationResult(
            lowering=effective_lowering,
            validation=validation,
            draft_result=None,
            simulation=None,
            limitations=tuple(limitations),
        )
    except DraftError as error:
        alternative = (
            "Check loom profile/options and pattern validity, or simplify "
            "the creative lowering."
        )
        limitations.append(
            CapabilityLimitation(
                code=LIMITATION_DRAFT_FAILED,
                message=error.message,
                scope="draft",
                severity="error",
                alternative=alternative,
                details={"code": error.code.value, "message": error.message},
            )
        )
        return RealizationResult(
            lowering=effective_lowering,
            validation=validation,
            draft_result=None,
            simulation=None,
            limitations=tuple(limitations),
        )

    try:
        simulation = simulate_draft(draft_result.draft, simulation_options)
    except SimulationError as error:
        limitations.append(
            CapabilityLimitation(
                code=LIMITATION_SIMULATION_FAILED,
                message=error.message,
                scope="simulation",
                severity="error",
                alternative="Adjust simulator options or draft realization and simulate again.",
                details=error.to_document(),
            )
        )
        return RealizationResult(
            lowering=effective_lowering,
            validation=validation,
            draft_result=draft_result,
            simulation=None,
            limitations=tuple(limitations),
        )

    if not simulation.ok:
        limitations.append(
            CapabilityLimitation(
                code=LIMITATION_SIMULATION_FAILED,
                message=(
                    "simulation completed without reconstructing the lowered pattern "
                    f"matrix (status={simulation.status.value!r})."
                ),
                scope="simulation",
                severity="error",
                alternative="Inspect the simulation verification report and draft.",
                details={"simulation_id": simulation.simulation_id},
            )
        )

    return RealizationResult(
        lowering=effective_lowering,
        validation=validation,
        draft_result=draft_result,
        simulation=simulation,
        limitations=tuple(limitations),
    )


__all__ = [
    "LIMITATION_DRAFT_CAPABILITY",
    "LIMITATION_DRAFT_FAILED",
    "LIMITATION_SIMULATION_FAILED",
    "LIMITATION_VALIDATION_FAILED",
    "REALIZATION_SCHEMA_VERSION",
    "RealizationResult",
    "realize_design",
]
