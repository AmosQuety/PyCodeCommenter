"""
Docstring validation module for PyCodeCommenter.

This module provides comprehensive validation of Python docstrings against actual
code signatures. It checks for signature mismatches, type consistency, exception
documentation, return documentation, format compliance, and content quality.

Classes:
    Severity: Enum for issue severity levels (ERROR, WARNING, INFO)
    ValidationIssue: Represents a single documentation issue
    ValidationStats: Statistics from validation run
    ValidationReport: Container for validation results with reporting capabilities
    DocstringValidator: Main validator class for checking documentation quality
"""

import ast
import builtins
import logging
import re
import typing
from dataclasses import dataclass
from enum import Enum
from typing import Any, List, Optional, Union

try:
    from .code_facts import raised_class_name
    from .docstring_parser import DocstringParser
    from .inference import AI_DRAFT_MARKER
    from .param_utils import (
        get_documented_parameters,
        hands_back_value,
        walk_own_scope,
    )
    from .type_compare import types_agree
except (ImportError, ValueError):
    from code_facts import raised_class_name
    from docstring_parser import DocstringParser
    from inference import AI_DRAFT_MARKER
    from param_utils import (
        get_documented_parameters,
        hands_back_value,
        walk_own_scope,
    )
    from type_compare import types_agree

logger = logging.getLogger(__name__)


def _get_decorators(func_node: Any) -> set:
    """Return the set of simple decorator names on an AST function node.

    Handles both plain decorators (``@property``) and attribute decorators
    (``@name.setter``, ``@name.deleter``).

    Args:
        func_node (Any): An ast.FunctionDef or ast.AsyncFunctionDef node.

    Returns:
        set: Set of decorator name strings found on the node.
    """
    names = set()
    for d in func_node.decorator_list:
        if isinstance(d, ast.Name):
            names.add(d.id)
        elif isinstance(d, ast.Attribute):
            # e.g. @myprop.setter → attr is "setter"
            names.add(d.attr)
    return names


_TYPE_TEXT = re.compile(r"^[\w.]+(\[.*\])?(\s*\|\s*[\w.]+(\[.*\])?)*$")


def _documented_return_type(returns: str) -> Optional[str]:
    """Read the type written before the colon of a ``Returns:`` entry.

    Only text that is plainly a type counts (a built-in, a ``typing`` name, a
    subscripted or ``|`` type), so descriptive text such as ``Success: if ok``
    is not mistaken for one.

    Args:
        returns (str): The parsed Returns text, e.g. ``int: The count.``.

    Returns:
        Optional[str]: The type text, or ``None`` if the entry names no type.
    """
    if ":" not in returns:
        return None
    prefix = returns.split(":", 1)[0].strip()
    if not _TYPE_TEXT.match(prefix):
        return None
    if "[" in prefix or "|" in prefix or prefix == "None":
        return prefix
    if isinstance(getattr(builtins, prefix, None), type):
        return prefix
    return prefix if prefix[0].isupper() and hasattr(typing, prefix) else None


def _has_raises_section(docstring: str) -> bool:
    """Return True if *docstring* contains any recognised Raises section.

    Recognised patterns:

    * ``Raises:`` — Google style (already worked before)
    * ``Raises\\n`` / ``Raises\\r\\n`` — bare header variant
    * ``:raises `` — Sphinx style (trailing space avoids false matches
      on substrings like ``:raisesome``)

    Args:
        docstring (str): The raw docstring text to inspect.

    Returns:
        bool: True if a Raises section is present in any recognised style.
    """
    return bool(
        re.search(r"Raises:", docstring)
        or re.search(r"Raises\r?\n", docstring)
        or re.search(r":raises ", docstring)
    )


class Severity(Enum):
    """How serious a validation finding is.

    Attributes:
        ERROR: Must fix (missing required documentation).
        WARNING: Should fix (inconsistencies).
        INFO: Nice to have (style issues).
    """

    ERROR = "error"  # Must fix (missing required docs)
    WARNING = "warning"  # Should fix (inconsistencies)
    INFO = "info"  # Nice to have (style issues)


@dataclass
class ValidationIssue:
    """One documentation issue found in the code.

    Attributes:
        severity (Severity): How serious it is.
        category (str): The check that found it: ``"signature"``,
            ``"types"``, ``"exceptions"``, ``"returns"``, ``"format"``,
            ``"quality"`` or ``"ai_draft"``.
        location (str): Where it is, as ``"file.py:line:function_name"``.
        message (str): What is wrong.
        suggestion (Optional[str]): How to fix it.
    """

    severity: Severity
    category: str  # "signature", "types", "exceptions", "format", "quality"
    location: str  # "file.py:line:function_name"
    message: str
    suggestion: Optional[str] = None  # How to fix it

    def __str__(self):
        """Format the issue as one line, for example ``[ERROR] file.py:3:f: message``.

        Returns:
            str: The severity, location and message.
        """
        return f"[{self.severity.value.upper()}] {self.location}: {self.message}"


@dataclass
class ValidationStats:
    """Statistics from one validation run.

    Attributes:
        total_functions (int): Functions and methods checked.
        total_classes (int): Classes checked.
        documented_functions (int): Functions with a docstring.
        documented_classes (int): Classes with a docstring.
        total_issues (int): All issues found.
        errors (int): Issues of severity ``ERROR``.
        warnings (int): Issues of severity ``WARNING``.
        info (int): Issues of severity ``INFO``.
    """

    total_functions: int = 0
    total_classes: int = 0
    documented_functions: int = 0
    documented_classes: int = 0
    total_issues: int = 0
    errors: int = 0
    warnings: int = 0
    info: int = 0

    @property
    def infos(self) -> int:
        """Get ``info``; a deprecated alias kept for backward compatibility.

        Returns:
            int: The number of ``INFO`` issues.
        """
        return self.info

    @infos.setter
    def infos(self, value: int) -> None:
        """Set ``info``; the deprecated alias's setter.

        Args:
            value (int): The new number of ``INFO`` issues.
        """
        self.info = value

    @property
    def coverage_percentage(self) -> float:
        """Get the share of functions and classes that have a docstring.

        Returns:
            float: A percentage from 0 to 100; 0.0 if there are none.
        """
        total = self.total_functions + self.total_classes
        documented = self.documented_functions + self.documented_classes
        return (documented / total * 100) if total > 0 else 0.0


class ValidationReport:
    """Container for validation results, with reporting.

    Attributes:
        issues (List[ValidationIssue]): Every issue found, in the order found.
        stats (ValidationStats): The counts.
        file_path (Optional[str]): The file that was validated.
    """

    def __init__(self):
        """Start an empty report."""
        self.issues: List[ValidationIssue] = []
        self.stats = ValidationStats()
        self.file_path: Optional[str] = None

    def add_issue(self, issue: ValidationIssue):
        """Add an issue and update the counts.

        Args:
            issue (ValidationIssue): The issue to record.
        """
        self.issues.append(issue)
        self.stats.total_issues += 1
        if issue.severity == Severity.ERROR:
            self.stats.errors += 1
        elif issue.severity == Severity.WARNING:
            self.stats.warnings += 1
        else:
            self.stats.info += 1

    def count_placeholders(self) -> int:
        """Count the docstrings that hold placeholder text.

        That means a leftover note such as a to-do or fix-me, including this
        tool's own gap marker.

        Returns:
            int: The number of placeholder issues.
        """
        return sum(
            issue.category == "quality" and issue.message.startswith("Placeholder text")
            for issue in self.issues
        )

    def count_ai_drafts(self) -> int:
        """Count the docstrings that still hold unreviewed AI-drafted lines.

        Returns:
            int: The number of ``ai_draft`` issues.
        """
        return sum(issue.category == "ai_draft" for issue in self.issues)

    def print_summary(self):
        """Print a human-readable summary to the console."""
        print("\n" + "=" * 60)
        print("VALIDATION REPORT")
        print("=" * 60)
        print(f"File: {self.file_path or 'N/A'}")
        print(f"Coverage: {self.stats.coverage_percentage:.1f}%")
        print(f"Total Issues: {self.stats.total_issues}")
        print(f"  - Errors: {self.stats.errors}")
        print(f"  - Warnings: {self.stats.warnings}")
        print(f"  - Info: {self.stats.info}")

        if self.issues:
            print("\nISSUES:")
            for issue in self.issues:
                print(f"\n{issue}")
                if issue.suggestion:
                    print(f"  → Suggestion: {issue.suggestion}")

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON export.

        The returned shape is:

        .. code-block:: json

            {
              "file": "<path>",
              "stats": {
                "total": 0,
                "errors": 0,
                "warnings": 0,
                "info": 0,
                "coverage_percentage": 0.0
              },
              "issues": [
                {
                  "line": 0,
                  "severity": "ERROR|WARNING|INFO",
                  "check": "<category>",
                  "message": "<message>"
                }
              ]
            }

        Returns:
            dict: Spec-compliant dictionary representation of this report.
        """

        def _parse_line(location: str) -> int:
            """Extract the line number from a ``file:line:func`` location string.

            Args:
                location (str): The issue's location.

            Returns:
                int: The line number, or 0 if the location has none.
            """
            parts = location.split(":")
            # location format: "<file>:<line>:<func>"
            # The file part may contain a drive letter on Windows (e.g. C:),
            # so iterate from the end to find the first numeric part.
            for part in reversed(parts):
                if part.isdigit():
                    return int(part)
            return 0

        return {
            "file": self.file_path,
            "stats": {
                "total": self.stats.total_issues,
                "errors": self.stats.errors,
                "warnings": self.stats.warnings,
                "info": self.stats.info,
                "coverage_percentage": round(self.stats.coverage_percentage, 2),
            },
            "issues": [
                {
                    "line": _parse_line(issue.location),
                    "severity": issue.severity.value.upper(),
                    "check": issue.category,
                    "message": issue.message,
                }
                for issue in self.issues
            ],
        }

    def to_markdown(self) -> str:
        """Generate a Markdown report.

        Returns:
            str: A summary followed by one section per issue.
        """
        md = "# Validation Report\n\n"
        md += f"**File:** {self.file_path or 'N/A'}\n\n"
        md += "## Summary\n\n"
        md += f"- **Coverage:** {self.stats.coverage_percentage:.1f}%\n"
        md += f"- **Total Issues:** {self.stats.total_issues}\n"
        md += f"  - Errors: {self.stats.errors}\n"
        md += f"  - Warnings: {self.stats.warnings}\n"
        md += f"  - Info: {self.stats.info}\n\n"

        if self.issues:
            md += "## Issues\n\n"
            for issue in self.issues:
                md += f"### {issue.severity.value.upper()}: {issue.message}\n\n"
                md += f"- **Location:** `{issue.location}`\n"
                md += f"- **Category:** {issue.category}\n"
                if issue.suggestion:
                    md += f"- **Suggestion:** {issue.suggestion}\n"
                md += "\n"

        return md


# Placeholder markers. The uppercase ones must be whole words, so prose such
# as "a hackathon" does not match; "Description of" only counts when a line
# starts with it, so "a description of the report" does not.
_PLACEHOLDER_PATTERNS = {
    "TODO": re.compile(r"\bTODO\b"),
    "FIXME": re.compile(r"\bFIXME\b"),
    "XXX": re.compile(r"\bXXX\b"),
    "HACK": re.compile(r"\bHACK\b"),
    "Description of": re.compile(r"^\s*Description of\b", re.MULTILINE),
    "TBD": re.compile(r"\bTBD\b"),
    "To be determined": re.compile(r"\bto be determined\b", re.IGNORECASE),
}


def _is_abstract_stub(func_node: Union[ast.FunctionDef, ast.AsyncFunctionDef]) -> bool:
    """Say whether a function only declares a contract for subclasses to fill in.

    Its body is (after any docstring) just ``raise NotImplementedError`` or
    ``...``. Such a function legitimately documents a Returns section for
    the implementations, although it returns nothing itself.

    Args:
        func_node (Union[ast.FunctionDef, ast.AsyncFunctionDef]): The function.

    Returns:
        bool: ``True`` for an abstract stub.
    """
    body = func_node.body
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        body = body[1:]
    if len(body) != 1:
        return False
    statement = body[0]
    if isinstance(statement, ast.Raise) and statement.exc is not None:
        raised = statement.exc
        if isinstance(raised, ast.Call):
            raised = raised.func
        return isinstance(raised, ast.Name) and raised.id == "NotImplementedError"
    return (
        isinstance(statement, ast.Expr)
        and isinstance(statement.value, ast.Constant)
        and statement.value.value is Ellipsis
    )


class DocstringValidator:
    """Main validator class for checking documentation quality.

    Attributes:
        code (Optional[str]): The source being validated.
        file_path (Optional[str]): The file it was read from, if any.
        parsed_code (Optional[ast.Module]): The parsed tree, or ``None`` if the
            source could not be read or parsed.
    """

    def __init__(
        self, code_string: Optional[str] = None, file_path: Optional[str] = None
    ):
        """
        Initializes the validator.

        Args:
            code_string (Optional[str]): The code to validate as a string.
            file_path (Optional[str]): The path to the file to validate.
        """
        self.code = code_string
        self.file_path = file_path
        self.parsed_code = None

        try:
            if code_string:
                self.parsed_code = ast.parse(code_string)
            elif file_path:
                with open(file_path, "r", encoding="utf-8") as f:
                    self.code = f.read()
                self.parsed_code = ast.parse(self.code)
        except (FileNotFoundError, IOError) as e:
            logger.error(f"Error reading file {file_path}: {e}")
        except SyntaxError as e:
            logger.error(f"Syntax error in code: {e}")

    def validate_all(self) -> ValidationReport:
        """Run all validation checks and return a comprehensive report.

        Returns:
            ValidationReport: The issues found and the counts. Empty if the code
            could not be read or parsed.
        """
        report = ValidationReport()
        report.file_path = self.file_path

        if not self.parsed_code:
            return report

        # Traverse AST and validate each function/class
        for node in ast.walk(self.parsed_code):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self._validate_function(node, report)
                report.stats.total_functions += 1
            elif isinstance(node, ast.ClassDef):
                self._validate_class(node, report)
                report.stats.total_classes += 1

        return report

    def _validate_function(
        self,
        func_node: Union[ast.FunctionDef, ast.AsyncFunctionDef],
        report: ValidationReport,
    ) -> None:
        """
        Validate a single function.

        Decorator-aware: ``@property`` setters and deleters skip the return
        documentation check (they write to a property but never return a
        meaningful value, so the check would produce a false positive).
        ``@classmethod`` and ordinary methods drop their bound first
        parameter; ``@staticmethod`` keeps every parameter (see
        ``get_documented_parameters``).

        Args:
            func_node (Union[ast.FunctionDef, ast.AsyncFunctionDef]): The
                function node to validate.
            report (ValidationReport): The report to add issues to.
        """
        docstring = ast.get_docstring(func_node)
        location = f"{self.file_path or 'code'}:{func_node.lineno}:{func_node.name}"

        # Inspect decorators once for all downstream checks.
        decorators = _get_decorators(func_node)
        # A setter or deleter is decorated with @<prop>.setter / @<prop>.deleter.
        # _get_decorators returns the *attr* part, so we check for "setter"/"deleter".
        is_setter_or_deleter = bool(decorators & {"setter", "deleter"})

        # Check if documented
        if not docstring:
            report.add_issue(
                ValidationIssue(
                    severity=Severity.ERROR,
                    category="missing",
                    location=location,
                    message=f"Function '{func_node.name}' has no docstring",
                    suggestion="Add a docstring with at minimum a summary line",
                )
            )
            return

        report.stats.documented_functions += 1

        # Run all checks
        issues = []
        issues.extend(self.check_signature_match(func_node, docstring, location))
        issues.extend(self.check_type_consistency(func_node, docstring, location))
        issues.extend(
            self.check_exception_documentation(func_node, docstring, location)
        )
        # Setters and deleters assign to a property — they do not have a
        # meaningful return value, so skip the return-doc check to avoid
        # false-positive warnings.
        if not is_setter_or_deleter:
            issues.extend(
                self.check_return_documentation(func_node, docstring, location)
            )
        issues.extend(self.check_format_compliance(docstring, location))
        issues.extend(self.check_content_quality(docstring, location))

        for issue in issues:
            report.add_issue(issue)

    def _validate_class(
        self, class_node: ast.ClassDef, report: ValidationReport
    ) -> None:
        """
        Validate a single class.

        Args:
            class_node (ast.ClassDef): The class node to validate.
            report (ValidationReport): The report to add issues to.
        """
        docstring = ast.get_docstring(class_node)
        location = f"{self.file_path or 'code'}:{class_node.lineno}:{class_node.name}"

        if not docstring:
            report.add_issue(
                ValidationIssue(
                    severity=Severity.ERROR,
                    category="missing",
                    location=location,
                    message=f"Class '{class_node.name}' has no docstring",
                    suggestion="Add a class docstring describing its purpose",
                )
            )
            return

        report.stats.documented_classes += 1

    def check_signature_match(
        self,
        func_node: Union[ast.FunctionDef, ast.AsyncFunctionDef],
        docstring: str,
        location: str,
    ) -> List[ValidationIssue]:
        """
        Verify all function parameters are documented and vice versa.

        Args:
            func_node (Union[ast.FunctionDef, ast.AsyncFunctionDef]): The function node.
            docstring (str): The docstring to check.
            location (str): The location string for issues.

        Returns:
            List[ValidationIssue]: List of issues found.
        """
        issues = []
        parser = DocstringParser(docstring)
        doc_params = list(parser.params.keys())

        # Actual arguments from AST. get_all_parameters() covers
        # positional-only, positional-or-keyword, *args, keyword-only, and
        # **kwargs -- not just func_node.args.args -- so a signature using
        # any of those is no longer invisible to this check.
        actual_params = [p.display_name for p in get_documented_parameters(func_node)]

        actual_set = set(actual_params)
        doc_set = set(doc_params)

        # Missing parameters in docstring
        missing = actual_set - doc_set
        for p in missing:
            issues.append(
                ValidationIssue(
                    severity=Severity.ERROR,
                    category="signature",
                    location=location,
                    message=f"Parameter '{p}' is not documented in docstring",
                    suggestion=f"Add '{p}' to the Args section",
                )
            )

        # Extra parameters in docstring
        extra = doc_set - actual_set
        for p in extra:
            issues.append(
                ValidationIssue(
                    severity=Severity.WARNING,
                    category="signature",
                    location=location,
                    message=(
                        f"Parameter '{p}' is documented but not in function signature"
                    ),
                    suggestion=(
                        f"Remove '{p}' from docstring or update function signature"
                    ),
                )
            )

        # Order mismatch
        # Only check if the sets are the same and non-empty
        if not missing and not extra and actual_params and doc_params:
            if actual_params != doc_params:
                issues.append(
                    ValidationIssue(
                        severity=Severity.INFO,
                        category="signature",
                        location=location,
                        message=(
                            "Parameter order mismatch between signature and docstring"
                        ),
                        suggestion=(
                            "Reorder docstring params to match: "
                            f"{', '.join(actual_params)}"
                        ),
                    )
                )

        # Self/cls incorrectly documented. On a @staticmethod a parameter with
        # that name is an ordinary one, so it is in actual_set and is fine.
        for p in doc_params:
            if p in ("self", "cls") and p not in actual_set:
                issues.append(
                    ValidationIssue(
                        severity=Severity.WARNING,
                        category="signature",
                        location=location,
                        message=f"'{p}' should not be documented in docstring",
                        suggestion=f"Remove '{p}' from Args section",
                    )
                )

        return issues

    def check_type_consistency(
        self,
        func_node: Union[ast.FunctionDef, ast.AsyncFunctionDef],
        docstring: str,
        location: str,
    ) -> List[ValidationIssue]:
        """
        Verify type hints match docstring type documentation.

        Args:
            func_node (Union[ast.FunctionDef, ast.AsyncFunctionDef]): The function node.
            docstring (str): The docstring to check.
            location (str): The location string for issues.

        Returns:
            List[ValidationIssue]: List of issues found.
        """
        issues = []
        parser = DocstringParser(docstring)

        # Check return type consistency
        if func_node.returns:
            return_type_hint = (
                ast.unparse(func_node.returns)
                if hasattr(ast, "unparse")
                else str(func_node.returns)
            )
            # A `-> None` function returns nothing worth documenting.
            if not parser.returns and return_type_hint != "None":
                issues.append(
                    ValidationIssue(
                        severity=Severity.WARNING,
                        category="types",
                        location=location,
                        message=(
                            f"Function has return type hint '{return_type_hint}' "
                            "but no Returns section in docstring"
                        ),
                        suggestion="Add a Returns section documenting the return value",
                    )
                )

        issues.extend(self._return_type_mismatches(func_node, parser, location))
        issues.extend(self._param_type_mismatches(func_node, parser, location))

        # Check parameter type hints vs docstring
        for param in get_documented_parameters(func_node):
            if param.arg.annotation and param.display_name not in parser.params:
                type_hint = (
                    ast.unparse(param.arg.annotation)
                    if hasattr(ast, "unparse")
                    else str(param.arg.annotation)
                )
                issues.append(
                    ValidationIssue(
                        severity=Severity.INFO,
                        category="types",
                        location=location,
                        message=(
                            f"Parameter '{param.display_name}' has type hint "
                            f"'{type_hint}' but is not documented"
                        ),
                        suggestion=(
                            f"Document '{param.display_name}' in the Args section"
                        ),
                    )
                )

        return issues

    def _param_type_mismatches(
        self,
        func_node: Union[ast.FunctionDef, ast.AsyncFunctionDef],
        parser: DocstringParser,
        location: str,
    ) -> List[ValidationIssue]:
        """Report parameters documented with a type that contradicts the hint.

        Args:
            func_node (Union[ast.FunctionDef, ast.AsyncFunctionDef]): The function node.
            parser (DocstringParser): The parsed docstring.
            location (str): The location string for issues.

        Returns:
            List[ValidationIssue]: One warning per mismatching parameter.
        """
        issues = []
        for param in get_documented_parameters(func_node):
            documented = parser.param_types.get(param.display_name)
            if param.kind in ("vararg", "kwarg") or not param.arg.annotation:
                continue
            annotated = ast.unparse(param.arg.annotation)
            if documented and not types_agree(documented, annotated):
                issues.append(
                    self._type_mismatch_issue(
                        f"Parameter '{param.display_name}'",
                        documented,
                        annotated,
                        location,
                    )
                )
        return issues

    def _return_type_mismatches(
        self,
        func_node: Union[ast.FunctionDef, ast.AsyncFunctionDef],
        parser: DocstringParser,
        location: str,
    ) -> List[ValidationIssue]:
        """Report a documented return type that contradicts the return hint.

        Generators are skipped: their ``-> Iterator[int]`` is not the type
        their ``Yields:`` entry documents.

        Args:
            func_node (Union[ast.FunctionDef, ast.AsyncFunctionDef]): The function node.
            parser (DocstringParser): The parsed docstring.
            location (str): The location string for issues.

        Returns:
            List[ValidationIssue]: A single warning, or an empty list.
        """
        documented = _documented_return_type(parser.returns)
        is_generator = any(
            isinstance(node, (ast.Yield, ast.YieldFrom))
            for node in walk_own_scope(func_node)
        )
        if not func_node.returns or documented is None or is_generator:
            return []
        annotated = ast.unparse(func_node.returns)
        if types_agree(documented, annotated):
            return []
        return [
            self._type_mismatch_issue("Return value", documented, annotated, location)
        ]

    @staticmethod
    def _type_mismatch_issue(
        subject: str, documented: str, annotated: str, location: str
    ) -> ValidationIssue:
        """Build the warning for a documented type that differs from the hint.

        Args:
            subject (str): What is mistyped, e.g. ``Parameter 'x'``.
            documented (str): The type written in the docstring.
            annotated (str): The type in the annotation.
            location (str): The location string for the issue.

        Returns:
            ValidationIssue: The warning.
        """
        return ValidationIssue(
            severity=Severity.WARNING,
            category="types",
            location=location,
            message=(
                f"{subject} is documented as '{documented}' but annotated '{annotated}'"
            ),
            suggestion=f"Change the documented type to '{annotated}'",
        )

    def check_exception_documentation(
        self,
        func_node: Union[ast.FunctionDef, ast.AsyncFunctionDef],
        docstring: str,
        location: str,
    ) -> List[ValidationIssue]:
        """
        Verify all raised exceptions are documented.

        Args:
            func_node (Union[ast.FunctionDef, ast.AsyncFunctionDef]): The function node.
            docstring (str): The docstring to check.
            location (str): The location string for issues.

        Returns:
            List[ValidationIssue]: List of issues found.
        """
        issues = []

        # Find all raise statements in function body. walk_own_scope (not
        # ast.walk) so a raise inside a nested def isn't misattributed to
        # this function -- it belongs to the nested function's own scope.
        raised_exceptions = set()
        for node in walk_own_scope(func_node):
            if isinstance(node, ast.Raise):
                if node.exc:
                    # The same reading the generator uses, so a raise it can
                    # document is one the validator asks to see documented.
                    # `raise err` (an instance already built) names no class.
                    name = raised_class_name(node.exc)
                    if name:
                        raised_exceptions.add(name)

        # Check if docstring has Raises section (Google or Sphinx style)
        has_raises_section = _has_raises_section(docstring)

        if raised_exceptions and not has_raises_section:
            issues.append(
                ValidationIssue(
                    severity=Severity.WARNING,
                    category="exceptions",
                    location=location,
                    message=(
                        f"Function raises exceptions {raised_exceptions} but "
                        "has no Raises section"
                    ),
                    suggestion="Add a Raises section documenting the exceptions",
                )
            )

        return issues

    @staticmethod
    def _missing_output_section_issue(
        func_node: Union[ast.FunctionDef, ast.AsyncFunctionDef], location: str
    ) -> ValidationIssue:
        """Build the warning for a function that hands back a value undocumented.

        A generator is told to add a ``Yields`` section, any other function a
        ``Returns`` section.

        Args:
            func_node (Union[ast.FunctionDef, ast.AsyncFunctionDef]): The function node.
            location (str): The location string for the issue.

        Returns:
            ValidationIssue: The warning.
        """
        is_generator = any(
            isinstance(node, (ast.Yield, ast.YieldFrom))
            for node in walk_own_scope(func_node)
        )
        if is_generator:
            message = "Function yields a value but has no Yields section in docstring"
            suggestion = "Add a Yields section documenting the yielded value"
        else:
            message = "Function returns a value but has no Returns section in docstring"
            suggestion = "Add a Returns section documenting the return value"
        return ValidationIssue(
            severity=Severity.WARNING,
            category="returns",
            location=location,
            message=message,
            suggestion=suggestion,
        )

    def check_return_documentation(
        self,
        func_node: Union[ast.FunctionDef, ast.AsyncFunctionDef],
        docstring: str,
        location: str,
    ) -> List[ValidationIssue]:
        """
        Validate return value documentation.

        Args:
            func_node (Union[ast.FunctionDef, ast.AsyncFunctionDef]): The function node.
            docstring (str): The docstring to check.
            location (str): The location string for issues.

        Returns:
            List[ValidationIssue]: List of issues found.
        """
        issues = []
        parser = DocstringParser(docstring)

        # Find a real output value: either a `return <value>` or a
        # generator's `yield <value>` -- both are the function producing a
        # real value for the caller, which is exactly what a Returns:/
        # Yields: section documents (DocstringParser stores either under
        # the same `returns` field; see its _parse_google). walk_own_scope
        # (not ast.walk) so one inside a nested def isn't misattributed to
        # this function.
        # A bare `return`/`yield` and an explicit `None` both hand back
        # nothing, so neither counts (see param_utils.hands_back_value).
        has_output_value = any(
            isinstance(node, (ast.Return, ast.Yield, ast.YieldFrom))
            and hands_back_value(node)
            for node in walk_own_scope(func_node)
        )

        # The tool's own generated convention for "no output value" is a
        # literal "None." sentence (commenter.py's `Returns:\n    None.\n`)
        # -- that's the section correctly documenting an *absence*, not a
        # claim that the function returns something, so it must not be
        # treated as one here.
        documents_output_value = (
            bool(parser.returns) and parser.returns.strip() != "None."
        )

        # Check consistency
        if has_output_value and not parser.returns:
            issues.append(self._missing_output_section_issue(func_node, location))
        elif (
            not has_output_value
            and documents_output_value
            and func_node.name != "__init__"
            and not _is_abstract_stub(func_node)
        ):
            issues.append(
                ValidationIssue(
                    severity=Severity.INFO,
                    category="returns",
                    location=location,
                    message="Function has Returns section but doesn't return a value",
                    suggestion="Remove the Returns section or add a return statement",
                )
            )

        return issues

    def check_format_compliance(
        self, docstring: str, location: str
    ) -> List[ValidationIssue]:
        """
        Validate docstring follows Google-style format.

        Args:
            docstring (str): The docstring to check.
            location (str): The location string for issues.

        Returns:
            List[ValidationIssue]: List of issues found.
        """
        issues = []

        # Check for summary line
        lines = docstring.strip().splitlines()
        if not lines:
            issues.append(
                ValidationIssue(
                    severity=Severity.ERROR,
                    category="format",
                    location=location,
                    message="Docstring is empty",
                    suggestion="Add at least a summary line",
                )
            )
            return issues

        summary = lines[0].strip()
        if not summary:
            issues.append(
                ValidationIssue(
                    severity=Severity.ERROR,
                    category="format",
                    location=location,
                    message="Docstring missing summary line",
                    suggestion="Add a summary line as the first line of the docstring",
                )
            )

        # Check for proper section headers (Google style)
        valid_sections = [
            "Args:",
            "Returns:",
            "Raises:",
            "Yields:",
            "Attributes:",
            "Example:",
            "Examples:",
            "Note:",
            "Notes:",
        ]
        for line in lines:
            stripped = line.strip()
            if stripped.endswith(":") and stripped not in valid_sections:
                # Check if it looks like a section header
                if stripped[0].isupper() and len(stripped.split()) == 1:
                    issues.append(
                        ValidationIssue(
                            severity=Severity.INFO,
                            category="format",
                            location=location,
                            message=f"Non-standard section header '{stripped}' found",
                            suggestion=(
                                "Use standard Google-style sections: "
                                f"{', '.join(valid_sections)}"
                            ),
                        )
                    )

        return issues

    def check_content_quality(
        self, docstring: str, location: str
    ) -> List[ValidationIssue]:
        """
        Check for low-quality documentation content.

        Args:
            docstring (str): The docstring to check.
            location (str): The location string for issues.

        Returns:
            List[ValidationIssue]: List of issues found.
        """
        issues = []
        parser = DocstringParser(docstring)

        # Check for placeholder text
        for placeholder in _PLACEHOLDER_PATTERNS:
            if _PLACEHOLDER_PATTERNS[placeholder].search(docstring):
                issues.append(
                    ValidationIssue(
                        severity=Severity.WARNING,
                        category="quality",
                        location=location,
                        message=f"Placeholder text '{placeholder}' found in docstring",
                        suggestion="Replace placeholder with actual documentation",
                    )
                )

        # AI-drafted content (see description_provider.py) must never be
        # silently laundered into either "done" (indistinguishable from
        # verified content) or "still a TODO" (the GUESS_MARKER placeholder
        # check above, which this text deliberately doesn't match) -- it
        # gets its own category so a validate/coverage report always shows
        # it as a distinct, still-needs-human-review state.
        if AI_DRAFT_MARKER in docstring:
            issues.append(
                ValidationIssue(
                    severity=Severity.WARNING,
                    category="ai_draft",
                    location=location,
                    message="AI-drafted content found and not yet reviewed",
                    suggestion=(
                        "Have a human verify this description against the "
                        "actual code before relying on it"
                    ),
                )
            )

        # Check summary length
        if parser.summary and len(parser.summary) < 10:
            issues.append(
                ValidationIssue(
                    severity=Severity.INFO,
                    category="quality",
                    location=location,
                    message=f"Summary line is very short ({len(parser.summary)} chars)",
                    suggestion=(
                        "Provide a more descriptive summary (at least 10 characters)"
                    ),
                )
            )

        # Check for duplicate parameter descriptions
        if len(parser.params) > 1:
            descriptions = list(parser.params.values())
            if len(descriptions) != len(set(descriptions)):
                issues.append(
                    ValidationIssue(
                        severity=Severity.WARNING,
                        category="quality",
                        location=location,
                        message="Multiple parameters have identical descriptions",
                        suggestion="Provide unique descriptions for each parameter",
                    )
                )

        # Check if summary and description are identical
        if (
            parser.summary
            and parser.description
            and parser.summary.strip() == parser.description.strip()
        ):
            issues.append(
                ValidationIssue(
                    severity=Severity.INFO,
                    category="quality",
                    location=location,
                    message="Summary and description are identical",
                    suggestion=(
                        "Either remove the description or expand it with more details"
                    ),
                )
            )

        return issues
