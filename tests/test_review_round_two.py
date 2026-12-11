"""Regression tests for the second round of review findings.

Early exits that change when a raise or a boolean return applies, the item
type of an annotated generator, Sphinx roles and ``Notes:`` sections that
must survive regeneration, and ``None`` outputs treated the same whether
bare or explicit.
"""

import pytest

from PyCodeCommenter import PyCodeCommenter
from PyCodeCommenter.validator import DocstringValidator


def _generate(code):
    return PyCodeCommenter().from_string(code).get_patched_code()


def _warnings(code):
    report = DocstringValidator(code_string=code).validate_all()
    return [i.message for i in report.issues if i.category == "returns"]


def test_raise_after_an_early_return_keeps_the_marker():
    code = (
        "def process(skip, flag):\n"
        "    if skip:\n"
        "        return\n"
        "    if flag:\n"
        "        raise ValueError()\n"
    )
    assert "If `flag`" not in _generate(code)


def test_raise_with_no_early_return_still_states_its_condition():
    code = "def process(flag):\n    if flag:\n        raise ValueError()\n"
    assert "ValueError: If `flag`." in _generate(code)


def test_raise_after_an_earlier_guard_raise_still_states_its_condition():
    code = (
        "def check(a, b):\n"
        "    if a:\n"
        "        raise TypeError()\n"
        "    if b:\n"
        "        raise ValueError()\n"
    )
    generated = _generate(code)
    assert "TypeError: If `a`." in generated
    assert "ValueError: If `b`." in generated


def test_raise_in_an_except_clause_ignores_a_raise_in_the_try_body():
    code = (
        "def load(path):\n"
        "    try:\n"
        "        raise OSError()\n"
        "    except OSError:\n"
        "        raise ValueError()\n"
    )
    assert "ValueError: If `OSError` occurs." in _generate(code)


def test_return_in_the_other_branch_does_not_hide_the_condition():
    code = (
        "def process(flag):\n"
        "    if flag:\n"
        "        return 1\n"
        "    else:\n"
        "        raise ValueError()\n"
    )
    assert "ValueError: If `flag` is false." in _generate(code)


def test_boolean_return_after_an_early_bare_return_keeps_the_marker():
    code = (
        "def is_big(skip, n) -> bool:\n"
        "    if skip:\n"
        "        return\n"
        "    return n > 10\n"
    )
    assert "True if `n > 10`" not in _generate(code)


def test_boolean_return_with_one_path_still_states_the_expression():
    code = "def is_big(n) -> bool:\n    return n > 10\n"
    assert "True if `n > 10`, otherwise False." in _generate(code)


@pytest.mark.parametrize(
    "annotation",
    [
        "Iterator[int]",
        "Iterable[int]",
        "Generator[int, None, None]",
        "typing.Iterator[int]",
    ],
)
def test_generator_yields_the_item_type_not_the_iterator(annotation):
    code = (
        "import typing\n"
        "from typing import Generator, Iterable, Iterator\n\n"
        f"def count(n: int) -> {annotation}:\n"
        "    yield n\n"
    )
    assert "Yields:\n        int:" in _generate(code)


def test_async_generator_yields_the_item_type():
    code = (
        "from typing import AsyncIterator\n\n"
        "async def count(n: int) -> AsyncIterator[int]:\n"
        "    yield n\n"
    )
    assert "Yields:\n        int:" in _generate(code)


def test_sphinx_role_opening_a_return_description_is_kept():
    code = (
        "def render(x):\n"
        '    """Render.\n\n'
        "    Args:\n"
        "        x: The value.\n\n"
        "    Returns:\n"
        "        :class:`str` text of the value.\n"
        '    """\n'
        "    return str(x)\n"
    )
    once = _generate(code)
    assert "str: :class:`str` text of the value." in once

    twice = _generate(once)
    assert twice == once


@pytest.mark.parametrize("header", ["Notes", "Note", "Example", "Examples"])
def test_section_after_args_is_kept_and_not_merged_into_a_parameter(header):
    code = (
        "def f(a, b):\n"
        '    """Do it.\n\n'
        "    Args:\n"
        "        a: First.\n"
        "        b: Second.\n\n"
        f"    {header}:\n"
        "        Some text here.\n"
        '    """\n'
        "    return a + b\n"
    )
    generated = _generate(code)

    assert "b (Any): Second.\n" in generated
    assert f"\n    {header}:\n        Some text here.\n" in generated
    assert _generate(generated) == generated


@pytest.mark.parametrize("statement", ["yield", "yield None"])
def test_bare_and_explicit_none_yields_are_treated_alike(statement):
    code = f'def gen():\n    """Gen."""\n    {statement}\n'
    assert _warnings(code) == []
    assert "Yields:\n        None." in _generate(code.replace('    """Gen."""\n', ""))


@pytest.mark.parametrize("statement", ["return", "return None"])
def test_bare_and_explicit_none_returns_are_treated_alike(statement):
    code = (
        "def f(x):\n"
        '    """Do it.\n\n'
        "    Args:\n"
        "        x: Value.\n"
        '    """\n'
        "    if x:\n"
        f"        {statement}\n"
        "    print(x)\n"
    )
    assert _warnings(code) == []
    assert "Returns:\n        None." in _generate(
        code.replace('    """Do it.\n\n    Args:\n        x: Value.\n    """\n', "")
    )


def test_a_generator_missing_its_section_is_told_to_add_yields():
    code = 'def gen():\n    """Gen."""\n    yield 1\n'
    assert _warnings(code) == [
        "Function yields a value but has no Yields section in docstring"
    ]
