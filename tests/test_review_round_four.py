"""Regression tests for the fourth round of review findings.

A section heading indented differently from its neighbours was read as part of
the entry above it, and the author's text under it was deleted.
"""

import pytest

from PyCodeCommenter import PyCodeCommenter
from PyCodeCommenter.docstring_parser import DocstringParser


def _generate_with_sections(sections):
    code = (
        "def f(value: int) -> int:\n"
        '    """Compute samples.\n\n'
        "    Args:\n"
        "        value (int): The input.\n"
        f"{sections}"
        '    """\n'
        "    return value\n"
    )
    return PyCodeCommenter().from_string(code).get_patched_code()


@pytest.mark.parametrize(
    "sections",
    [
        "     Returns:\n        int: Manual marker.\n",
        "            Returns:\n                int: Manual marker.\n",
        "     Raises:\n        ValueError: Manual marker.\n",
        "     Note:\n        Manual marker.\n",
        "        Note:\n            Manual marker.\n",
    ],
    ids=[
        "returns one space deeper",
        "returns deeper than the entries",
        "raises one space deeper",
        "note one space deeper",
        "note level with the entries",
    ],
)
def test_a_misindented_section_keeps_its_text(sections):
    patched = _generate_with_sections(sections)

    assert "Manual marker." in patched
    assert "value (int): The input.\n" in patched


def test_a_heading_quoted_inside_an_example_does_not_replace_the_real_one():
    docstring = (
        "Compute samples.\n\n"
        "Returns:\n"
        "    int: The real value.\n\n"
        "Example:\n"
        "    Document it like this:\n"
        "        Returns:\n"
        "            int: A sample.\n"
    )
    info = DocstringParser(docstring).get_info()

    assert info["returns"] == "int: The real value."
    assert "int: A sample." in info["extra_sections"][0][1]


@pytest.mark.parametrize(
    "quoted",
    [
        "Example:\n    Returns:\n        int: A sample.\n",
        "Example:\n    >>> f(1)\n    Returns:\n        int: A sample.\n",
        "Example:\n    Args:\n        value: Sample.\n"
        "    Returns:\n        int: A sample.\n",
        "Note:\n    Returns:\n        int: A sample.\n",
    ],
    ids=[
        "heading on the first line",
        "heading level with the text above",
        "two quoted headings",
        "heading on the first line of a note",
    ],
)
def test_a_heading_at_the_body_indent_of_an_example_is_quoted_text(quoted):
    docstring = (
        "Compute samples.\n\n"
        "Args:\n"
        "    value (int): The input.\n"
        "Returns:\n"
        "    int: The real value.\n\n"
        f"{quoted}"
    )
    info = DocstringParser(docstring).get_info()

    assert info["params"]["value"] == "The input."
    assert info["returns"] == "int: The real value."
    assert "int: A sample." in info["extra_sections"][0][1]


def test_a_heading_one_space_past_an_empty_example_is_a_real_section():
    docstring = "Compute samples.\n\nExample:\n Returns:\n    int: The real value.\n"
    info = DocstringParser(docstring).get_info()

    assert info["returns"] == "int: The real value."
