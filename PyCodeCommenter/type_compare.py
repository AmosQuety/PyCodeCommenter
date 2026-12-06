"""Compares a type written in a docstring with a type annotation.

The validator uses this to report a documented type that contradicts the
annotation. It errs toward agreeing: when either side is not a type
expression it understands, the two are treated as matching, so a correct
docstring is never reported for a notation this module does not know.
"""

import ast
from typing import Set

_GENERIC_ALIASES = {
    "List": "list",
    "Dict": "dict",
    "Set": "set",
    "FrozenSet": "frozenset",
    "Tuple": "tuple",
    "Type": "type",
    "any": "Any",
}
_OPTIONAL_SUFFIX = ", optional"


class _UnreadableType(Exception):
    """Raised for a type expression this module does not compare."""


def types_agree(documented: str, annotated: str) -> bool:
    """Says whether a documented type is consistent with an annotation.

    Equivalent spellings agree: ``List[int]`` and ``list[int]``,
    ``Optional[int]`` and ``int | None``, ``typing.List`` and ``list``. A
    documented type without type arguments (``list``) agrees with the
    annotation's container (``list[int]``), and ``Any`` agrees with anything.
    A trailing ``, optional`` in the documented type means the annotation may
    also allow ``None``.

    Args:
        documented (str): The type as written in the docstring.
        annotated (str): The type as written in the annotation.

    Returns:
        bool: ``False`` only when both are understood and they differ.
    """
    documented = documented.strip()
    is_optional = documented.endswith(_OPTIONAL_SUFFIX)
    if is_optional:
        documented = documented[: -len(_OPTIONAL_SUFFIX)].strip()
    try:
        documented_members = _members(_parse(documented))
        annotated_members = _members(_parse(annotated))
    except (_UnreadableType, SyntaxError, ValueError):
        return True
    if is_optional:
        annotated_members = annotated_members - {"None"}
        documented_members = documented_members - {"None"}
    return _members_agree(documented_members, annotated_members)


def _members_agree(documented: Set[str], annotated: Set[str]) -> bool:
    """Compares two sets of union members.

    Args:
        documented (Set[str]): The documented type's union members.
        annotated (Set[str]): The annotation's union members.

    Returns:
        bool: ``True`` if they are equal, either side is ``Any``, or the
            documented type is the bare container of the annotated one.
    """
    if documented == annotated or "Any" in documented or "Any" in annotated:
        return True
    if len(documented) == 1 and len(annotated) == 1:
        (written,), (declared,) = documented, annotated
        return "[" not in written and declared.split("[")[0] == written
    return False


def _parse(text: str) -> ast.expr:
    """Parses a type written as text into an expression node.

    Args:
        text (str): The type text.

    Returns:
        ast.expr: The parsed expression.
    """
    return ast.parse(text.strip(), mode="eval").body


def _members(node: ast.expr) -> Set[str]:
    """Reads the union members of a type expression, as canonical strings.

    ``Optional[X]``, ``Union[X, Y]`` and ``X | Y`` all yield their members
    with nesting flattened, so equivalent spellings give the same set.

    Args:
        node (ast.expr): The type expression.

    Returns:
        Set[str]: The canonical member names.
    """
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        return _members(node.left) | _members(node.right)
    if isinstance(node, ast.Subscript):
        base = _name(node.value)
        if base == "Optional":
            return _members(node.slice) | {"None"}
        if base == "Union":
            return _union_of(node.slice)
    return {_single(node)}


def _union_of(slice_node: ast.expr) -> Set[str]:
    """Reads the members listed inside ``Union[...]``.

    Args:
        slice_node (ast.expr): The subscript's slice.

    Returns:
        Set[str]: The canonical member names.
    """
    arguments = slice_node.elts if isinstance(slice_node, ast.Tuple) else [slice_node]
    members: Set[str] = set()
    for argument in arguments:
        members |= _members(argument)
    return members


def _single(node: ast.expr) -> str:
    """Writes a non-union type expression in canonical form.

    Args:
        node (ast.expr): A name, attribute, ``None``, quoted name, or
            subscripted generic.

    Returns:
        str: The canonical text, e.g. ``dict[str, int]``.

    Raises:
        _UnreadableType: For any other expression (``Literal[...]``,
            ``Callable[[...], ...]``, a tuple, and so on).
    """
    if isinstance(node, (ast.Name, ast.Attribute)):
        return _name(node)
    if isinstance(node, ast.Constant) and node.value is None:
        return "None"
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return " | ".join(sorted(_members(_parse(node.value))))
    if isinstance(node, ast.Subscript):
        return _subscripted(node)
    raise _UnreadableType(ast.dump(node))


def _subscripted(node: ast.Subscript) -> str:
    """Writes a subscripted generic such as ``List[int]`` canonically.

    Args:
        node (ast.Subscript): The subscript expression.

    Returns:
        str: The canonical text, e.g. ``list[int]``.

    Raises:
        _UnreadableType: For ``Literal[...]``, whose arguments are values.
    """
    base = _name(node.value)
    if base == "Literal":
        raise _UnreadableType(base)
    slice_node = node.slice
    arguments = slice_node.elts if isinstance(slice_node, ast.Tuple) else [slice_node]
    inner = ", ".join(" | ".join(sorted(_members(a))) for a in arguments)
    return f"{base}[{inner}]"


def _name(node: ast.expr) -> str:
    """Reads a name or dotted name as its canonical short form.

    The module prefix is dropped (``typing.List`` is ``list``) and the
    ``typing`` aliases of the built-in containers are mapped to them.

    Args:
        node (ast.expr): An ``ast.Name`` or ``ast.Attribute``.

    Returns:
        str: The canonical name.

    Raises:
        _UnreadableType: If *node* is neither.
    """
    if isinstance(node, ast.Name):
        name = node.id
    elif isinstance(node, ast.Attribute):
        name = node.attr
    else:
        raise _UnreadableType(ast.dump(node))
    return _GENERIC_ALIASES.get(name, name)
