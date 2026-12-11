---
title: Validation Checks Reference — PyCodeCommenter
description: Complete reference for all PyCodeCommenter validation checks. Covers signature matching, type consistency, exception documentation, return documentation, format compliance, and content quality checks with examples.
keywords: python docstring validation, docstring checks, signature mismatch, missing docstring, documentation quality, pycodecommenter checks
---

# Validation Checks Reference

The validator (`DocstringValidator`) runs six categories of checks whenever `validate_all()` is called, plus one that reports unreviewed AI drafts (`ai_draft`). Each check may produce issues at one of three severity levels:

<p>
<span class="pcc-badge pcc-badge--error">ERROR</span> a real problem that causes <code>pycodecommenter validate</code> to exit with code 1 &nbsp;&middot;&nbsp;
<span class="pcc-badge pcc-badge--warning">WARNING</span> an inconsistency that should be fixed but does not fail the build &nbsp;&middot;&nbsp;
<span class="pcc-badge pcc-badge--info">INFO</span> a style or quality hint; never causes a non-zero exit
</p>

<div class="pcc-eyebrow">Jump to a category</div>
<div class="pcc-category-grid">

<a class="pcc-card" href="#parameter-not-documented">
  <span class="pcc-card__title">Signature</span>
  <span class="pcc-card__desc">Params in code vs. in the docstring.</span>
</a>

<a class="pcc-card" href="#return-type-hint-without-returns-section">
  <span class="pcc-card__title">Types</span>
  <span class="pcc-card__desc">Type hints vs. documented types.</span>
</a>

<a class="pcc-card" href="#raises-without-raises-section">
  <span class="pcc-card__title">Exceptions</span>
  <span class="pcc-card__desc"><code>raise</code> statements vs. a Raises section.</span>
</a>

<a class="pcc-card" href="#returns-a-value-without-returns-section">
  <span class="pcc-card__title">Returns</span>
  <span class="pcc-card__desc"><code>return value</code> vs. a Returns section.</span>
</a>

<a class="pcc-card" href="#empty-docstring">
  <span class="pcc-card__title">Format</span>
  <span class="pcc-card__desc">Summary line, standard section headers.</span>
</a>

<a class="pcc-card" href="#placeholder-text-found">
  <span class="pcc-card__title">Quality</span>
  <span class="pcc-card__desc">Placeholders, short summaries, duplicates.</span>
</a>

</div>

Below is a summary table followed by a detailed breakdown of every check.

---

## Summary Table

| Check | Severity | Category string |
|-------|----------|-----------------|
| Missing docstring (function) | ERROR | `missing` |
| Missing docstring (class) | ERROR | `missing` |
| Parameter not documented | ERROR | `signature` |
| Parameter documented but not in signature | WARNING | `signature` |
| Parameter order mismatch | INFO | `signature` |
| `self` or `cls` documented in Args | WARNING | `signature` |
| Return type hint but no `Returns:` section | WARNING | `types` |
| Annotated param not in docstring | INFO | `types` |
| Raises statements without `Raises:` section | WARNING | `exceptions` |
| Returns a value but no `Returns:` section | WARNING | `returns` |
| Has `Returns:` section but no return value | INFO | `returns` |
| Empty docstring | ERROR | `format` |
| Missing summary line | ERROR | `format` |
| Non-standard section header | INFO | `format` |
| Placeholder text found | WARNING | `quality` |
| AI-drafted content not yet reviewed | WARNING | `ai_draft` |
| Summary line too short (< 10 chars) | INFO | `quality` |
| Duplicate parameter descriptions | WARNING | `quality` |
| Summary and description are identical | INFO | `quality` |

---

## Missing Docstring (Function)

**Severity:** <span class="pcc-badge pcc-badge--error">ERROR</span>
**Category:** `missing`

**What it checks:** Every function (`def` or `async def`) must have a docstring. If the first statement of the function body is not a string literal, this check fires.

**Example violation:**
```python
def process_data(data, timeout=30):
    return data.strip()
```

**Example of passing code:**
```python
def process_data(data, timeout=30):
    """Process the data."""
    return data.strip()
```

**How to fix:** Run `pycodecommenter generate <file> --inplace` to add a starter docstring, then refine it.

---

## Missing Docstring (Class)

**Severity:** <span class="pcc-badge pcc-badge--error">ERROR</span>
**Category:** `missing`

**What it checks:** Every class definition must have a docstring.

**Example violation:**
```python
class DataProcessor:
    def __init__(self):
        self.data = []
```

**Example of passing code:**
```python
class DataProcessor:
    """Processes data records, buffering them until flush() is called.
    """
    def __init__(self):
        self.data = []
```

**How to fix:** Add a docstring as the first statement of the class body.

---

## Parameter Not Documented

**Severity:** <span class="pcc-badge pcc-badge--error">ERROR</span>
**Category:** `signature`

**What it checks:** Every parameter in the function signature (excluding `self` and `cls`) must appear in the `Args:` section of the docstring.

**Example violation:**
```python
def calculate(price: float, tax: float):
    """Calculate the total.

    Args:
        price (float): The item price.
    """
    return price + tax
```

`tax` is in the signature but missing from `Args:`.

**Example of passing code:**
```python
def calculate(price: float, tax: float):
    """Calculate the total.

    Args:
        price (float): The item price.
        tax (float): The tax rate to apply.
    """
    return price + tax
```

**How to fix:** Add all missing parameters to the `Args:` section.

---

## Parameter Documented but Not in Signature

**Severity:** <span class="pcc-badge pcc-badge--warning">WARNING</span>
**Category:** `signature`

**What it checks:** Parameters listed in the `Args:` section must actually exist in the function signature. Stale entries from a previous version of the function are caught here.

**Example violation:**
```python
def greet(name: str):
    """Greet a user.

    Args:
        name (str): The user's name.
        title (str): Obsolete parameter removed from signature.
    """
    return f"Hello, {name}"
```

**Example of passing code:**
```python
def greet(name: str):
    """Greet a user.

    Args:
        name (str): The user's name.
    """
    return f"Hello, {name}"
```

**How to fix:** Remove the obsolete entry from `Args:`, or add the parameter back to the function signature.

---

## Parameter Order Mismatch

**Severity:** <span class="pcc-badge pcc-badge--info">INFO</span>
**Category:** `signature`

**What it checks:** When all parameters are accounted for (no missing, no extra), the order in `Args:` should match the order in the function signature. This check only fires when the parameter sets are identical.

**Example violation:**
```python
def connect(host: str, port: int):
    """Connect to a server.

    Args:
        port (int): The server port.
        host (str): The server hostname.
    """
```

**Example of passing code:**
```python
def connect(host: str, port: int):
    """Connect to a server.

    Args:
        host (str): The server hostname.
        port (int): The server port.
    """
```

**How to fix:** Reorder the `Args:` entries to match the signature order. The suggestion includes the correct order.

---

## `self` or `cls` Documented in Args

**Severity:** <span class="pcc-badge pcc-badge--warning">WARNING</span>
**Category:** `signature`

**What it checks:** `self` and `cls` should never appear in the `Args:` section. They are implementation details, not parameters the caller provides.

**Example violation:**
```python
class MyClass:
    def update(self, value):
        """Update the value.

        Args:
            self: The instance.
            value (int): The new value.
        """
        self.value = value
```

**How to fix:** Remove `self` (or `cls`) from the `Args:` section.

---

## Return Type Hint Without `Returns:` Section

**Severity:** <span class="pcc-badge pcc-badge--warning">WARNING</span>
**Category:** `types`

**What it checks:** If the function has a return type annotation (e.g., `-> str`) but the docstring has no `Returns:` section, this is flagged.

**Example violation:**
```python
def get_name() -> str:
    """Get the name.

    Args:
        None.
    """
    return self.name
```

**How to fix:** Add a `Returns:` section.

---

## Annotated Parameter Not Documented

**Severity:** <span class="pcc-badge pcc-badge--info">INFO</span>
**Category:** `types`

**What it checks:** A parameter that has a type annotation but is absent from the `Args:` section is a lighter-weight hint (INFO, not ERROR) caught here. The ERROR-level `signature` check covers the same case — this check fires only when the param has an annotation.

**How to fix:** Document the parameter in the `Args:` section.

---

## Raises Without `Raises:` Section

**Severity:** <span class="pcc-badge pcc-badge--warning">WARNING</span>
**Category:** `exceptions`

**What it checks:** If the function body contains any `raise` statements and the docstring has no `Raises:` section, this fires.

Recognised Raises patterns (as of v2.2.0):

- `Raises:` — Google style
- `Raises\n` / `Raises\r\n` — bare header
- `:raises ` — Sphinx style (trailing space prevents false matches)

**Example violation:**
```python
def divide(a, b):
    """Divide two numbers.

    Args:
        a (float): Numerator.
        b (float): Denominator.

    Returns:
        float: The result.
    """
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b
```

**Example of passing code:**
```python
def divide(a, b):
    """Divide two numbers.

    Args:
        a (float): Numerator.
        b (float): Denominator.

    Returns:
        float: The result.

    Raises:
        ValueError: If b is zero.
    """
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b
```

**How to fix:** Add a `Raises:` section listing each exception the function may raise.

---

## Returns a Value Without `Returns:` Section

**Severity:** <span class="pcc-badge pcc-badge--warning">WARNING</span>
**Category:** `returns`

**What it checks:** If the function has a `return <value>` statement (a return statement with a non-None value) but the docstring has no `Returns:` section, this fires.

**Example violation:**
```python
def double(x):
    """Double the input.

    Args:
        x (int): The value to double.
    """
    return x * 2
```

**How to fix:** Add a `Returns:` section.

---

## `Returns:` Section Without Return Value

**Severity:** <span class="pcc-badge pcc-badge--info">INFO</span>
**Category:** `returns`

**What it checks:** If the docstring has a `Returns:` section but the function has no `return <value>` statement (only a bare `return`, `return None`, or no return at all), this is flagged as an informational hint. This check is skipped for `__init__` methods.

**Example violation:**
```python
def log_message(msg):
    """Log a message.

    Args:
        msg (str): The message to log.

    Returns:
        None: This function does not return a value.
    """
    print(msg)
```

**How to fix:** Remove the `Returns:` section, or add a meaningful return value.

---

## Empty Docstring

**Severity:** <span class="pcc-badge pcc-badge--error">ERROR</span>
**Category:** `format`

**What it checks:** The docstring exists (as a string literal) but contains no text after stripping whitespace.

**Example violation:**
```python
def my_func():
    """"""
    pass
```

**How to fix:** Add at least a summary line.

---

## Missing Summary Line

**Severity:** <span class="pcc-badge pcc-badge--error">ERROR</span>
**Category:** `format`

**What it checks:** The first line of the docstring (after stripping) is empty.

**Example violation:**
```python
def my_func():
    """
    Args:
        None.
    """
    pass
```

**How to fix:** Add a summary on the very first line of the docstring, before any blank line.

---

## Non-Standard Section Header

**Severity:** <span class="pcc-badge pcc-badge--info">INFO</span>
**Category:** `format`

**What it checks:** Lines that look like section headers (capitalised, single word, ending with `:`) but are not in the official Google-style list are flagged.

**Recognised standard headers:**
`Args:`, `Returns:`, `Raises:`, `Yields:`, `Attributes:`, `Example:`, `Examples:`, `Note:`, `Notes:`

**Example violation:**
```python
def fetch(url):
    """Fetch data from a URL.

    Params:
        url (str): The URL to fetch.
    """
```

`Params:` is not a standard Google-style header; `Args:` should be used instead.

**How to fix:** Replace the non-standard header with the closest standard equivalent.

---

## Placeholder Text Found

**Severity:** <span class="pcc-badge pcc-badge--warning">WARNING</span>
**Category:** `quality`

**What it checks:** The docstring contains any of these placeholder strings (case-insensitive): `TODO`, `FIXME`, `XXX`, `HACK`, `Description of`, `TBD`, `To be determined`.

> **Note:** Anywhere `generate` couldn't extract real content from the AST, it writes `TODO(pycodecommenter): describe` instead of guessing — e.g. in the `Returns:` section by default. The validator will flag this (via the `TODO` match above) if you validate without resolving it first. This is by design: it turns an unresolved guess into a build-breaking signal instead of documentation that only looks finished. See [Recipes: Documenting an Existing Codebase Safely](recipes.md#recipe-3-documenting-an-existing-codebase-safely) for the intended workflow.

**How to fix:** Replace placeholder text with actual documentation.

---

## AI-Drafted Content Not Yet Reviewed

**Severity:** <span class="pcc-badge pcc-badge--warning">WARNING</span>
**Category:** `ai_draft`

**What it checks:** The docstring contains the `(AI-drafted, unreviewed)` label that `generate --ai-draft` puts on every line an AI model wrote. It has its own category so drafted text is never counted as verified documentation, and never confused with a `TODO` placeholder.

**Example violation:**
```python
def add(a: int, b: int) -> int:
    """Add two numbers.

    Args:
        a (int): The first number to add. (AI-drafted, unreviewed)
        b (int): The second number to add. (AI-drafted, unreviewed)
    """
    return a + b
```

**How to fix:** Check each labelled line against the code. `pycodecommenter review <path>` lets you accept a line (which removes the label), edit it, or skip it; `review --list` shows what is waiting.

---

## Summary Line Too Short

**Severity:** <span class="pcc-badge pcc-badge--info">INFO</span>
**Category:** `quality`

**What it checks:** The summary line (first line of the docstring) is fewer than 10 characters.

**Example violation:**
```python
def save():
    """Save."""
    ...
```

**How to fix:** Write a more descriptive summary (at least 10 characters).

---

## Duplicate Parameter Descriptions

**Severity:** <span class="pcc-badge pcc-badge--warning">WARNING</span>
**Category:** `quality`

**What it checks:** When a function has more than one parameter, all parameter descriptions in `Args:` must be unique. Copy-pasted descriptions are flagged.

**Example violation:**
```python
def copy(src, dst):
    """Copy a file.

    Args:
        src (str): Path to the file.
        dst (str): Path to the file.
    """
```

**How to fix:** Write a unique description for each parameter.

---

## Summary and Description Are Identical

**Severity:** <span class="pcc-badge pcc-badge--info">INFO</span>
**Category:** `quality`

**What it checks:** If the extended description (text between the summary and first section header) is identical to the summary line, the description is redundant.

**How to fix:** Either remove the description or expand it with additional detail beyond the summary.

---

## Related

- **[Python API](python-api.md)** — `DocstringValidator`, `ValidationReport`, `Severity` classes
- **[CLI Reference](cli-reference.md)** — `pycodecommenter validate` command and exit codes
- **[Recipes](recipes.md)** — using validation in CI/CD pipelines
