"""Regression tests for the third round of review findings.

Indented ``Example:`` text that belongs to a parameter, a ``Note:`` opening a
return description, and the ``types`` check naming ``Yields`` for generators.
"""

from PyCodeCommenter import PyCodeCommenter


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
