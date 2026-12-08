"""Regression tests for the third round of review findings.

Indented ``Example:`` text that belongs to a parameter, a ``Note:`` opening a
return description, and the ``types`` check naming ``Yields`` for generators.
"""

from PyCodeCommenter import PyCodeCommenter
from PyCodeCommenter.validator import DocstringValidator


def _generate(code):
    return PyCodeCommenter().from_string(code).get_patched_code()


def test_an_indented_example_stays_inside_its_parameter():
    code = (
        "def f(value: int) -> int:\n"
        '    """Measure.\n\n'
        "    Args:\n"
        "        value (int): The measured amount.\n"
        "            Example:\n"
        "                value=3 gives three.\n"
        '    """\n'
        "    return value\n"
    )
    patched = _generate(code)

    assert "\nExample:" not in patched
    assert "    Example:" not in patched.split("Returns:")[1]
    assert "value=3 gives three." in patched.split("Returns:")[0]


def test_a_top_level_example_section_is_still_kept():
    code = (
        "def f(value: int) -> int:\n"
        '    """Measure.\n\n'
        "    Args:\n"
        "        value (int): The amount.\n\n"
        "    Example:\n"
        "        f(3)\n"
        '    """\n'
        "    return value\n"
    )
    assert "    Example:\n        f(3)" in _generate(code)


def test_a_note_opening_a_return_description_is_kept():
    code = (
        "def g(x) -> list:\n"
        '    """Find.\n\n'
        "    Returns:\n"
        "        Note: may be empty when nothing matched.\n"
        '    """\n'
        "    return []\n"
    )
    assert "list: Note: may be empty when nothing matched." in _generate(code)


def test_a_return_type_prefix_is_still_removed():
    code = (
        "def g(x) -> int:\n"
        '    """Find.\n\n'
        "    Returns:\n"
        "        int: the count.\n"
        '    """\n'
        "    return 1\n"
    )
    assert "int: the count." in _generate(code)
    assert "int: int:" not in _generate(code)


def test_the_types_check_asks_a_generator_for_yields_not_returns():
    code = (
        "from collections.abc import Iterator\n\n"
        "def annotated() -> Iterator[int]:\n"
        '    """Yield the sample values."""\n'
        "    yield 2\n"
    )
    report = DocstringValidator(code_string=code).validate_all()
    messages = [i.message for i in report.issues]

    assert not any("no Returns section" in m for m in messages)
    assert sum("no Yields section" in m for m in messages) == 2
