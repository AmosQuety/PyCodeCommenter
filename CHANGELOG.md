# Changelog

All notable changes to PyCodeCommenter will be documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [Unreleased]

### Fixed
- **`generate` no longer writes a file that doesn't parse when text contains
  quotes.** A `"""` in a `raise` condition, a returned expression, a default
  value, a comment or a `'''` docstring ended the new docstring early, as did a
  one-line class summary ending in `"`. A comment containing a Windows path
  such as `C:\Users` formed an invalid escape. A condition or default holding
  `"""` is now left out, an author's `"""` is escaped, and a comment holding
  `"""` or a backslash is not used (it stays in the code).
- **`generate` writes types as the code has them.** `tuple[int, ...]` became
  `tuple[int, any]`, `Literal['a', 'b']` became `Literal[a, b]`, and
  `Callable[[int], str]` became `Callable[any, str]`, even over a correct
  docstring. A value holding a triple quote or a backslash is written as `...`.
- **A documented type containing `)` or `:` is read correctly.** With
  `x (Annotated[int, Field(gt=0)]): ...`, `generate` replaced the author's
  description with a `TODO`, and a `:` inside a `Literal` return type garbled
  the `Returns:` line.
- **A parameter named `self` or `cls` on a `@staticmethod` is an ordinary
  parameter.** Both `validate` and `generate` used to treat it as the bound
  instance and dropped its documentation, so `generate` deleted an author's
  description and `validate` then reported nothing. Ordinary and class methods
  are unchanged. The shared helper is now `get_documented_parameters`
  (replacing `exclude_self_cls`).
- **`validate` now recognises `raise errors.ConfigError(...)`.** It missed a
  raise through a module attribute that `generate` already documented, so the
  "no Raises section" warning appeared only for the bare form. It also now
  agrees with `generate` about what a raise names: `raise err` (an instance
  already built) is no longer reported as raising "err", a warning `generate`
  could never clear.

- **`generate` no longer states a condition that an earlier `return` makes
  wrong.** With `if skip: return` above `if flag: raise ValueError()`, it wrote
  "If `flag`", although the exception needs `not skip and flag`. The same
  early `return` stopped a boolean function being described as "True if `expr`,
  otherwise False" when it can also return `None`. Both keep the
  `TODO(pycodecommenter)` marker instead.
- **An indented `Example:` or `Note:` under a parameter stays with that
  parameter.** `generate` used to read it as a new section and move it below
  `Returns:`. One indented deeper than the entries above it is now part of that
  entry (joined onto one line, like any other continuation). Headings such as
  `Returns:` and `Raises:` still start a section when their indentation is off,
  so their text is not lost. A heading quoted inside a `Note:` or `Example:`
  section stays there, even on its first line, and no longer replaces the real
  section's text.
- **A `Returns:` body that opens with `Note:`, `Example:`, `Warning:` and the
  like keeps that word.** It was removed as if it were a return type.
- **`validate` asks a generator for `Yields:` in both checks.** The `types`
  check still said "no Returns section" for `-> Iterator[int]` while the
  `returns` check correctly asked for `Yields:`.
- **A generator annotated `Iterator[int]`, `Iterable[int]`, `Generator[int, ...]`
  (or the async forms) now documents `int` under `Yields:`**, not the iterator
  type. An annotation that names no item type is ignored and the type is
  inferred from the `yield` statements.
- **A return description that opens with a Sphinx role is kept as written.**
  `` :class:`str` text `` used to become `` str: class:`str` text ``.
- **`Note:`, `Notes:`, `Example:` and `Examples:` sections after `Args:` are
  kept**, as their own sections after the generated ones, instead of being
  merged into the last parameter's description and deleted.
- **`None` outputs are treated alike.** A bare `return`/`yield` and an explicit
  `return None`/`yield None` give the same result in `generate` (`None.`, never
  an unresolved `NoneType` description) and in `validate` (neither asks for a
  Returns or Yields section). A generator that yields a value without a
  `Yields:` section is now told to add a `Yields:` section, not a `Returns:`
  one.

### Added
- **`validate` reports a documented type that contradicts the annotation**
  (warning, category `types`), for parameters and for the return value, as the
  README's "Type Consistency" check describes. Equivalent spellings agree
  (`List[int]` and `list[int]`, `Optional[int]` and `int | None`,
  `int, optional`). A type it cannot read, and generators' `Yields:`, are
  skipped rather than guessed at.

### Changed
- **Development tooling:** Ruff replaces Black and flake8 for formatting and
  linting (adding import sorting and bugbear checks), and mypy now
  type-checks the package in CI. Type errors it found were fixed; behaviour
  is unchanged.

## [2.6.1] - 2026-09-29

### Added
- **A Data and Privacy page** in the docs (`docs/data-and-privacy.md`): what
  `--ai-draft` sends, what the secret check leaves out, how consent works,
  where the hosted service and each provider send code, and where to report a
  problem. Linked from the README and the FAQ.

### Upgrade notes
- **Everyone is asked for hosted-AI consent again once.** The consent notice
  now says the hosted service forwards code to Google's Gemini API on a free
  tier, where Google may use it to improve its products, so
  `CONSENT_NOTICE_VERSION` is 3. CI jobs that use `--ai-draft` without
  `--yes-send-code-to-ai` will fail until someone agrees or the flag is added.

### Fixed
- **`--ai-draft` without a terminal no longer crashes at the consent prompt.**
  With no consent on file and nothing to read an answer from (CI, closed
  standard input) it raised `EOFError`; it now stops cleanly with "AI drafting
  needs your consent" and says to run in a terminal or pass
  `--yes-send-code-to-ai`.
- **The validator no longer asks for a `Returns:` section on a `-> None`
  function**, and allows one on an abstract method whose body only raises
  `NotImplementedError` (or is `...`).
- **Placeholder detection matches whole marker words.** `TODO`, `FIXME`,
  `XXX`, `HACK` and `TBD` are matched as whole uppercase words, and
  `Description of` only at the start of a line, so ordinary prose (such as
  "a description of the file") is no longer reported as a placeholder.
- **A wrapped `Args:` description is no longer split into a phantom entry.**
  A deeper-indented continuation line shaped like `word: text` was read as a
  new parameter; the validator then reported it as documented but missing
  from the signature, and regenerating a docstring dropped the author's
  continuation text. It now continues the entry above.

### Changed
- **New default models for Gemini and Anthropic.** Anthropic now defaults to
  `claude-sonnet-5-5` (asked for low effort) instead of
  `claude-haiku-4-5-20251001`, which Anthropic lists for retirement no sooner
  than 2026-10-15. Gemini now defaults to `gemini-3.8-flash`; if Google says it
  is unavailable to your key (not found, no access, or still failing after the
  SDK's retries) the request moves on to `gemini-3.5-flash-lite` and then
  `gemini-2.5-flash`, and stays on the one that worked for the rest of the
  run. A Gemini model you choose with `--ai-model` is never replaced. Nothing
  changes for the DeepSeek or OpenAI-compatible defaults.
- **OpenAI now defaults to `gpt-6-luna`** (about $0.1 / $0.5 per million
  input / output tokens) instead of the flagship `gpt-6-astra` ($10 / $50), and
  GPT-6 models are asked for low reasoning effort, since their default is
  medium and reasoning tokens are billed as output. A one-sentence docstring
  does not need the flagship.
- **The hosted-service consent notice is accurate about Google.** It now says
  the service does not store your code, forwards it to Google's Gemini API,
  and that Google handles it under its free-tier terms and may use it to
  improve its products. The old wording ("No source code is stored beyond the
  time it takes to process each request") implied no copy existed anywhere.
  `CONSENT_NOTICE_VERSION` is now 3, so everyone is asked again once.
- The package's own docstrings are complete: 0 validator findings and 100%
  docstring coverage (also counted with `--strict`). CI now checks
  formatting, lint and the package's own docstring quality on every push.
- The package ships a `py.typed` marker.

## [2.6.0] - 2026-09-27

The tool now states everything the code proves, keeps everything the author
wrote, and makes what's left easy to finish: optional AI drafting of the gaps
(hosted, or with your own key), a `review` command, and a summary at the end
of every run. Requires Python 3.10+.

Also includes follow-up work from a dogfooding audit run against the tool's own codebase
— every numbered finding in that audit is now closed.

### Changed
- **README and docs show real output.** The README opens with a real
  before/after (with and without `--ai-draft`) and the new commands. Two
  examples in the README and docs showed output the tool doesn't produce
  (invented parameter descriptions; an old TODO description paragraph);
  they now show the tool's actual output. Statements that the tool never
  uses AI now say "by default" and explain the opt-in. The AI section now
  also says how to set an API key (bash and PowerShell; `.env` files are
  not read), what a run costs, the hosted limit as a number, and that an
  AI label stays until a person accepts the line in `review`; the
  validation reference gained the `ai_draft` check.
- **NumPy- and Sphinx-style docstrings keep their style.** Regenerating
  used to convert them to Google style. Now gaps are filled in the
  docstring's own convention -- NumPy's dash-underlined `Parameters`/
  `Returns`/`Yields`/`Raises`/`Attributes` sections, or Sphinx's
  `:param:`/`:type:`/`:returns:`/`:rtype:`/`:raises:`/`:ivar:` fields --
  and new docstrings are still Google style. The parser now also reads
  NumPy `Yields`/`Attributes` and Sphinx `:yields:`/`:ivar:`/`:vartype:`,
  which were previously dropped.

### Added
- **`pycodecommenter review`** steps through what needs a person after
  `generate`: each AI-drafted line (accept, edit, skip), each `TODO` gap
  (fill, skip), and each comment a new docstring now repeats (remove only
  on an explicit yes; the default keeps it). Only docstring lines and
  approved comments change, and a file is saved only if it still parses
  with exactly the same code. `--list`, or running without a terminal,
  lists the items and changes nothing.
- **`generate` ends with a summary** of what it did: docstrings written,
  updated (author text kept) or already complete; details taken from the
  code; AI-drafted lines; docstrings taken from comments; and gaps left --
  followed by a suggested next step. Totals cover the whole run for a
  directory. Printed to stderr, so it never mixes with code on stdout.
- **A `#` comment block above an undocumented function or class becomes
  its docstring**: the first sentence as the summary, the rest as the
  description. It counts as the author's own text, so AI drafting never
  replaces it. The comment is left in place -- the tool never deletes
  code. Notes (`TODO`), tool directives (`noqa`, `type:`), commented-out
  code and section banners (blocks with a `# -----` line) are not used,
  and neither is a comment separated from the definition by a blank line.
- **`--ai-draft` fills every gap, not just the description.** A
  name-derived summary, parameters with a TODO or type-only description,
  an undescribed return value, and exceptions without a readable condition
  are drafted in one request per function, using the hosted service's new
  `/v2` endpoint. Author text and facts read off the code are never
  replaced. Every drafted line carries the `(AI-drafted, unreviewed)`
  marker and passes a safety check before it's written (no triple quotes,
  backslashes, placeholder or marker text). Drafts are kept on later runs,
  so regenerating costs no further requests.
- **Bring your own key**: `--ai-provider gemini|openai|anthropic|deepseek|
  openai-compatible` calls that provider directly with your key (read from
  `GEMINI_API_KEY`, `OPENAI_API_KEY`, ... or asked for, hidden), through
  its official SDK installed as an optional extra
  (`pip install "pycodecommenter[gemini]"`, `[openai]`, `[anthropic]`, or
  `[ai]` for all; Python 3.10+). Each provider has a default model
  (Anthropic: `claude-haiku-4-5-20251001`; Gemini: `gemini-2.5-flash`), printed at the
  start of every run; `--ai-model` chooses any other, and
  `--ai-base-url` points `openai-compatible` at Mistral, Groq, Ollama, etc.
- **Daily limit, then your own key**: the hosted service now allows 25
  drafts per caller per day. The CLI reports how many are left; when they
  run out mid-run, an interactive run asks whether to continue with your
  own key from that same function, and a CI run stops cleanly and says
  how to continue.
- **Consent per destination**: agreeing to send code to the hosted service
  no longer covers a provider you call directly, or vice versa.
  `--yes-send-code-to-ai` replaces `--yes-send-code-to-hosted-ai`, which
  still works as an alias.
- **`generate --output-dir PATH`** (§6): writes a fully-documented copy of
  a directory target's tree to `PATH`, mirroring each file's relative
  path, leaving the originals untouched — closing the exact gap that made
  `document_folder.py` necessary as a hand-rolled external script for the
  audit. Mutually exclusive with `--inplace`; rejected on a single-file
  target the same way `--output` is already rejected on a directory one.
- **Opt-in module-level docstring generation** (§2), for a module that has
  none at all: `PyCodeCommenter(include_module_docstrings=True)`, or
  `generate --include-module-docstrings` on the CLI. Off by default —
  unlike a missing function/class docstring, a missing module docstring
  would touch the output of nearly every input (any file/snippet with no
  module docstring, not just a `main.py`-shaped real project file lacking
  documentation entirely), so this stays behind an explicit flag, the same
  way `--inplace`/`--backup` already do for other consequential behavior.
  When enabled, the summary is derived from
  the file's name (via `from_file`) or a neutral placeholder (via
  `from_string`, which has no filename to go on), plus a real `Classes:`/
  `Functions:` listing of what the module defines when it defines
  anything — mirroring the `Attributes:`/`Methods:` pattern already used
  for classes. A module with an *existing* docstring is never touched:
  unlike function/class docstrings, this never attempts to merge into one,
  since module docstrings are far more free-form prose and reconstructing
  one risks corrupting it for no benefit.
- **`Raises:` entries state the condition when the code states it
  exactly** (new `code_facts.py`): a `raise` directly under a top-level
  `if` becomes ``ValueError: If `discount < 0`.``, one in the `else`
  branch ``If `x in ALLOWED` is false.``, one in a top-level `except`
  ``If `OSError` occurs.``, and an unconditional one in a function with
  no `return` ``Always.``. Nested, `elif`, in-loop, and over-long
  conditions keep the guess marker, since one clause can't state them
  exactly.
- **`bool` and `str` return types read off return expressions**:
  comparisons, `not`, `isinstance`/`hasattr`-style built-ins and
  `and`/`or` over booleans give `bool`; f-strings and `str` methods on a
  string literal (`" ".join(...)`) give `str`. A function with a single
  boolean return expression gets ``True if `expr`, otherwise False.``
  instead of a guess marker.
- **`--ai-draft` now drafts classes too.** Before, only functions were
  sent to the AI, so every class `Attributes:` entry and every
  "`<Name>` class." summary kept its TODO or type-only filler even with a
  perfect model. A class request carries an outline of the class (header,
  class-level fields, `__init__` in full, other methods as signatures);
  the same rules apply as for functions (only gaps, author text and facts
  never replaced, every line labelled, a declined value leaves its gap).
  Providers gain `draft_class_docstring`, which declines by default so
  existing providers keep working. The hosted service needs its new
  `/v2/draft-class-docstring` endpoint; against an older deployment classes
  simply keep their TODOs.
- **The run summary says why gaps are left.** After AI drafting it counts
  the parts the AI declined to write, the requests that failed, the
  functions and classes not tried because drafting stopped, and those not
  sent because their source looks like it holds a secret. It also reports
  documented arguments removed because their parameter no longer exists.
- **Know the cost first, and cap it.** For a directory, `--ai-draft`
  counts the requests it would make (nothing is sent to find out), prints
  `32 files, 121 functions and classes have gaps to draft`, and in a
  terminal asks `Continue? [y/N]` (default no). `--max-drafts N` caps the
  requests for the whole run.
- **Source that looks like a secret is never sent.** A function or class
  containing a private-key header, a well-known API key shape, a JWT, a URL
  with a password, or a literal assigned to a password/token/key-named
  variable is kept out of AI requests and keeps its deterministic
  docstring. The consent notices now say what is sent (function source and
  class outlines, comments included) and that likely secrets are left out;
  because that wording changed, consent is asked for once more.
- **Opt-in strictness.** `coverage --strict` counts only docstrings with no
  `TODO(pycodecommenter)` placeholder and no unreviewed AI line, so a
  project of generated stubs no longer reads as 100%. `validate
  --fail-on-todo` and `--fail-on-ai-draft` exit 1 on those issues. Defaults
  are unchanged.
- **A rate limit no longer ends a bring-your-own-key run at once.** A 429
  is waited out once (the response's `Retry-After`, 1-60 seconds, or 20
  without one, shown on the status line) before drafting stops.
- **`review` can accept a whole function's AI lines at once.** For a
  function with two or more AI-drafted lines, `review` shows its whole
  docstring and offers `A` to accept all of that function's remaining AI
  lines. It stops at the function boundary, and there is deliberately no
  file-wide or global accept, so removing the label still means a person
  read the text.
- **Live progress while drafting.** On a terminal, `--ai-draft` shows one
  status line per request (`[3/12] product_service.py - drafting
  create_product (hosted)`) and says when it is waiting out a rate limit,
  so a slow first hosted request no longer looks like a hang. Nothing is
  written when stderr is redirected or in CI.
- **A missing provider SDK is caught first.** The SDK is checked before
  the consent question and the key prompt, and the error prints the exact
  `pip install` command for the Python that is running (the tool never
  runs pip itself). When the hosted limit hands over to your own key and
  that provider can't be used, you are asked again until one works or you
  type `skip`.

### Changed
- **`Methods:` is no longer generated for classes.** It isn't a standard
  Google-style section (the validator already reported it as
  non-standard), every public method carries its own docstring, and the
  generated entries were guess markers only. An author's own `Methods:`
  section is kept; entries left over from earlier runs are removed.

### Fixed
- **`*args` and `**kwargs` drafts were dropped** when a model answered
  under `layers` instead of `*layers`; the unstarred name is now accepted
  as a fallback, so those parameters stop keeping filler text.
- **`True if `bool(x)`, otherwise False.`** now reads
  `True if `x`, otherwise False.`; the redundant wrapper is not repeated.
- **A class with no attributes got a docstring ending in a blank line.**
  It is now one line (or summary, description and closing quotes).
- **An attribute assigned from a typed parameter was documented as `Any`.**
  It takes the parameter's type.
- **AI setup errors printed to stdout** (declined consent, missing key or
  SDK); they go to stderr like every other AI message.
- **Class `Attributes:` listed names that are not attributes.** An
  `__init__` argument was documented even when `__init__` never stored it
  (for example one only passed to `super().__init__`), and one stored under
  another name appeared under both. An argument now counts only if
  `__init__` assigns `self.<name>`.
- **`(default: unknown)` for defaults the code shows.** A default such as
  `Priority.MEDIUM` or `DATA_FILE` is now shown as written; one over 40
  characters is left out of the line instead of guessed.
- **`Path to the .` for a parameter named `path`.** It now reads "Path to
  the file or directory".
- **A bare `null.` paragraph from AI drafts.** A drafted value that is only
  `null`, `none`, `n/a`, `nil` or `undefined` is declined, so the gap keeps
  its TODO instead of receiving junk text.
- **`generate <dir> --output-dir <dir>/out` processed its own earlier
  output** on the next run (`out/out/...`). The output directory is now
  excluded from what is collected.
- **Consent prompts could be invisible, leaving `generate` waiting.**
  With the patched code going to stdout (`generate app.py > out.py`), the
  consent question went into `out.py` too. Prompts and status messages now
  go to stderr; stdout carries only generated code.
- **Escape sequences in existing docstrings were rewritten, and could
  break the file.** Existing docstrings were read as their *value*, so a
  written `\n` came back as a real line break on every run -- and escaped
  quotes (`\"\"\"`) came back as a real `"""`, ending the docstring early
  and producing a file that no longer parses. Docstrings are now read from
  their source text, escapes kept as written, and a raw string keeps its
  `r` prefix.
- **An author's `__init__` summary was replaced** with "Initialize the
  class."; that text is now only used for an `__init__` with no docstring.
- **Text from an earlier run was treated as author text**, so its TODO
  markers and type-only filler (`float value.`) could never be improved --
  including by `--ai-draft` on a file generated before it existed. The
  generator now recognises its own earlier output and regenerates it.
- **Defaults were stated twice** (`Default is 3. (default: 3)`); the
  `(default: ...)` suffix is now the only mention.
- **`raise NotImplementedError` (no parentheses) got no `Raises:` entry.**
  A bare raise of a built-in exception, or of a name following the
  exception-class convention (`ConfigError`), is now documented; `raise
  err` (an instance) still isn't guessed.
- **Regeneration overwrote author-written `Raises:`, `Attributes:` and
  `Methods:` text.** An author's exception and attribute descriptions
  were replaced with guess markers (or inferred filler) on every run, and
  a hand-written `Methods:` section was deleted, so running the tool on a
  fully documented file made it less documented. `DocstringParser` now
  parses Google, Sphinx (`:raises X:`) and NumPy `Raises` entries, and
  Google `Attributes:`/`Methods:`, and the generator carries them forward.
  Exceptions or attributes the author documented but the code doesn't
  raise/assign directly (propagated exceptions, class constants) are kept.
- **Name inference matched "count"/"num" inside other words**:
  `discount` became "Number of dis." and `country` "Number of try.".
  Matching is now by whole word.
- **Untyped class attributes were shown as `(any)`** while the same
  parameter in `Args:` showed `(Any)`.
- **CRLF files were silently normalized to LF on every generation run**
  (§3), even on files with zero docstring changes — turning a
  documentation PR on a CRLF file (common on projects with Windows
  contributors) into a full-file line-ending diff. `from_file`/
  `from_string` now detect and remember the source's newline convention,
  normalizing to `\n` only for internal processing; `get_patched_code()`
  restores the original convention at the final output boundary. The CLI's
  `--inplace`/`--output`/`--output-dir` reads and writes now use
  `newline=""` too, so the before/after comparison isn't fooled by
  universal-newlines translation and a CRLF file isn't double-translated
  to `\r\r\n` on write on Windows.
- **An unexpected exception mid-generation silently discarded a real,
  existing docstring** (§5), replacing it with the unhelpful literal
  `"""Error generating docstring."""` — a `document_folder.py`-style
  driver script's own `[OK]`/`[FAIL]` reporting would never see this,
  since the failure was per-function, not per-file. `_generate_function_
  docstring`/`_generate_class_docstring` now fall back to the original
  docstring when one existed, matching the fallback discipline this file
  already uses for a libcst parse failure elsewhere. Unobserved in
  practice before this fix (the audit flagged it as a latent risk, not an
  encountered bug), so verified by forcing a real exception directly
  rather than against a naturally-occurring repro.
- **`__init__` was the one function still getting fixed boilerplate
  description text on every constructor**, regardless of what the class
  does (`"Initialize a new instance."`, ten times across this project's
  own source alone) — inconsistent with the "no placeholder paragraph"
  principle already applied to every other function earlier in this
  thread. `__init__`'s description now follows the same rule as
  everywhere else; only the summary line (`"Initialize the class."`)
  stays fixed, since the generic name-derived fallback would produce
  `"Init."` for `__init__`, which reads worse than what it would replace.
- **A `@property`'s getter/setter/deleter were listed three times under
  one name in a class's `Methods:` section** (§1.8), with no indication
  which was which. The `Methods:` list was built from every non-private
  method in the class body with no deduplication — but a setter/deleter's
  decorator (`<property_name>.setter`/`.deleter`) is only valid Python
  when it rebinds the exact same name as the property, so any duplicate
  name here is always one property's accessor trio, never two distinct
  methods. Fixed: the method-name list now dedupes via `dict.fromkeys()`,
  preserving first-seen order.
- **The validator false-flagged its own honest output on `Returns`/
  `Yields`** (§1.6). `check_return_documentation` treated any non-empty
  parsed `Returns:` text as a claim of a real return value, so every void
  function documented with the generator's own honest `Returns:\n
  None.\n` convention was flagged "has Returns section but doesn't return
  a value" — a `generate` → `validate` CI pipeline produced spurious
  warnings on its own freshly generated, correct output. A real generator
  got the identical false positive, because the check only recognized
  `ast.Return`, never `ast.Yield`/`ast.YieldFrom` — a generator's genuine
  yielded value was invisible to it. Fixed: the output-value scan now
  includes `yield <value>`, and the literal `"None."` sentence no longer
  counts as "claims a return value." On the audit's own dogfood fixture,
  this dropped the validator's `returns`-category issue count from 5 to 0
  with no new categories introduced.
- **NumPy `Raises` sections corrupted the merged docstring, and did so
  worse after `Raises:` generation was added** (§1.3). An unrecognized
  NumPy `Raises` section used to be folded into the free-text
  `description`, producing malformed output (no longer valid Google or
  NumPy style — it lost its `------` underline without gaining a `:`, and
  floated above `Args:`/`Returns:`). Once real `Raises:` generation
  existed (see Tier 2a below), regenerating a file with this shape
  produced *two* disagreeing Raises blocks: the stale, malformed leftover,
  and a correct, freshly-generated one naming the same exception.
  `docstring_parser.py`'s NumPy `Raises` handling now discards the body
  entirely, matching the design already used for the Google-style
  `Raises:` header: the exception class is always recomputed fresh from
  the function's actual `raise` statement, so there's nothing to merge
  back in.
- **String forward-reference type annotations (`-> "ClassName"`) resolved
  to `Any` instead of the named type** (§1.4). `type_analyzer.py`'s
  `get_annotation_type` handled `ast.Constant` only for the `None`
  annotation; any other constant -- i.e. any quoted forward reference, PEP
  484's way of naming a type not yet defined at the annotation's point in
  the source -- fell through to `"any"`. This hit the tool's own public
  API: `PyCodeCommenter.from_string`/`from_file` both declare `->
  "PyCodeCommenter"` (the standard fluent-builder self-return pattern) and
  got `Returns: Any: ...` instead of `Returns: PyCodeCommenter: ...`. Also
  affects any self-referencing factory/builder method (confirmed on
  `OrderProcessor.empty(cls, ...) -> "OrderProcessor"` and
  `Coordinates.distance_to(self, other: "Coordinates")` in the audit's own
  fixture) and resolves correctly nested inside a generic too (e.g.
  `Optional["ClassName"]`), since the fix is in the same recursive
  `get_annotation_type` call every subscript/union branch already goes
  through.
- **`generate` was not idempotent: regenerating on already-patched output
  compounded without bound.** Every rerun on a file with a defaulted
  parameter appended another copy of `" (default: ...)"` onto that
  parameter's Args: line (`rate (float): float value. (default: 0.1)` →
  `... (default: 0.1). (default: 0.1)` → `... (default: 0.1). (default:
  0.1). (default: 0.1)`, unbounded), and a niladic function's `Returns:
  None.` became `Returns: None: None.` on the very next regeneration.
  Root cause: `DocstringParser` re-parses the tool's own previously
  generated Args-line suffix and bare `"None."` return sentence back as if
  they were free-form author text, and `commenter.py` re-wrapped them
  instead of recognizing its own prior output — the same defect shape as
  the `Raises:`/NumPy-`Returns:` merge bugs above, for two more
  tool-generated literals. Pre-existing; reproduces identically on the
  untouched pre-Tier-2a checkout. Fixed: a new
  `_strip_own_default_annotation` (`commenter.py`) strips *any* trailing
  `" (default: ...)"` suffix from a re-parsed parameter description before
  deciding what to append — unconditionally, not only when it happens to
  match the parameter's current default, since the append immediately
  below always re-adds the correct, current one regardless. (An earlier
  version of this fix matched only the current value, which left a gap:
  editing a parameter's default in source between `generate` runs — a
  normal workflow — left the stale suffix in place alongside a freshly
  appended current one, the same compounding failure via a legitimate edit
  instead of a bare rerun.) The bare `"None."` return sentence is now
  recognized and treated as absent (not real preserved text) before the
  existing-description merge branch runs — falling through correctly to a
  fresh guess marker if the function has since been edited to actually
  return a value, rather than keeping the stale text forever. Verified
  stable across 4 consecutive regeneration passes — including across a
  changed default value — and on the full
  `docstring_generation_fixture.py`.
- **Generation injected an unwanted `TODO(pycodecommenter): describe`
  paragraph into docstrings that were already complete.** `commenter.py`'s
  `_generate_function_docstring`/`_generate_class_docstring` treated "no
  free-text description paragraph was parsed" as "a description is
  missing," even when a docstring's summary + `Args:` + `Returns:` was
  already complete by design (a normal, common Google-style shape with no
  separate prose paragraph). Merging into `slugify`'s own already-correct
  docstring — used as the maintainer's own "leave this alone" regression
  fixture — reproducibly injected the placeholder instead of leaving the
  docstring untouched. Fixed: the description slot is now only ever filled
  with real parsed text; it's left empty otherwise, whether or not a prior
  docstring existed. (A fresh, never-documented function's summary line is
  itself just derived from the function's name, so a second "nothing to
  add" paragraph immediately below it added no information beyond what the
  summary already didn't have — this now no longer appears either. Per-field
  placeholders — `Args:`/`Returns:`/`Attributes:`/`Methods:` entries with no
  other source of truth — are unaffected.)
- **A hand-wrapped summary sentence spanning multiple physical lines got
  split at the wrap point.** `DocstringParser.parse()` took only the docstring's
  first physical line as "the summary," so any existing docstring whose
  summary sentence wrapped across two or more lines (common style throughout
  this project's own source, e.g. `param_utils.py`'s `_walk_until`) had its
  second line treated as a separate description paragraph — severing the
  sentence mid-thought. Fixed: the summary is now the whole first paragraph
  (every physical line up to the first blank line or a recognized section
  header), joined back into one line.

### Added
- **Class `Attributes:` descriptions now go through the same
  `infer_description()` pipeline `Args:` already uses**, instead of an
  unconditional `TODO(pycodecommenter): describe` for every attribute.
  `OrderProcessor.customer_id` now reads "Unique identifier for the
  customer." instead of a guess marker; an attribute with no matching
  name/type signal (e.g. `ConfigError.original`, typed
  `Optional[Exception]`) still correctly gets the guess marker.
- **Functions that `raise` now get a `Raises:` section naming the exception
  class.** Previously the generator only ever wrote `Args:`/`Returns:`/
  `Yields:` — even for a function whose body raised, which meant running
  `validate` against the tool's own generated output flagged its own
  docstrings ("Function raises exceptions {'ValueError'} but has no Raises
  section"). The exception *class* at a `raise SomeError(...)` site is a
  literal token in the source (a fact); only *why*/*when* it's raised is
  unknowable from the AST, so that part is still an explicit
  `TODO(pycodecommenter): describe when this is raised.` marker. A bare
  `raise` (re-raise) and `raise err` (an already-constructed instance) are
  correctly skipped rather than guessed, since neither lets the exception
  class be read off the raise site without data-flow analysis.
  `docstring_parser.py` also now recognizes `Raises:` as a real Google-style
  section header (it previously didn't), so re-running `generate` on
  already-Raises-documented output doesn't glue the Raises block onto the
  `Returns:` text above it — the same corruption shape as the pre-existing
  NumPy-`Raises` bug, now pre-empted for this new section too.
- **`inference.py`'s name-pattern vocabulary widened**: `id`/`*_id`,
  `name`/`*_name`, `key`/`*_key`, `index`/`idx`, `config`/`configuration`/
  `settings`/`options`, `result`/`output` now produce a real, specific
  description (e.g. `customer_id` → "Unique identifier for the customer.")
  instead of falling through to the generic type-only fallback or the
  guess marker. Existing, more specific rules (`*_path`, `is_`/`has_`/
  `can_`, `count`/`num`) keep priority — the new rules are checked last and
  never shadow them.

## [2.5.0] - 2026-09-05

### Added
- `--version` flag on the CLI, printing the installed version and exiting 0.

### Fixed
- **`validate`'s exception/return checks misattributed a nested function's
  `raise`/`return` to the outer function.** `check_return_documentation` and
  `check_exception_documentation` used a raw `ast.walk(func_node)`, which
  descends into nested `def` bodies — a closure or helper function's own
  `raise`/`return` produced a false-positive WARNING on the *enclosing*
  function. `commenter.py` already had the fix for the identical bug class
  (`_walk_function_body`, used by `_is_generator`/`_get_return_type`) but it
  was never shared with `validator.py`. Both now share
  `param_utils.walk_own_scope`.
- **`_get_class_attributes` had the same class of bug, twice.** A `self.x =
  ...` assignment inside a *class* nested within `__init__` was
  misattributed to the outer class's `Attributes:` section (fixed with a
  new `param_utils.walk_skipping_nested_classes`, which — unlike
  `walk_own_scope` — still descends into nested *functions*/closures, since
  those legitimately share the enclosing `__init__`'s own `self`). Separately,
  `__init__`'s own parameters were read directly from `func_node.args.args`
  instead of the shared `get_all_parameters()`/`exclude_self_cls()`
  primitive, so keyword-only params and `**kwargs` got `(any)` in the
  `Attributes:` section instead of their real type — inconsistent with the
  correct type already shown for the same parameter in the `Args:` section
  a few lines below.
- Negative-number default values (e.g. `x=-1`) rendered as
  `(default: unknown)`. `ast` represents a signed numeric literal as
  `UnaryOp(USub, Constant(...))`, not a single `Constant` — `_get_default_value`
  only handled the latter.
- `pycodecommenter coverage <file>` crashed with a raw traceback (instead of
  a clean error and exit 1) when the target file couldn't be parsed or
  didn't exist. `CoverageAnalyzer.analyze_file()` had no error handling
  around its own `open()`/`ast.parse()`, unlike `analyze_directory()`'s
  per-file wrapping; `generate`/`validate` already handled this case
  gracefully for a single file.

### Removed
- `parameter_descriptions.py`, a hardcoded dictionary of parameter
  descriptions keyed to ~17 exact function names (`calculate_area`,
  `send_email`, `connect_to_database`, etc.), consulted ahead of the
  general rule-based inference in `inference.py`. It never generalized
  beyond those exact names and fell through safely regardless — removed in
  favor of `inference.py` alone. A function whose name and parameter
  exactly matched one of those entries will now get
  `TODO(pycodecommenter): describe` for that parameter instead of the old
  canned sentence, same as any other parameter `inference.py` has no
  signal for.

## [2.4.0] - 2026-08-24

### Added
- New shared `PyCodeCommenter/param_utils.py` primitive
  (`get_all_parameters`/`exclude_self_cls`), fixing five independent blind
  spots where positional-only params, keyword-only params, `*args`/`**kwargs`,
  and dataclass/self-assigned class attributes were silently invisible to
  both docstring generation and validation — all three sites that inspected
  a function's parameters (the generator's Args-writer, and two validator
  checks) previously rebuilt that list from `func_node.args.args` alone.
- Generator functions (containing a `yield`) now get a `Yields:` section
  instead of an incorrect `Returns: None`.
- `--badge-output PATH` flag on `pycodecommenter coverage` (and the
  underlying `coverage.shields_badge_dict()`), emitting a shields.io
  endpoint-badge JSON file for the coverage percentage.
- CI now runs the full test suite, including `inference.py`'s doctest
  examples, on every push/PR against `main`
  (`.github/workflows/tests.yml`, new; matrix over Python 3.9-3.12).

### Changed
- README repositioned to be explicit that generated prose the tool can't
  extract from the AST is a marked placeholder needing review, not finished
  documentation, and to name related tools (pydoclint, interrogate) instead
  of implying PyCodeCommenter is alone in this space. The Roadmap's
  AI-generation item was replaced with a struck-through line plus a warning
  block spelling out the draft-and-review-only constraint, so it can't be
  misread as an open, unclaimed feature.

### Fixed
- Guessed (as opposed to AST-extracted or preserved) docstring content is now
  marked with `GUESS_MARKER = "TODO(pycodecommenter): describe"` instead of
  being presented as finished prose. This string is already in
  `validator.py`'s placeholder blacklist, so generated output with
  unresolved guesses now fails the tool's own quality check instead of
  silently passing it.
- `_get_class_attributes` now also picks up `self.x = ...` assignments
  anywhere in `__init__`'s body (not just `__init__`'s own parameters) and
  class-level `AnnAssign` fields (covers `@dataclass`-style classes with no
  `__init__` written in source).
- `@classmethod`-decorated functions no longer document `cls` in the
  generated Args section (the generator only excluded `self`; the validator
  already excluded both).
- **Python 3.9 import crash in `config.py`.** A live (non-deferred)
  `Exception | None` default-argument annotation needs Python >=3.10 —
  `type.__or__` for builtin/exception types doesn't exist on 3.9, so
  evaluating it at class-definition time (import time) raised `TypeError:
  unsupported operand type(s) for |: 'type' and 'NoneType'`. Since `cli.py`
  imports `config.py`, this broke collection for the entire test suite on
  3.9. Pre-existing since v2.1.0 (2026-06-10), roughly three months before
  this release — caught by this release's own new CI matrix (see above) on
  its first real run. Fixed with `Optional[Exception]` plus `from
  __future__ import annotations`, matching the guard `inference.py` already
  uses for its own `str | None` usage.

## [2.3.0] - 2026-08-22

Follow-up work from an internal engineering audit,
plus a documentation-fidelity pass (Phase 6) found during pre-release review.

### Breaking Changes
- **Minimum Python version raised from 3.8 to 3.9.** `pyproject.toml`'s
  `requires-python` is now `>=3.9`; the `Programming Language :: Python :: 3.8`
  classifier was removed. This was forced by the new `libcst` dependency (see
  below), whose current release requires Python >=3.9. **Any user still on
  Python 3.8 will no longer be able to install new releases of this package.**

### Added
- **New runtime dependency: `libcst>=1.1`.** `get_patched_code()` (the code
  that inserts/updates generated docstrings) was rewritten to apply edits via
  libcst's concrete syntax tree instead of line-number arithmetic on raw
  source text. This is a hard dependency, not optional — installing
  `pycodecommenter` now also installs `libcst`.
- `generate` and `validate` CLI commands now accept a directory as well as a
  single file, recursively collecting `.py` files (mirroring `coverage`'s
  existing directory support).
- `--fail-below THRESHOLD` flag on the `coverage` CLI command; exits 1 when
  coverage is below the threshold.
- `.pycodecommenter.yaml` config is now actually read by the CLI: its
  top-level `exclude` list defaults `-e/--exclude` on all three subcommands,
  and `coverage.threshold` defaults `--fail-below`. Both remain overridable
  by explicit CLI flags. (Previously `config.py` existed but nothing called it.)
- NumPy-style docstrings (`Parameters`/`Returns`/`Raises` with dash-underlined
  headers) are now parsed as input, alongside Google and Sphinx style.
  Sphinx-style input also gained `:type name: TYPE` support.

### Fixed
- **One-line function/class definitions could corrupt the file when patched.**
  `def foo(): return 1` (body on the same physical line as the `def`) would
  have its generated docstring inserted *before* the `def` line instead of
  inside the function, producing a `SyntaxError`. Every one-liner shape
  reproduced this: `pass`, `return`, multiple `;`-separated statements,
  `async def`, and one-line `class` bodies. Fixed by the libcst rewrite above,
  which converts a one-liner body to a proper indented block before inserting.
  (This is a different, narrower bug than the "multi-line signature
  corruption" originally suspected from the audit — see Notes below.)
- `PyCodeCommenter.validate()` now passes the real file path to the validator
  instead of a hardcoded `None`, so validation report locations show the
  actual file (e.g. `src/api.py:12:my_func`) instead of `code:12:my_func`.
- `PyCodeCommenter.check_coverage()` now uses the real file path instead of
  the leaked `"<string>"` placeholder.
- `docstring_parser.py`: multi-line `Args:` parameter descriptions in an
  *existing* docstring being re-parsed were silently truncated unless the
  continuation line was indented by exactly 8 spaces. Any other indentation
  (including 4 spaces — the same indent this project's own generator uses)
  lost the continuation text on merge. Now any non-blank continuation line is
  recognized regardless of indentation depth.
- `generate`/`validate` directory mode's default exclude list
  (`__pycache__`, `.git`, `.venv`, `venv`, `env`, `.eggs`) missed common
  vendor/build directories and used raw substring matching, causing two real
  problems: `environment_config.py` was silently skipped (`"env"` is a
  substring of `"environment"`), and files inside `.tox/.../site-packages/`
  were *not* skipped — with `generate --inplace`, writing generated
  docstrings into vendored third-party source. Expanded the default list
  (added `.tox`, `.nox`, `__pypackages__`, `site-packages`, `build`, `dist`,
  `.egg-info`, `.mypy_cache`, `.pytest_cache`, `node_modules`) and switched
  to exact-path-component matching. `coverage`'s directory mode had the same
  two problems independently (a separate, duplicated exclude list) and is
  fixed the same way, plus a related bug: passing any custom `--exclude`
  pattern previously replaced its default list entirely rather than adding
  to it, silently losing `.venv`/`.git` protection.
- A parameter's documented type (e.g. `x (int):`) was silently downgraded to
  `x (any):` on regeneration whenever static type inference had nothing to
  work with (no annotation on the parameter) — the type was parsed out of
  the existing docstring but never stored or consulted. A real static
  annotation still always wins; the docstring-parsed type is now used as a
  fallback instead of being discarded.
- An existing NumPy-style docstring was not recognized as such, so its
  entire body was treated as free-text and a fresh, auto-generated
  Google-style `Args:`/`Returns:` section was appended underneath it —
  documenting the same parameter twice, in two styles, in one docstring.
- Generated filler text for dunder methods (e.g. `__init__`) rendered with
  broken spacing — `"Original of the   init  ."` — because
  `name.replace('_', ' ')` turns every underscore into a space, including
  the leading/trailing pair(s) dunder names have.

### Changed
- `ValidationStats.infos` renamed to `.info` (matches the existing `"info"`
  key in JSON/markdown output). `.infos` remains available as a
  backward-compatible property alias.

### Notes
- Two "CRITICAL" bugs originally suspected from the audit — corruption on
  multi-line function signatures, and a line-shift bug when patching multiple
  functions in one file — were investigated and do not reproduce against this
  version or the pre-libcst version; both were verified directly against the
  audit's own examples plus additional stress tests. No code changes were
  made for either.
- A third suspected bug — `ast.walk()` double-counting nested
  functions/classes in `validate_all()`'s stats — also does not reproduce;
  `ast.walk()` visits every node exactly once regardless of nesting depth.
  `validator.py`'s counting logic is unchanged.
- PEP 604 union rendering (`int | str` currently renders as `Union[int, str]`
  in generated docstrings, per `type_analyzer.py`) was identified as a real,
  minor issue but deliberately deferred: fixing it breaks
  `test_type_analyzer.py::test_union_annotation`, which asserts the old
  `Union[...]` output, and no test-file changes were in scope for that part
  of the work.

## [2.2.0] - 2026-07-12

### Added
- **Decorator-aware validation** — `@property` setter and deleter variants no longer produce false-positive
  "missing Returns section" warnings. `@classmethod` (`cls`) and `@staticmethod` were verified already correct.
- **`--output-format json`** flag on both `validate` and `coverage` subcommands. Prints machine-readable
  JSON to stdout; text output is completely unchanged.
- **`ValidationReport.to_dict()`** updated to spec-compliant shape: `stats.total`, `stats.info`,
  `stats.coverage_percentage`; issues now include `line` (integer), `severity` (uppercase), `check`, `message`.
- **`_has_raises_section()` helper** in `validator.py` — recognises `Raises:` (Google), `Raises\n`
  (bare header), and `:raises ` (Sphinx, trailing space prevents false matches).
- **`llms.txt`** file at repo root — AI agent and LLM crawler discovery file.
- **SEO/AEO optimisation** — keyword-rich README, PyPI classifiers/keywords, per-page meta tags on all
  doc pages, JSON-LD `SoftwareApplication` schema on docs homepage.

### Changed
- `test_validation.py` rewritten from script-style to proper pytest (17 tests, all pass).
- `pyproject.toml` keywords expanded to 20 terms; classifiers expanded with `Code Generators`,
  `Libraries :: Python Modules`, `Environment :: Console`, `Operating System :: OS Independent`.
- `mkdocs.yml` enriched with `site_author`, explicit `language: en`, `navigation.indexes`,
  `search.share`, `toc.follow`, and `meta` markdown extension for per-page SEO tags.

## [2.0.0] - 2026-01-25

###  Major Release - Complete Rewrite

#### Added
- **Comprehensive Validation System** - 6 types of documentation checks
- **Coverage Analysis** - Project-wide documentation metrics
- **Modern Type Support** - PEP 604 unions, PEP 585 generics
- **Async Function Support** - Full support for `async def`
- **Multiple Export Formats** - JSON, Markdown, console output
- **Smart Docstring Parsing** - Preserves existing documentation
- **Structured AST Traversal** - NodeVisitor pattern for reliability
- **Professional Reporting** - Actionable error messages with suggestions
- **CI/CD Ready** - Easy integration with pipelines

#### Changed
- Replaced basic type inference with comprehensive `TypeAnalyzer`
- Improved docstring generation with better templates
- Enhanced error handling with proper logging
- Better handling of edge cases and malformed code

#### Fixed
- Duplicate `_infer_type` methods consolidated
- Brittle patching logic made robust
- Import resolution issues
- Unicode/encoding handling

#### Breaking Changes
- Minimum Python version: 3.8+
- Some internal APIs changed (public API remains compatible)

## [1.0.0] - Earlier Version

- Basic docstring generation
- Template-based descriptions
- File and string input support
