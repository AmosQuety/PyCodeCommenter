"""``generate`` must never write a file that no longer parses.

Text copied into a docstring (a condition, a default, a comment, the author's
own words) can hold quotes or backslashes that end the docstring early or form
an invalid escape.
"""

import ast

import pytest

from PyCodeCommenter import PyCodeCommenter


def _generate(code):
    return PyCodeCommenter().from_string(code).get_patched_code()


@pytest.mark.parametrize(
    "code",
    [
        'def f(token):\n    if token == \'"""\':\n        raise ValueError()\n',
        'def f(token) -> bool:\n    return token == \'"""\'\n',
        'def f(token=\'"""\'):\n    pass\n',
        'def f(token=(\'"""\',)):\n    pass\n',
        '# Splits on """ markers.\ndef f():\n    pass\n',
        "# Reads C:\\Users\\name on Windows.\ndef f():\n    pass\n",
        "def f():\n    '''Split on \"\"\" markers.'''\n",
        '# Returns the word "yes"\nclass Word:\n    pass\n',
        "class Word:\n    '''Returns the word \"yes\"'''\n",
        "class Word:\n    ''':ivar a: Says \"yes\"'''\n",
    ],
    ids=[
        "raise condition",
        "boolean return",
        "default value",
        "default expression",
        "comment with a triple quote",
        "comment with a backslash",
        "author docstring with a triple quote",
        "class comment ending in a quote",
        "class docstring ending in a quote",
        "sphinx class docstring ending in a quote",
    ],
)
def test_output_still_parses_and_is_stable(code):
    patched = _generate(code)

    ast.parse(patched)
    assert _generate(patched) == patched


def test_an_author_triple_quote_keeps_its_meaning():
    code = "def f():\n    '''Split on \"\"\" markers.'''\n"

    docstring = ast.get_docstring(ast.parse(_generate(code)).body[0])

    assert docstring.startswith('Split on """ markers.')
