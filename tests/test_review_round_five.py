"""Regression tests for the fifth round of review findings.

``generate`` rewrote some type expressions into ones with another meaning,
and a documented type containing ")" lost the author's description.
"""

import ast

import pytest

from PyCodeCommenter import PyCodeCommenter
from PyCodeCommenter.docstring_parser import DocstringParser


def _generate(code):
    return PyCodeCommenter().from_string(code).get_patched_code()


@pytest.mark.parametrize(
    "annotation",
    [
        "tuple[int, ...]",
        "tuple[()]",
        "Annotated[int, 'unit']",
        "Annotated[int, Field(gt=0)]",
        "Literal['a', 'b']",
        "Literal[1, True, None, -1]",
        "Literal[')', 'x: y']",
        "typing.Literal['a']",
        "Callable[[int, str], bool]",
        "Callable[..., None]",
    ],
)
def test_generate_writes_the_type_as_annotated(annotation):
    code = f"def f(value: {annotation}) -> {annotation}:\n    return value\n"

    parsed = DocstringParser(
        ast.get_docstring(ast.parse(_generate(code)).body[0]) or ""
    )

    assert parsed.param_types["value"] == annotation
    assert parsed.returns.startswith(f"{annotation}: ")


@pytest.mark.parametrize(
    "annotation",
    [
        "tuple[()]",
        "Annotated[int, Field(gt=0)]",
        "Literal[')']",
        "Literal['x: y']",
    ],
)
def test_correct_documentation_is_left_unchanged(annotation):
    code = (
        f"def f(value: {annotation}) -> {annotation}:\n"
        '    """Echo a value.\n\n'
        "    Args:\n"
        f"        value ({annotation}): Author text.\n\n"
        "    Returns:\n"
        f"        {annotation}: Author return text.\n"
        '    """\n'
        "    return value\n"
    )

    assert _generate(code) == code


@pytest.mark.parametrize(
    "annotation",
    ['Literal[\'"""\']', "Literal['\\n']", "Annotated[str, r'\\d+']"],
    ids=["triple quote", "newline escape", "regex metadata"],
)
def test_a_value_unsafe_in_a_docstring_is_elided(annotation):
    code = f"def f(value: {annotation}):\n    pass\n"

    patched = _generate(code)

    docstring = ast.get_docstring(ast.parse(patched).body[0])
    assert "..." in DocstringParser(docstring).param_types["value"]
    assert _generate(patched) == patched
