"""
Docstring parsing module for PyCodeCommenter.

This module provides intelligent parsing of existing Python docstrings in multiple
formats (Google, Sphinx, NumPy). It extracts structured information including
summary, description, parameters, and return values for smart docstring merging.

Classes:
    DocstringParser: Main parser class for extracting docstring information
"""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

_OPENING_BRACKETS = "([{"
_CLOSING_BRACKETS = ")]}"


def find_outside_brackets(text: str, target: str) -> int:
    """Find a character that is not enclosed in brackets.

    Used to read a type such as ``Literal[')', 'a: b']``, whose brackets,
    quotes and colons must not be taken as the end of the type. Quotes only
    count inside brackets, so an apostrophe in prose is ignored.

    Args:
        text (str): The text to search.
        target (str): The character to find.

    Returns:
        int: The index of the first such character, or -1 if there is none.
    """
    depth = 0
    open_quote = ""
    for index, char in enumerate(text):
        if open_quote:
            if char == open_quote:
                open_quote = ""
        elif char == target and depth == 0:
            return index
        elif char in "'\"" and depth > 0:
            open_quote = char
        elif char in _OPENING_BRACKETS:
            depth += 1
        elif char in _CLOSING_BRACKETS:
            depth -= 1
    return -1


class DocstringParser:
    """Parses existing docstrings in Google, Sphinx, and NumPy styles.
    Extracts summary, description, parameters (with types), and return
    information.

    Attributes:
        raw_docstring (str): The docstring text that was parsed.
        style (str): ``"google"``, ``"numpy"`` or ``"sphinx"``.
        summary (str): The first paragraph.
        description (str): Any further prose before the sections.
        params (Dict[str, str]): Argument descriptions, by name.
        param_types (Dict[str, str]): Argument types, by name, where declared.
        returns (str): The Returns or Yields text.
        raises (Dict[str, str]): Exception descriptions, by exception name.
        attributes (Dict[str, str]): Attribute descriptions, by name.
        attribute_types (Dict[str, str]): Attribute types, by name, where declared.
        methods (str): The body of a ``Methods:`` section, kept verbatim.
        extra_sections (List[Tuple[str, str]]): Google ``Note``, ``Notes``,
            ``Example`` and ``Examples`` sections as (header, body) pairs, in
            source order, kept verbatim.
    """

    # A NumPy-style section header (Parameters/Returns/Raises) immediately
    # followed by a dash underline. This signature is unambiguous - neither
    # Google style (`Args:` on one line) nor Sphinx style (`:param:`) can
    # produce it - so it's checked first in parse().
    _NUMPY_HEADER_RE = re.compile(
        r"(?m)^[ \t]*(Parameters|Returns|Yields|Raises|Attributes)[ \t]*\r?\n"
        r"[ \t]*-{3,}[ \t]*\r?\n?"
    )
    _NUMPY_DECL_RE = re.compile(r"^(\S.*?)\s*:\s*(.*)$")
    _TRAILING_OPTIONAL_RE = re.compile(r",?\s*optional\s*$", re.IGNORECASE)

    # Boundaries that end the summary paragraph when scanning forward from
    # the second physical line: a blank line, or a line that is itself a
    # recognized section header (so a summary immediately followed by
    # Args:/etc with no blank line doesn't swallow the header into the
    # summary text).
    _GOOGLE_HEADER_RE = re.compile(
        r"^\s*(Args|Returns|Yields|Raises|Attributes|Methods"
        r"|Notes?|Examples?):\s*$"
    )
    _SPHINX_FIELD_RE = re.compile(
        r"^\s*:(param|type|returns?|rtype|raises?|yields?|ivar|vartype)\b"
    )

    # The name that opens a "name (type): description" entry. An argument may
    # be starred (`*args`); an exception may be dotted (`errors.ConfigError`).
    _ARG_NAME_RE = re.compile(r"^\s+(\*{0,2}\w+)\s*")
    _ENTRY_NAME_RE = re.compile(r"^\s+([\w.]+)\s*")

    def __init__(self, docstring: Optional[str] = None):
        """Parse a docstring, if one is given.

        The results are then available as attributes (``summary``, ``params``,
        ``returns`` and so on) and through :meth:`get_info`.

        Args:
            docstring (Optional[str]): The docstring text; nothing is parsed if it
                is ``None`` or empty.
        """
        self.raw_docstring = docstring or ""
        # "google", "numpy" or "sphinx": the style an existing docstring is
        # written in, so regeneration can keep it. A docstring with no
        # sections (or none at all) counts as Google, the default.
        self.style = "google"
        self.summary = ""
        self.description = ""
        self.params = {}  # type: Dict[str, str]
        self.param_types = {}  # type: Dict[str, str]
        self.returns = ""
        self.raises = {}  # type: Dict[str, str]
        self.attributes = {}  # type: Dict[str, str]
        self.attribute_types = {}  # type: Dict[str, str]
        # Kept verbatim: Methods: is not a section the generator produces,
        # so there is nothing to merge -- only author text to carry forward.
        self.methods = ""
        # Same for Note/Example sections: nothing to merge, only to keep.
        self.extra_sections = []  # type: List[Tuple[str, str]]

        if self.raw_docstring:
            self.parse()

    def parse(self) -> None:
        """Main entry point for parsing the docstring."""
        if not self.raw_docstring.strip():
            return

        lines = self.raw_docstring.strip().splitlines()

        # The summary is the docstring's first paragraph, not just its
        # first physical line: a hand-wrapped sentence spanning several
        # physical lines with no blank line between them is one summary,
        # not a summary followed by a spurious description fragment
        # starting mid-sentence. A docstring that starts directly with a
        # section header (no summary text at all, e.g. a stray blank line
        # swallowed by the .strip() above) has an empty summary rather than
        # the header line itself.
        if self._GOOGLE_HEADER_RE.match(lines[0]) or self._SPHINX_FIELD_RE.match(
            lines[0]
        ):
            summary_end = 0
        else:
            summary_end = len(lines)
            for i, line in enumerate(lines[1:], start=1):
                if (
                    not line.strip()
                    or self._GOOGLE_HEADER_RE.match(line)
                    or self._SPHINX_FIELD_RE.match(line)
                ):
                    summary_end = i
                    break

        self.summary = " ".join(line.strip() for line in lines[:summary_end])
        remaining_content = "\n".join(lines[summary_end:]).strip()

        # Determine the style: NumPy's dash-underlined headers are checked
        # first since they're the most specific signature and can't be
        # produced by Google or Sphinx style.
        if self._NUMPY_HEADER_RE.search(remaining_content):
            self.style = "numpy"
            self._parse_numpy(remaining_content)
        elif any(
            self._SPHINX_FIELD_RE.match(ln) for ln in remaining_content.splitlines()
        ):
            self.style = "sphinx"
            self._parse_sphinx(remaining_content)
        else:
            self._parse_google(remaining_content)

    def _parse_sphinx(self, content: str) -> None:
        """Parse Sphinx style documentation (``:param name: desc``).

        Args:
            content (str): The docstring text after the summary.
        """
        desc_lines = []
        current_param = None

        for line in content.splitlines():
            line = line.strip()
            if not line:
                continue

            if line.startswith(":param"):
                match = re.match(r":param\s+(\w+):\s*(.*)", line)
                if match:
                    current_param = match.group(1)
                    self.params[current_param] = match.group(2).strip()
                continue

            if line.startswith(":type"):
                match = re.match(r":type\s+(\w+):\s*(.*)", line)
                if match:
                    self.param_types[match.group(1)] = match.group(2).strip()
                continue

            if line.startswith(":raise"):
                match = re.match(r":raises?\s+([\w.]+):\s*(.*)", line)
                if match:
                    self.raises[match.group(1)] = match.group(2).strip()
                current_param = None
                continue

            if line.startswith(":ivar") or line.startswith(":vartype"):
                match = re.match(r":(ivar|vartype)\s+(\w+):\s*(.*)", line)
                if match:
                    target = (
                        self.attributes
                        if match.group(1) == "ivar"
                        else (self.attribute_types)
                    )
                    target[match.group(2)] = match.group(3).strip()
                current_param = None
                continue

            if line.startswith(":return") or line.startswith(":yield"):
                # Like Google style, Yields shares the returns slot.
                match = re.match(r":(?:returns?|yields?):\s*(.*)", line)
                if match:
                    self.returns = match.group(1).strip()
                current_param = None
                continue

            if current_param and not line.startswith(":"):
                self.params[current_param] += " " + line
            elif not line.startswith(":"):
                desc_lines.append(line)

        self.description = " ".join(desc_lines).strip()

    _GOOGLE_SECTION_RE = re.compile(
        r"(?m)^( *)(Args|Returns|Yields|Raises|Attributes|Methods"
        r"|Notes?|Examples?):$"
    )
    # Free-text sections: the only headings written inside an entry, and the
    # only bodies that may quote another heading.
    _FREE_TEXT_HEADINGS = frozenset({"Note", "Notes", "Example", "Examples"})

    @classmethod
    def _split_google_sections(cls, content: str) -> List[str]:
        """Split Google-style text at its section headings.

        A heading starts a section even if its indentation is off by a few
        spaces, unless it is nested in the section above it.

        Args:
            content (str): The docstring text after the summary.

        Returns:
            List[str]: The text before the first heading, then each heading
            followed by its body, like ``re.split`` with a capturing group.
        """
        headings: List[re.Match[str]] = []
        for found in cls._GOOGLE_SECTION_RE.finditer(content):
            if headings and cls._is_nested_heading(content, headings[-1], found):
                continue
            headings.append(found)
        if not headings:
            return [content]

        parts = [content[: headings[0].start()]]
        for index, heading in enumerate(headings):
            is_last = index + 1 == len(headings)
            body_end = len(content) if is_last else headings[index + 1].start()
            parts.extend([heading.group(2), content[heading.end() : body_end]])
        return parts

    @classmethod
    def _is_nested_heading(
        cls, content: str, section: "re.Match[str]", heading: "re.Match[str]"
    ) -> bool:
        """Tell whether a heading is part of the text of the section above it.

        Only a ``Note`` or ``Example`` can be nested, or hold a nested
        heading. Inside one, a heading is quoted text when it is indented past
        the section title and at least as far as the body, or, as the first
        line, at least two spaces past the title. Elsewhere it must
        sit deeper than the section's first line, so a ``Returns:`` indented
        one space too far after ``Args:`` is still a section.

        Args:
            content (str): The text both headings were found in.
            section (re.Match[str]): The heading of the section still open.
            heading (re.Match[str]): The heading being classified.

        Returns:
            bool: True if the heading does not start a new section.
        """
        names = {section.group(2), heading.group(2)}
        if names.isdisjoint(cls._FREE_TEXT_HEADINGS):
            return False
        body_lines = content[section.end() : heading.start()].splitlines()
        first_line = next((line for line in body_lines if line.strip()), None)
        indent = len(heading.group(1))
        if section.group(2) not in cls._FREE_TEXT_HEADINGS:
            return first_line is not None and indent > cls._indent_of(first_line)
        title_indent = len(section.group(1))
        if first_line is None:
            # Nothing precedes it: one extra space is a typo, more is a quote.
            return indent - title_indent >= 2
        return indent > title_indent and indent >= cls._indent_of(first_line)

    @staticmethod
    def _indent_of(line: str) -> int:
        """Count the leading whitespace of a line.

        Args:
            line (str): The line to measure.

        Returns:
            int: The number of leading whitespace characters.
        """
        return len(line) - len(line.lstrip())

    def _parse_google(self, content: str) -> None:
        """Parse Google style documentation (Args:, Returns:, Yields:).

        Args:
            content (str): The docstring text after the summary.
        """
        sections = self._split_google_sections(content)

        # If the first part doesn't match a header, it's the description
        self.description = sections[0].strip()

        for i in range(1, len(sections), 2):
            header = sections[i]
            body = sections[i + 1] if i + 1 < len(sections) else ""

            if header == "Args":
                self._parse_google_args(body)
            elif header in ("Returns", "Yields"):
                # Yields shares the same "returns" slot -- both describe
                # what comes back out of the function, just via a different
                # mechanism (a generator's Yields section vs. a plain
                # return), and nothing downstream needs to distinguish them
                # when merging.
                self.returns = body.strip()
            elif header == "Raises":
                self.raises, _ = self._parse_google_entries(body)
            elif header == "Attributes":
                self.attributes, self.attribute_types = self._parse_google_entries(body)
            elif header == "Methods":
                self.methods = body.strip("\n").rstrip()
            else:
                self.extra_sections.append((header, body.strip("\n").rstrip()))

    def _parse_google_entries(self, body: str) -> Tuple[Dict[str, str], Dict[str, str]]:
        """Parses the "name (type): description" entries of a Google-style
        Raises: or Attributes: section.

        A line indented deeper than the entries continues the current
        entry's description; a line at or above the section's own
        indentation that isn't an entry (e.g. a following ``Note:`` header)
        ends it, rather than being glued onto the last description.

        Args:
            body (str): The section body, below its header line.

        Returns:
            Tuple[Dict[str, str], Dict[str, str]]: Descriptions by name, and
                the types of the entries that declared one.
        """
        descriptions: Dict[str, str] = {}
        types: Dict[str, str] = {}
        entry_indent = None
        current = None
        for line in body.splitlines():
            if not line.strip():
                continue
            indent = len(line) - len(line.lstrip())
            entry = self._split_entry(line, self._ENTRY_NAME_RE)
            if entry and (entry_indent is None or indent <= entry_indent):
                entry_indent = indent
                current, entry_type, description = entry
                descriptions[current] = description
                if entry_type:
                    types[current] = entry_type
            elif (
                current is not None
                and entry_indent is not None
                and indent > entry_indent
            ):
                descriptions[current] = (
                    f"{descriptions[current]} {line.strip()}".strip()
                )
            else:
                current = None
        return descriptions, types

    def _parse_google_args(self, body: str) -> None:
        """
        Helper to parse the Args section of a Google docstring.

        Args:
            body (str): The body of the Args section.
        """
        current_arg = None
        entry_indent = None
        for line in body.splitlines():
            entry = self._split_entry(line, self._ARG_NAME_RE)
            indent = len(line) - len(line.lstrip())
            # A line indented deeper than the entries continues the current
            # entry, even if it looks like "word: text".
            if entry and (entry_indent is None or indent <= entry_indent):
                entry_indent = indent
                current_arg, arg_type, description = entry
                self.params[current_arg] = description
                if arg_type:
                    self.param_types[current_arg] = arg_type
            elif current_arg and line.strip():  # Continuation line, any indentation
                self.params[current_arg] += " " + line.strip()

    @staticmethod
    def _split_entry(
        line: str, name_pattern: "re.Pattern[str]"
    ) -> Optional[Tuple[str, str, str]]:
        """Split a ``name (type): description`` line into its parts.

        The type may itself contain brackets, as in ``Annotated[int, Gt(0)]``.

        Args:
            line (str): One indented line of a section body.
            name_pattern (re.Pattern[str]): Matches the indented name.

        Returns:
            Optional[Tuple[str, str, str]]: The name, the type (empty if none
            is written) and the description, or ``None`` if the line is not
            an entry.
        """
        named = name_pattern.match(line)
        if not named:
            return None
        rest = line[named.end() :]

        entry_type = ""
        if rest.startswith("("):
            length = find_outside_brackets(rest[1:], ")")
            if length < 0:
                # Unbalanced brackets in a hand-written type: end it at the
                # first ")".
                length = rest[1:].find(")")
            if length <= 0:
                return None
            entry_type = rest[1 : length + 1].strip()
            rest = rest[length + 2 :].lstrip()

        if not rest.startswith(":"):
            return None
        return named.group(1), entry_type, rest[1:].strip()

    def _parse_numpy(self, content: str) -> None:
        """Parse NumPy style documentation.

        That is Parameters, Returns and Raises sections underlined with dashes.

        Args:
            content (str): The docstring text after the summary.
        """
        parts = self._NUMPY_HEADER_RE.split(content)
        self.description = parts[0].strip()

        for i in range(1, len(parts), 2):
            header = parts[i]
            body = parts[i + 1] if i + 1 < len(parts) else ""

            if header == "Parameters":
                self.params, self.param_types = self._parse_numpy_entries(body)
            elif header == "Attributes":
                self.attributes, self.attribute_types = self._parse_numpy_entries(body)
            elif header in ("Returns", "Yields"):
                self._parse_numpy_returns(body)
            elif header == "Raises":
                # Parsed into `raises`, never folded into `description`:
                # that used to leave a malformed NumPy block floating above
                # Args: alongside the generated Google-style Raises: section.
                self._parse_numpy_raises(body)

    def _parse_numpy_entries(self, body: str) -> Tuple[Dict[str, str], Dict[str, str]]:
        """Parses a NumPy-style Parameters or Attributes section.

        Declaration lines (e.g. "name : type" or "name1, name2 : type",
        NumPy's shared-type convention for several names) sit at column 0;
        indented lines continue the current name(s)' description. A
        trailing ", optional" on the type is dropped.

        Args:
            body (str): The section body, below its underline.

        Returns:
            Tuple[Dict[str, str], Dict[str, str]]: Descriptions by name, and
                the types of the entries that declared one.
        """
        descriptions: Dict[str, str] = {}
        types: Dict[str, str] = {}
        current_names: List[str] = []
        for line in body.splitlines():
            if not line.strip():
                continue
            if line[:1] not in (" ", "\t"):
                match = self._NUMPY_DECL_RE.match(line)
                if match:
                    names_part, type_part = match.group(1), match.group(2).strip()
                else:
                    names_part, type_part = line.strip(), ""
                current_names = [n.strip() for n in names_part.split(",") if n.strip()]
                type_part = self._TRAILING_OPTIONAL_RE.sub("", type_part).strip()
                for name in current_names:
                    descriptions[name] = ""
                    if type_part:
                        types[name] = type_part
            elif current_names:
                piece = line.strip()
                for name in current_names:
                    descriptions[name] = (descriptions[name] + " " + piece).strip()
        return descriptions, types

    def _parse_numpy_raises(self, body: str) -> None:
        """Helper to parse a NumPy-style Raises section: an exception name
        at column 0, followed by its indented description.

        Args:
            body (str): The body of the Raises section.
        """
        current = None
        for line in body.splitlines():
            if not line.strip():
                continue
            if line[:1] not in (" ", "\t"):
                current = line.strip()
                self.raises[current] = ""
            elif current is not None:
                self.raises[current] = f"{self.raises[current]} {line.strip()}".strip()

    def _parse_numpy_returns(self, body: str) -> None:
        """Helper to parse a NumPy-style Returns section (bare "type" or
        "name : type" on the first line, followed by an indented
        description).

        Args:
            body (str): The body of the Returns section.
        """
        lines = [ln for ln in body.splitlines() if ln.strip()]
        if not lines:
            return
        header_line = lines[0].strip()
        desc = " ".join(ln.strip() for ln in lines[1:])
        self.returns = f"{header_line}: {desc}".strip() if desc else header_line

    def get_info(self) -> Dict[str, Any]:
        """Return the parsed information as a dictionary.

        Returns:
            Dict[str, Any]: The keys ``summary``, ``description``, ``params``,
            ``param_types``, ``returns``, ``raises``, ``attributes``,
            ``attribute_types``, ``methods``, ``extra_sections`` and ``style``.
        """
        return {
            "summary": self.summary,
            "description": self.description,
            "params": self.params,
            "param_types": self.param_types,
            "returns": self.returns,
            "raises": self.raises,
            "attributes": self.attributes,
            "attribute_types": self.attribute_types,
            "methods": self.methods,
            "extra_sections": self.extra_sections,
            "style": self.style,
        }
