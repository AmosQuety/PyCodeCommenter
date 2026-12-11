"""Rendering docstrings in the style an author already uses.

New docstrings are Google style (``function_doc``). An existing NumPy- or
Sphinx-style docstring is regenerated in its own style, so filling a gap
never converts someone's documentation to a different convention. All
three styles render the same parts (``FunctionDoc``/``ClassDoc``), so
nothing about *what* is documented depends on the style.

In NumPy and Sphinx style, an empty parameter list and a function that
returns nothing get no section at all: neither convention has an
equivalent of Google's ``Args: None.`` / ``Returns: None.``.
"""

from typing import List

try:
    from .function_doc import (
        ClassDoc,
        FunctionDoc,
        needs_closing_period,
        render_class_doc,
        render_function_doc,
    )
except (ImportError, ValueError):
    from function_doc import (
        ClassDoc,
        FunctionDoc,
        needs_closing_period,
        render_class_doc,
        render_function_doc,
    )

GOOGLE = "google"
NUMPY = "numpy"
SPHINX = "sphinx"


def render_function(doc: FunctionDoc, style: str = GOOGLE) -> str:
    """Render a function docstring in the given style.

    NumPy and Sphinx styles omit an empty parameter list and a function that
    returns nothing; any other ``style`` value renders Google style.

    Args:
        doc (FunctionDoc): The parts to render.
        style (str): ``"google"``, ``"numpy"`` or ``"sphinx"``.

    Returns:
        str: The docstring literal, including its triple quotes.
    """
    if style == NUMPY:
        return _assemble(doc.summary.text, _description(doc), _numpy_function(doc))
    if style == SPHINX:
        return _assemble(doc.summary.text, _description(doc), _sphinx_function(doc))
    return render_function_doc(doc)


def render_class(doc: ClassDoc, style: str = GOOGLE) -> str:
    """Render a class docstring in the given style.

    Any ``style`` value other than ``"numpy"`` or ``"sphinx"`` renders Google
    style.

    Args:
        doc (ClassDoc): The parts to render.
        style (str): ``"google"``, ``"numpy"`` or ``"sphinx"``.

    Returns:
        str: The docstring literal, including its triple quotes.
    """
    if style == NUMPY:
        return _assemble(doc.summary, doc.description, _numpy_class(doc))
    if style == SPHINX:
        return _assemble(doc.summary, doc.description, _sphinx_class(doc))
    return render_class_doc(doc)


def _description(doc: FunctionDoc):
    """Get the description paragraph of a function docstring, if it has one.

    Args:
        doc (FunctionDoc): The parts to read.

    Returns:
        Optional[str]: The description text, or ``None`` when absent or empty.
    """
    return doc.description.text if doc.description and doc.description.text else None


def _assemble(summary: str, description, sections: List[str]) -> str:
    """Join summary, optional description and sections into a docstring literal.

    Sections are separated by blank lines. With no sections, the closing quotes
    go on their own line after a description, or after a summary ending in a
    quote, which would otherwise run into them.

    Args:
        summary (str): The one-line summary.
        description (Optional[str]): The description paragraph, if any.
        sections (List[str]): Rendered sections, in order.

    Returns:
        str: The docstring literal, including its triple quotes.
    """
    head = summary if not description else f"{summary}\n\n{description}"
    if not sections:
        needs_own_line = bool(description) or head.endswith('"')
        return f'"""{head}\n"""' if needs_own_line else f'"""{head}"""'
    return f'"""{head}\n\n' + "\n".join(sections) + '"""'


def _sentence(text: str) -> str:
    """End a piece of text with a period unless it already ends a sentence.

    Args:
        text (str): The text to finish.

    Returns:
        str: ``text``, with a period added when ``needs_closing_period``
        says one is missing.
    """
    return text + "." if needs_closing_period(text) else text


# ---------------------------------------------------------------------------
# NumPy
# ---------------------------------------------------------------------------


def _numpy_section(title: str, entries: List[str]) -> str:
    """Format one NumPy section: the title, an underline, then the entries.

    Args:
        title (str): The section name, for example ``"Parameters"``.
        entries (List[str]): The already formatted entries, each ending in a
            newline.

    Returns:
        str: The section text.
    """
    return f"{title}\n{'-' * len(title)}\n" + "".join(entries)


def _numpy_function(doc: FunctionDoc) -> List[str]:
    """Build the NumPy sections (Parameters, Returns or Yields, Raises).

    A section is left out when it has nothing to show. A parameter with a
    default is marked ``optional`` and the default is added to its text.

    Args:
        doc (FunctionDoc): The parts to render.

    Returns:
        List[str]: The sections, in order; empty if there are none.
    """
    sections = []
    if doc.args:
        entries = []
        for arg in doc.args:
            optional = ", optional" if arg.default is not None else ""
            default = f" (default: {arg.default})" if arg.default is not None else ""
            entries.append(
                f"{arg.name} : {arg.display_type}{optional}\n"
                f"    {_sentence(arg.part.text)}{default}\n"
            )
        sections.append(_numpy_section("Parameters", entries))
    if doc.returns is not None and doc.returns.display_type is not None:
        sections.append(
            _numpy_section(
                doc.returns.label,
                [f"{doc.returns.display_type}\n    {doc.returns.part.text}\n"],
            )
        )
    if doc.raises:
        sections.append(
            _numpy_section(
                "Raises", [f"{e.name}\n    {e.part.text}\n" for e in doc.raises]
            )
        )
    return sections


def _numpy_class(doc: ClassDoc) -> List[str]:
    """Build the NumPy Attributes section of a class docstring.

    Args:
        doc (ClassDoc): The parts to render.

    Returns:
        List[str]: A one-item list, or an empty list if the class has no
        documented attributes.
    """
    if not doc.attributes:
        return []
    entries = [
        (f"{a.name} : {a.display_type}\n" if a.display_type else f"{a.name}\n")
        + f"    {a.text}\n"
        for a in doc.attributes
    ]
    return [_numpy_section("Attributes", entries)]


# ---------------------------------------------------------------------------
# Sphinx
# ---------------------------------------------------------------------------


def _sphinx_function(doc: FunctionDoc) -> List[str]:
    """Build the Sphinx field list (param, type, returns, rtype, raises).

    Generators use ``:yields:`` and ``:ytype:`` in place of the return fields.

    Args:
        doc (FunctionDoc): The parts to render.

    Returns:
        List[str]: A one-item list holding the field list, or an empty list
        if there are no fields.
    """
    fields = []
    for arg in doc.args:
        default = f" (default: {arg.default})" if arg.default is not None else ""
        fields.append(f":param {arg.name}: {_sentence(arg.part.text)}{default}\n")
        fields.append(f":type {arg.name}: {arg.display_type}\n")
    returns = doc.returns
    if returns is not None and returns.display_type is not None:
        is_yield = returns.label == "Yields"
        fields.append(f":{'yields' if is_yield else 'returns'}: {returns.part.text}\n")
        fields.append(f":{'ytype' if is_yield else 'rtype'}: {returns.display_type}\n")
    fields += [f":raises {e.name}: {e.part.text}\n" for e in doc.raises]
    return ["".join(fields)] if fields else []


def _sphinx_class(doc: ClassDoc) -> List[str]:
    """Build the Sphinx ``:ivar:`` and ``:vartype:`` fields of a class docstring.

    Args:
        doc (ClassDoc): The parts to render.

    Returns:
        List[str]: A one-item list holding the field list, or an empty list
        if the class has no documented attributes.
    """
    fields = []
    for a in doc.attributes:
        fields.append(f":ivar {a.name}: {a.text}\n")
        if a.display_type:
            fields.append(f":vartype {a.name}: {a.display_type}\n")
    return ["".join(fields)] if fields else []


__all__ = ["GOOGLE", "NUMPY", "SPHINX", "render_function", "render_class"]
