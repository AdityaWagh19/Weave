from __future__ import annotations

from weave_drafts import generate_draft, verify_draft
from weave_language import BaselineAdapter, LanguageGateway
from weave_patterns import generate_pattern
from weave_simulator import simulate_draft
from weave_validation import validate_pattern


def test_nl_prompt_to_design_spec_dsl_ir_draft_simulation_vertical_slice() -> None:
    gateway = LanguageGateway()
    adapter = BaselineAdapter()
    prompts = [
        ("A plain weave, 2 by 2.", "plain", "plain"),
        ("A 2/2 twill, 4 by 4, with a step of 1.", "twill", "2/2"),
        ("A 5-end warp satin, move 2.", "satin", "5-end"),
        ("A 2/2 basket weave, 4 by 4.", "basket", "2/2"),
        ("A 2/2 diamond weave, 8x8.", "diamond", "2/2"),
        ("A herringbone 2/2, 8 by 4, block 4.", "herringbone", "2/2"),
    ]
    for prompt, family, variant in prompts:
        language_result = gateway.interpret_and_compile(prompt, adapter)
        assert language_result.ok is True
        assert language_result.design_spec is not None
        assert language_result.design_spec.structure == family
        assert language_result.design_spec.variant == variant
        assert language_result.compile_result is not None
        ir = language_result.compile_result.ir
        assert ir is not None
        assert ir.structure.family == family
        assert ir.structure.variant == variant

        pattern = generate_pattern(ir)
        assert validate_pattern(pattern).status.value == "valid"
        draft_result = generate_draft(pattern)
        assert draft_result.ok is True
        assert verify_draft(draft_result.draft, pattern).status.value == "valid"
        simulation = simulate_draft(draft_result.draft)
        assert simulation.ok is True
        assert simulation.final_matrix == pattern.matrix.to_rows()
        assert simulation.verification.status.value == "valid"


def test_nl_unsupported_or_ambiguous_prompt_never_compiles_or_simulates() -> None:
    gateway = LanguageGateway()
    adapter = BaselineAdapter()
    for prompt in ["Waffle weave.", "Make something nice.", "A twill."]:
        result = gateway.interpret_and_compile(prompt, adapter)
        assert result.ok is False
        assert result.compile_result is None
        assert result.dsl_source is None
        assert result.status in ("clarify", "unsupported")
        assert result.design_spec is not None
        assert result.design_spec.status.value == result.status
