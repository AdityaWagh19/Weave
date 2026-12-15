"""Canonical WEAVE domain contracts.

The package owns the conventions that every other module must share: matrix
orientation, float counting, repeat analysis, canonical serialization, artifacts,
diagnostics and registry contracts.
"""

from weave_domain.artifacts import (
    ARTIFACT_SCHEMA_VERSION,
    ArtifactEnvelope,
    ArtifactError,
    ArtifactType,
    DesignBundle,
)
from weave_domain.canonical import (
    CanonicalizationError,
    canonical_bytes,
    canonical_json,
    sha256_hex,
)
from weave_domain.diagnostics import (
    Diagnostic,
    DiagnosticReport,
    ErrorCode,
    Position,
    Severity,
    Span,
    Stage,
    ValidationStatus,
)
from weave_domain.floats import (
    Boundary,
    Direction,
    FloatReport,
    FloatRun,
    FloatStats,
    FloatViolation,
    check_floats,
    measure_floats,
)
from weave_domain.matrix import Matrix, MatrixError
from weave_domain.registry import (
    STRUCTURE_SPECS,
    SUPPORTED_DIRECTIONS,
    SUPPORTED_FACES,
    SUPPORTED_SYMMETRY,
    SUPPORTED_TRANSFORMS,
    Generator,
    LoomProfile,
    Registry,
    StructureSpec,
    Transform,
    Validator,
    structure_spec,
)
from weave_domain.repeat import (
    Repeat,
    RepeatAnalysis,
    RepeatError,
    analyze_repeat,
    fundamental_repeat,
)

__all__ = [
    "ARTIFACT_SCHEMA_VERSION",
    "STRUCTURE_SPECS",
    "SUPPORTED_DIRECTIONS",
    "SUPPORTED_FACES",
    "SUPPORTED_SYMMETRY",
    "SUPPORTED_TRANSFORMS",
    "ArtifactEnvelope",
    "ArtifactError",
    "ArtifactType",
    "Boundary",
    "CanonicalizationError",
    "DesignBundle",
    "Diagnostic",
    "DiagnosticReport",
    "Direction",
    "ErrorCode",
    "FloatReport",
    "FloatRun",
    "FloatStats",
    "FloatViolation",
    "Generator",
    "LoomProfile",
    "Matrix",
    "MatrixError",
    "Position",
    "Registry",
    "Repeat",
    "RepeatAnalysis",
    "RepeatError",
    "Severity",
    "Span",
    "Stage",
    "StructureSpec",
    "Transform",
    "ValidationStatus",
    "Validator",
    "analyze_repeat",
    "canonical_bytes",
    "canonical_json",
    "check_floats",
    "fundamental_repeat",
    "measure_floats",
    "sha256_hex",
    "structure_spec",
]
