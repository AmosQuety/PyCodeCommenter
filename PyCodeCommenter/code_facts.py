"""Plain-English statements read directly off a function's code.

Everything here states something the source itself says -- the condition
guarding a ``raise``, the expression a boolean function returns -- and
returns ``None`` whenever the statement would not be exact. ``None`` means
"leave the guess marker in place"; it is never a reason to fall back to a
looser phrasing. See ``inference.GUESS_MARKER`` for why a marked gap is
preferred over plausible-sounding text.
"""

import ast
import builtins
import re
from typing import Dict, List, Optional, Sequence, cast

try:
    from .param_utils import FunctionNode, walk_own_scope
except (ImportError, ValueError):
    from param_utils import FunctionNode, walk_own_scope

# Longer conditions stop reading as a sentence and start reading as code
# pasted into prose; those keep the marker for a human to summarise.
MAX_CONDITION_LENGTH = 60


def raise_sites(func_node: FunctionNode) -> Dict[str, List[ast.Raise]]:
    """Group the function's own ``raise`` statements by exception class.

    ``raise SomeError(...)`` names its class at the raise site. So does a
    bare ``raise SomeError``, but only when the name is recognisably a
    class (see :func:`_names_exception_class`), since ``raise err`` raises
    an already-constructed instance whose class would need data-flow
    analysis. A bare re-raise (``raise``) is skipped.

    Args:
        func_node (FunctionNode): The function to inspect.

    Returns:
        Dict[str, List[ast.Raise]]: Raise statements by short class name
        (``errors.ConfigError`` becomes ``ConfigError``), in source order.
    """
    raises = [
        node
        for node in walk_own_scope(func_node)
        if isinstance(node, ast.Raise) and node.exc is not None
    ]
    sites: Dict[str, List[ast.Raise]] = {}
    for node in sorted(raises, key=lambda n: (n.lineno, n.col_offset)):
        name = raised_class_name(cast(ast.expr, node.exc))
        if name is not None:
            sites.setdefault(name, []).append(node)
    return sites


# CapWords ending the way exception classes are conventionally named.
_EXCEPTION_CLASS_NAME = re.compile(r"^[A-Z]\w*(Error|Exception|Warning)$")


def raised_class_name(exc: ast.expr) -> Optional[str]:
    """Get the exception class a ``raise`` names.

    Args:
        exc (ast.expr): The expression after ``raise``.

    Returns:
        Optional[str]: The short class name, or ``None`` if it can't be read
        off the raise site.
    """
    if isinstance(exc, ast.Call):
        return _short_name(exc.func)
    name = _short_name(exc)
    return name if name is not None and _names_exception_class(name) else None


def _names_exception_class(name: str) -> bool:
    """Say whether a bare name is an exception class rather than an instance.

    It is when it is a built-in exception, or is named like one
    (``ConfigError``).

    Args:
        name (str): The name.

    Returns:
        bool: ``True`` if the name is taken to be an exception class.
    """
    builtin = getattr(builtins, name, None)
    if isinstance(builtin, type) and issubclass(builtin, BaseException):
        return True
    return bool(_EXCEPTION_CLASS_NAME.match(name))


def describe_raise_condition(
    func_node: FunctionNode, raise_nodes: List[ast.Raise]
) -> Optional[str]:
    """State when an exception is raised, if every raise site says so exactly.

    A site's condition is exact only when its check sits directly in the
    function body: an ``if`` (not an ``elif``), an ``except`` clause, or an
    unconditional ``raise`` in a function with no ``return``. Anything
    nested deeper depends on outer conditions or loop variables that one
    clause can't capture, and so does a raise that an earlier ``return`` may
    pre-empt (``if skip: return`` above ``if flag: raise ...`` raises when
    ``flag`` and not ``skip``).

    Args:
        func_node (FunctionNode): The function the raise statements belong to.
        raise_nodes (List[ast.Raise]): Every site raising one exception class.

    Returns:
        Optional[str]: A sentence such as ``"If `x < 0`."``, or ``None`` if
        any site's condition isn't exact: stating only the known ones would
        read as the complete list.
    """
    parents = _parent_map(func_node)
    conditions = [_site_condition(func_node, node, parents) for node in raise_nodes]
    known = [c for c in conditions if c is not None]
    if not conditions or len(known) != len(conditions):
        return None
    unique = list(dict.fromkeys(known))
    if len(unique) > 1 and "Always" in unique:
        return None
    first, *rest = unique
    return ", or ".join([first] + [c[0].lower() + c[1:] for c in rest]) + "."


def describe_bool_return(func_node: FunctionNode) -> Optional[str]:
    """State what a boolean function's single return expression tests.

    The caller is responsible for having established that the function
    returns ``bool``; this only phrases the one expression it returns.

    Args:
        func_node (FunctionNode): A function whose return type is ``bool``.

    Returns:
        Optional[str]: ``"True if `expr`, otherwise False."``, or ``None``
        when there is more than one ``return`` (a bare one included, since
        no single expression then describes the result) or the expression is
        a bare literal.
    """
    # Every return counts, a bare one included: it hands back None, so a
    # single expression no longer describes everything the function returns.
    returns = [
        node for node in walk_own_scope(func_node) if isinstance(node, ast.Return)
    ]
    if (
        len(returns) != 1
        or returns[0].value is None
        or isinstance(returns[0].value, ast.Constant)
    ):
        return None
    returned = _without_bool_wrapper(returns[0].value)
    if isinstance(returned, ast.Constant):
        return None
    expression = _short_source(returned)
    if expression is None:
        return None
    return f"True if `{expression}`, otherwise False."


def _without_bool_wrapper(expression: ast.expr) -> ast.expr:
    """Remove a ``bool(...)`` call around an expression.

    ``bool(x)`` says the same as ``x`` here ("True if x"), so the wrapper is
    not repeated in the description.

    Args:
        expression (ast.expr): The returned expression.

    Returns:
        ast.expr: The wrapped argument for a one-argument ``bool(x)`` call,
        otherwise ``expression`` itself.
    """
    if (
        isinstance(expression, ast.Call)
        and isinstance(expression.func, ast.Name)
        and expression.func.id == "bool"
        and len(expression.args) == 1
        and not expression.keywords
    ):
        return expression.args[0]
    return expression


def _site_condition(
    func_node: FunctionNode, raise_node: ast.Raise, parents: Dict[ast.AST, ast.AST]
) -> Optional[str]:
    """Find the exact condition for one raise site, without a trailing period.

    Args:
        func_node (FunctionNode): The function containing the raise.
        raise_node (ast.Raise): The raise statement.
        parents (Dict[ast.AST, ast.AST]): Each node's parent, from
            :func:`_parent_map`.

    Returns:
        Optional[str]: ``"Always"``, ``"If `test`"``, ``"If `test` is
        false"`` or ``"If `Error` occurs"``; ``None`` when the condition
        isn't exact.
    """
    parent = parents.get(raise_node)

    if parent is func_node:
        # An earlier `return` means reaching this line is itself conditional.
        has_return = any(isinstance(n, ast.Return) for n in walk_own_scope(func_node))
        return None if has_return else "Always"

    # Membership of func_node.body excludes `elif`, whose If node lives in
    # the previous branch's orelse and inherits its negated condition.
    if isinstance(parent, ast.If) and parent in func_node.body:
        test = _short_source(parent.test)
        in_body = raise_node in parent.body
        other_branch = [] if in_body else parent.body
        if test is None or _returns_before(func_node, raise_node, other_branch):
            return None
        return f"If `{test}`" if in_body else f"If `{test}` is false"

    if isinstance(parent, ast.ExceptHandler) and parents.get(parent) in func_node.body:
        caught = _caught_names(parent.type)
        if caught is None:
            return None
        attempt = cast(ast.Try, parents[parent])
        not_this_path = attempt.body + [h for h in attempt.handlers if h is not parent]
        if _returns_before(func_node, raise_node, not_this_path):
            return None
        return "If " + " or ".join(f"`{name}`" for name in caught) + " occurs"

    return None


def _returns_before(
    func_node: FunctionNode, raise_node: ast.Raise, ignored: Sequence[ast.AST]
) -> bool:
    """Say whether a ``return`` can end the function before a raise is reached.

    The raise then happens only if that earlier ``return`` was not taken, so
    the condition guarding the raise alone would be wrong. Statements in
    ``ignored`` are the paths that never lead to the raise (the other branch
    of an ``if``, the ``try`` body in front of an ``except`` clause).

    An earlier ``raise`` is deliberately not counted: a leading guard such as
    ``if a: raise X`` above ``if b: raise Y`` is the usual way to validate
    input, and "If `b`" is how that reads in a docstring.

    Args:
        func_node (FunctionNode): The function containing the raise.
        raise_node (ast.Raise): The raise statement.
        ignored (Sequence[ast.AST]): Nodes whose ``return`` does not matter.

    Returns:
        bool: ``True`` if a ``return`` precedes the raise on a path that can
        reach it.
    """
    skipped = {node for stmt in ignored for node in ast.walk(stmt)}
    return any(
        isinstance(node, ast.Return)
        and node.lineno < raise_node.lineno
        and node not in skipped
        for node in walk_own_scope(func_node)
    )


def _caught_names(type_node: Optional[ast.expr]) -> Optional[List[str]]:
    """List the exception names an ``except`` clause catches.

    Args:
        type_node (Optional[ast.expr]): The clause's exception expression.

    Returns:
        Optional[List[str]]: The short names, or ``None`` for a bare
        ``except:`` or a computed expression.
    """
    if type_node is None:
        return None
    nodes = type_node.elts if isinstance(type_node, ast.Tuple) else [type_node]
    names = [_short_name(node) for node in nodes]
    known = [name for name in names if name is not None]
    return None if len(known) != len(names) else known


def _short_name(node: ast.expr) -> Optional[str]:
    """Read the short name of a name or attribute expression.

    ``ValueError`` gives ``ValueError`` and ``errors.ConfigError`` gives
    ``ConfigError``.

    Args:
        node (ast.expr): The expression.

    Returns:
        Optional[str]: The name, or ``None`` for anything else.
    """
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _short_source(node: ast.expr) -> Optional[str]:
    """Get an expression's source, if it fits in one readable inline span.

    Colons and backticks are refused: a colon would be misread as a
    "type: description" separator when the docstring is parsed back on the
    next run, and a backtick would end the inline code span early. A triple
    quote would end the docstring itself.

    Args:
        node (ast.expr): The expression.

    Returns:
        Optional[str]: The source text, or ``None`` if it is too long
        (``MAX_CONDITION_LENGTH``) or holds a colon, backtick, newline or
        triple quote.
    """
    text = ast.unparse(node)
    if len(text) > MAX_CONDITION_LENGTH or any(c in text for c in ":`\n"):
        return None
    if '"""' in text:
        return None
    return text


def _parent_map(func_node: FunctionNode) -> Dict[ast.AST, ast.AST]:
    """Map each node in the function's own scope to its parent node.

    Args:
        func_node (FunctionNode): The function.

    Returns:
        Dict[ast.AST, ast.AST]: Each child node and the node holding it.
    """
    parents: Dict[ast.AST, ast.AST] = {}
    for node in [func_node, *walk_own_scope(func_node)]:
        for child in ast.iter_child_nodes(node):
            parents[child] = node
    return parents
