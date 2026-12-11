"""The validator and the generator must agree on the same code.

Regression tests for three disagreements found in review: a static method's
``self`` parameter, documented types that contradict annotations, and an
exception raised through a module attribute (``errors.ConfigError``).
"""

import pytest

from PyCodeCommenter import PyCodeCommenter
from PyCodeCommenter.type_compare import types_agree
from PyCodeCommenter.validator import DocstringValidator

STATIC_SELF = '''\
class Scaler:
    """Scales values."""

    @staticmethod
    def scale(self: int) -> int:
        """Double the value.

        Args:
            self (int): The value to double.

        Returns:
            int: The doubled value.
        """
        return self * 2
'''

WRONG_TYPES = '''\
def wrong(value: int) -> int:
    """Return the value.

    Args:
        value (str): The value.

    Returns:
        str: The value.
    """
    return value
'''


def _messages(code):
    return [
        i.message for i in DocstringValidator(code_string=code).validate_all().issues
    ]


def test_static_method_keeps_a_parameter_named_self():
    assert not any("self" in m for m in _messages(STATIC_SELF))

    patched = PyCodeCommenter().from_string(STATIC_SELF).get_patched_code()
    assert "self (int): The value to double." in patched


def test_instance_method_still_drops_self():
    code = STATIC_SELF.replace("    @staticmethod\n", "").replace(
        "scale(self: int)", "scale(self)"
    )
    code = code.replace("            self (int): The value to double.\n", "")
    assert not any("self" in m for m in _messages(code))


def test_documented_type_contradicting_the_hint_is_reported():
    messages = _messages(WRONG_TYPES)

    assert any(
        "'value' is documented as 'str' but annotated 'int'" in m for m in messages
    )
    assert any(
        "Return value is documented as 'str' but annotated 'int'" in m for m in messages
    )


@pytest.mark.parametrize(
    "documented, annotated",
    [
        ("int", "int"),
        ("List[int]", "list[int]"),
        ("list", "List[int]"),
        ("Optional[int]", "int | None"),
        ("Union[int, str]", "str | int"),
        ("typing.Dict[str, int]", "dict[str, int]"),
        ("int, optional", "Optional[int]"),
        ("Any", "int"),
        ("a custom thing", "int"),
        ("Literal['a']", "str"),
    ],
)
def test_equivalent_or_unreadable_types_agree(documented, annotated):
    assert types_agree(documented, annotated)


@pytest.mark.parametrize(
    "documented, annotated",
    [("str", "int"), ("list[int]", "list[str]"), ("int", "int | None")],
)
def test_different_types_disagree(documented, annotated):
    assert not types_agree(documented, annotated)


@pytest.mark.parametrize("raise_expression", ["ConfigError", "errors.ConfigError"])
def test_validator_sees_bare_and_qualified_exceptions(raise_expression):
    code = f'''\
def load(path):
    """Load the configuration.

    Args:
        path (str): Where to read from.
    """
    raise {raise_expression}("bad")
'''
    assert any("ConfigError" in m for m in _messages(code))

    generated = PyCodeCommenter().from_string(code).get_patched_code()
    assert "ConfigError:" in generated


@pytest.mark.parametrize(
    "statement, expects_warning",
    [
        ("raise err", False),
        ("raise", False),
        ("raise ValueError", True),
        ("raise ValueError('bad')", True),
    ],
)
def test_validator_asks_only_for_raises_the_generator_can_document(
    statement, expects_warning
):
    code = f'''\
def load(path):
    """Load the configuration.

    Args:
        path (str): Where to read from.
    """
    err = ValueError("built earlier")
    {statement}
'''
    warned = any("has no Raises section" in m for m in _messages(code))
    assert warned is expects_warning
