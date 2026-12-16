from __future__ import annotations

import string

from hypothesis import given, settings
from hypothesis import strategies as st
from weave_dsl import validate_source

_ALPHABET = st.sampled_from(list(string.printable + "{}[]:;,.#\"'\n\t\\"))


@settings(max_examples=80, deadline=None)
@given(st.text(alphabet=_ALPHABET, max_size=240))
def test_parser_never_crashes_on_arbitrary_bounded_input(source: str) -> None:
    result = validate_source(source)
    assert result.program is None or result.program.span.start.offset == 0
    for diagnostic in result.report.diagnostics:
        if diagnostic.span is None:
            continue
        assert diagnostic.span.start.offset >= 0
        assert diagnostic.span.end.offset >= diagnostic.span.start.offset
        assert diagnostic.span.start.line >= 1
        assert diagnostic.span.start.column >= 1


@settings(max_examples=40, deadline=None)
@given(st.text(alphabet=st.characters(blacklist_categories=("Cs",)), max_size=120))
def test_parser_never_crashes_on_unicode_text(source: str) -> None:
    result = validate_source(source)
    assert result.program is None or result.report.status is not None
