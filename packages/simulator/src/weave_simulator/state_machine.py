"""State-machine compatibility surface for the P5 simulator.

The deterministic engine lives in ``weave_simulator.session`` and
``weave_simulator.state``; this module exposes the state-machine names for
callers/tests organized by the P5 package layout.
"""

from __future__ import annotations

from weave_simulator.enums import (
    OPERATION_ORDER,
    ExecutionStatus,
    LoomPhase,
    Operation,
    SimulationStatus,
)
from weave_simulator.errors import (
    SimulationArtifactError,
    SimulationCommandError,
    SimulationConfigError,
    SimulationError,
    SimulationEventError,
    SimulationStateError,
    SimulationVerificationError,
)
from weave_simulator.session import (
    CommandRecord,
    ReconnectBundle,
    SimulationResult,
    SimulationSession,
    create_session,
    simulate,
    simulate_draft,
)
from weave_simulator.state import LoomState

LoomStateMachine = SimulationSession
LoomSimulator = SimulationSession

__all__ = [
    "OPERATION_ORDER",
    "CommandRecord",
    "ExecutionStatus",
    "LoomPhase",
    "LoomSimulator",
    "LoomState",
    "LoomStateMachine",
    "Operation",
    "ReconnectBundle",
    "SimulationArtifactError",
    "SimulationCommandError",
    "SimulationConfigError",
    "SimulationError",
    "SimulationEventError",
    "SimulationResult",
    "SimulationSession",
    "SimulationStateError",
    "SimulationStatus",
    "SimulationVerificationError",
    "create_session",
    "simulate",
    "simulate_draft",
]
