---
lat:
  require-code-mention: true
---
# Tests

This file defines a small, high-signal test slice that anchors the initial lat.md setup to behavior the project should keep stable.

## CLI input resolution

These tests lock down how the CLI chooses among competing input sources so callers get deterministic behavior instead of surprise precedence games.

### URL input takes priority

When both URL and string inputs are present, the CLI should read from the URL first so the documented source precedence remains stable.

### Explicit empty string rejects piped stdin

An explicitly empty `--string` value should fail string validation instead of silently selecting piped stdin, preserving the caller's chosen source.

### Explicit empty URL rejects piped stdin

An explicitly empty `--url` value should fail URL validation instead of silently selecting piped stdin, preserving the caller's chosen source.

### Explicit empty file path rejects piped stdin

An explicitly empty positional path should fail with an empty-path error instead of silently selecting piped stdin, preserving the caller's chosen source.

### Boolean flags toggle in both directions

Every boolean conversion flag can enable, disable, and re-enable its option, and the last occurrence wins, so scripts can override an earlier flag instead of passing a no-op.

### Dash argument reads stdin

When the positional input is `-`, the CLI should read stdin instead of trying to open a file literally named `-`.

## Input readers

These tests verify the concrete reader helpers against realistic source behavior so parsing and error wrapping stay aligned with production use.

### File reader distinguishes unreadable files from invalid JSON

A file that cannot be opened reports a read failure, while a file whose content does not parse reports invalid JSON, so callers can tell the two apart from the message.

### Invalid JSON errors include the decoder position

Malformed file, string, and URL input carry the decoder's line and column in the wrapped error, so the CLI can say where the document breaks instead of only that it is invalid.

### Readers accept a UTF-8 byte order mark

File, URL, and string input that starts with a UTF-8 byte order mark parses normally, because Windows tools write that prefix by default and it carries no data.

### URL reader uses real HTTP and wraps failures

URL input should read valid JSON over HTTP and wrap status, network, and decoding failures in `URLReadError`.

### URL reader rejects unsafe destinations

URL input should reject unsupported schemes, embedded credentials, and private or link-local targets unless a trusted library caller explicitly opts into private-network access.

### URL reader limits decoded response size

URL input should stop reading once the decoded response exceeds its configured limit so compressed or oversized remote content cannot exhaust process memory.

### URL reader bounds encoded response size

Compressed URL input should honor valid `Content-Length` values and cap undeclared encoded bytes so network I/O remains bounded independently of decoded output size.

### URL reader requires a boolean private-network opt-in

Private-network access should require an actual boolean so truthy strings or numbers cannot silently disable destination validation.

### URL reader wraps invalid Unicode hostnames

Malformed IDNA hostnames should raise `URLReadError` so hostname encoding failures preserve the public URL-reader error contract.

### URL reader pins validated DNS addresses

Public URL reads should connect to a validated resolved address while preserving the original Host header and TLS hostname so DNS rebinding cannot redirect the connection.

## CLI output

The CLI writes the same text whether it targets stdout or a file, so redirecting stdout and passing `-o` produce byte-identical results.

### Stdout and file output are identical

Both destinations receive the document followed by exactly one newline; pretty output already ends with one and compact output gains one.

### Explicit empty output path fails

An explicit empty `-o` or `--output` argument should fail without writing XML to stdout, preserving the caller's choice of output destination.

## CLI failure messages

These tests verify common command-line failures return short messages that name the broken input source and point users at the next valid action.

### No input is actionable

Running the CLI without JSON should fail with a message that tells users to pass a file, stdin, string, or URL instead of only reporting a generic error.

### Invalid file JSON names the source

Malformed JSON read from an existing file should mention that file path so users can distinguish file parsing failures from missing-file, string, stdin, or conversion failures.

### Empty file path names the empty source

An explicitly empty positional path should report an empty-path error rather than a confusing missing-file message naming nothing.

### No-input guard stays total if exit helper is bypassed

The CLI no-input branch should still fail loudly with its internal assertion if the exit helper is replaced during tests or embedding, so the control flow cannot fall through silently.

## Performance benchmarks

These tests pin the benchmark script configuration rules so contributors can rerun published measurements without inheriting one machine's filesystem layout.

### Benchmark script derives interpreter paths from configurable uv base dir

The multi-interpreter benchmark should derive default interpreter paths from `JSON2XML_UV_PYTHON_DIR` so the documented uv layout stays portable across machines.

### Benchmark script lets explicit interpreter env vars override uv defaults

The multi-interpreter benchmark should let per-interpreter environment variables override uv-derived defaults so unusual local layouts remain runnable without editing the script.

### Moved benchmark scripts retain repository-relative paths

Benchmark scripts stored under `benchmarks/` should resolve package metadata and example fixtures from the repository root while keeping generated benchmark environments inside the benchmark directory.

### Security benchmark payloads stay deterministic

The public-wrapper benchmark should build the documented small and index-derived nested record payloads exactly so reruns use identical inputs without an external random seed.

### Security benchmark schedule yields 68 samples

The public-wrapper benchmark should run mirrored ABBA and BAAB worker orders with 17 samples per worker, yielding 68 balanced observations for each revision and cell.

### Security benchmark covers every published cell

The public-wrapper benchmark should retain the documented small, 100-record, and 1,000-record loop counts in default, compact, and pretty modes.

### Security benchmark subprocess commands stay structured

Every harness subprocess should use an inline argv list with shell parsing explicitly disabled so dynamic values cannot become command syntax and static security audits can verify the boundary.

## Conversion behavior

These tests pin the XML shapes that matter most for interoperability, especially the modes that intentionally diverge from the default serializer.

### Rust backend loader refuses unusable builds

The loader binds `json2xml_rs` only when it is importable, exports the payload gate, and rejects XML 1.0 forbidden characters; every other outcome leaves the Python serializer in charge.

### Outdated Rust backends stay disabled

An optional Rust accelerator is eligible only when its escape helper rejects XML 1.0 forbidden characters, preventing an older wheel from bypassing the Python serializer's validation.

### XPath format adds functions namespace

XPath mode should emit the W3C XPath functions namespace and typed child elements so downstream consumers receive standards-shaped XML.

### XPath format wraps root scalars

XPath mode should wrap root scalar payloads in a namespace-qualified map so the output remains a single well-formed XML document.

### Item-wrap false repeats parent tag

Disabling item wrapping should repeat the parent element name for primitive list items instead of producing nested `<item>` tags.

### Default xml namespaces stay empty

Calling `dicttoxml` without `xml_namespaces` should preserve the legacy root output and avoid adding namespace declarations or `xsi:` attributes implicitly.

### Explicit xml namespaces emit schema attributes

Supplying namespace prefixes and an `xsi` mapping should emit the expected `xmlns:*` declarations plus supported schema attributes without mutating the caller input.

### Xml namespace inputs are not mutated across calls

Reusing one `xml_namespaces` mapping across multiple `dicttoxml` calls should return identical XML each time so namespace declarations never accumulate on the shared dict.

### Namespace metadata cannot inject attributes

Namespace prefixes must be valid names and namespace values must be escaped as attribute values so quotes cannot create attacker-controlled root attributes.

### Falsy JSON values convert to XML

Falsy JSON values such as empty objects, empty arrays, zero, false, and empty strings should convert through the public API instead of being treated as missing data.

### Special attributes do not mutate input

Converting dictionaries that use `@attrs` and `@val` should preserve the caller's original data so objects can be reused safely.

### Special attributes accept coercible pairs

Attribute metadata that can be coerced with `dict()` should keep working so memory optimizations do not narrow legacy caller input.

### Raw attribute values preserve scalar subclasses

String and numeric subclasses supplied through `@val` should serialize as escaped element text while retaining custom attributes, matching exact scalar behavior.

### Invalid XML names normalize without double escaping

Invalid element names should fall back to `<key name="...">` with the original name escaped exactly once in the emitted attribute.

### Flat suffix never creates invalid XML tags

Keys ending in `@flat` should keep their flattening behavior where supported and must never leak the suffix into scalar or dict element names.

### Rust and Python XML name parity

The Rust accelerator and Python serializer should agree on supported XML name normalization cases so fast-path output does not drift silently.

### Invalid list item names preserve metadata

Generated list item names that are not valid XML should emit `<key>` elements with the original name preserved in a `name` attribute across scalar item types.

### Valid-name scalar helper formats dates

The scalar helper used after key validation should still ISO-format date values before assigning type metadata and serializing element text.

### Fast wrapper uses Rust for supported options

When the optional Rust callable is available and the selected options are Rust-backed, the fast wrapper should dispatch directly to that callable.

### Fast wrapper exposes backend metadata

Backend metadata helpers should report whether Rust is active and name the selected backend so callers can diagnose fallback behavior.

### Fast helper functions use Python fallback

Helper exports for XML escaping and CDATA wrapping should preserve Python behavior when Rust helper callables are unavailable.

### Fast helper functions accept every scalar

The Rust escape and CDATA helpers take only `str`, so the public helpers must coerce numbers the same way the Python helpers do; installing the extension must not narrow the API.

### Backend selector fails loudly with no compatible backend

If every backend rejects a conversion request, the selector should raise a clear error instead of silently returning bad output.

### Json2xml uses fast backend selection

The public `Json2xml` wrapper should delegate through the fast backend selector so regular library and CLI conversions can use the Rust accelerator when installed.

### Serializer rejections become InvalidDataError

`Json2xml.to_xml` documents `InvalidDataError` as its only conversion failure, so a value the budget walk accepts but the serializer rejects, such as a non-dict Mapping, must surface as that error rather than a bare `TypeError`.

### Json2xml return types match pretty mode

The public wrapper should return Unicode text for pretty output and UTF-8 bytes for compact output so callers can rely on the documented `to_xml()` type contract.

### Compact output is the safe default

Default library conversion should return serializer bytes without building a second DOM copy, while pretty printing remains available through an explicit opt-in.

### Generated documents are well formed

No combination of `root`, `item_wrap`, and `list_headers` may emit markup a parser rejects. The check runs expat without namespace processing, because an unbound prefix from a colon key is a namespace error rather than a well-formedness one.

### Rootless list headers name their members

A dictionary borrowing a parent tag under `list_headers` should normalize that name like any other element name, so a rootless list of dictionaries produces `key` elements instead of an empty tag.

### Conversion resource limits

Conversion should reject excessive nesting and item counts before serialization, then enforce exact generated-byte limits without rejecting valid compact output based on an estimate.

Limit validation rejects booleans, non-integers, and non-positive values. Tests cover exact backend bytes and all pretty whitespace, including indentation and the trailing newline, in that same budget.

### Native conversion budget

The native payload gate enforces depth and item limits in the same visiting order as the Python walk, so both report the same first violation.

`Json2xml` skips the Python walk only when the native walk completes; builds without limit support keep the Python walk.

### Single native payload walk

A successful native budget check also establishes payload compatibility for that conversion. Check each subsequent call afresh and use Python for unsupported options even when the native budget check succeeds.

### Pretty printing avoids DOM reparsing

Pretty output should be produced by the serializer itself rather than by constructing or reparsing a DOM.

### Pretty printing indents during serialization

Nested containers should be indented as they are written, and character data should keep its closing tag on the same line.

### Rust backend parity

The native backend and the Python serializer must produce identical bytes for every payload the selector admits, so divergence is tested from both sides.

#### Gate rejects payloads Rust cannot reproduce

Values Python classifies through isinstance fallbacks, scalar subclasses, and keys whose element name Python derives from a parser should all keep the request on the Python serializer.

#### Admitted payloads render identically

Every divergence found by differential testing is pinned across the full option matrix, and randomized payloads are compared against the Python serializer under a fixed seed.

#### Tuples stay on Python

Python applies its list-shape rules to tuples but the native writer only recognizes lists, so the gate must keep every payload containing a tuple on the Python serializer.

#### Native writer rejects unsupported types

A direct call into the extension with a value outside the gate's subset raises `TypeError` instead of guessing an output shape the Python serializer would not produce.

#### Native and Python gates agree

The native gate is an optimization over the Python reference walk, so the two must return the same verdict for every payload; disagreeing in either direction is a correctness bug.

#### XML character scan boundaries

The Rust writer must report the first forbidden character across full blocks and partial tails, including after allowed XML whitespace and multibyte text spanning a block boundary.

#### Direct key conversion

The native API must still call Python's `str()` for non-string keys and string subclasses when borrowing exact string keys.

#### Signed integer boundaries

Native decimal output must match Python with and without CDATA at both signed 64-bit limits and just beyond them.

### Parser-backed names stay on Python

Colon names, non-ASCII names, and names ending in whitespace should not reach the native backend, and converting them through the public wrapper should match the Python serializer.

### Special keys force Python fallback

Special dictionary keys such as `@attrs` and `@val` should bypass the Rust callable so the Python serializer can preserve legacy attribute semantics.

### Root scalars keep Python fallback

Root scalar payloads should bypass the Rust callable until the accelerator preserves the legacy Python `<item>` wrapper shape under the configured root element.

### Custom root names normalize before raw output

Invalid custom root names should use the serializer's existing XML-name normalization before raw bytes are returned so `pretty=False` cannot emit malformed root tags.

### Invalid custom attributes are rejected

Custom `@attrs` keys that are not valid XML attribute names should fail explicitly because attributes have no safe metadata fallback equivalent to element `<key name="...">` output.

### Custom type attributes use shared escaping

Caller-provided `type` attributes must use the same XML value escaping as every other custom attribute instead of taking the internal type fast path.

### Custom type attributes are validated

Caller-provided `type` attribute values containing XML 1.0-forbidden characters must fail before serialization so the internal type fast path cannot bypass character validation.

### XML 1.0 forbidden characters are rejected

Text and CDATA output must reject every forbidden XML 1.0 boundary before raw bytes are returned, while preserving valid whitespace and non-printable characters outside those ranges.

## XML helper behavior

These tests pin low-level XML helper contracts so performance refactors keep the same serializer output and caller-side mutation behavior.

### Numeric fast path preserves general Number support

Common built-in numbers should avoid abstract-class dispatch while `Decimal`, `Fraction`, complex, and custom `Number` implementations remain supported.

### Unique ID generation delegates to make_id

The public unique-ID helper should return the production `make_id` result so its test exercises the real delegation instead of replacing the function under test.

### Date-like values serialize the same in every position

Objects exposing `isoformat` should serialize identically as a root value, a dict value, and a list item, because one classifier decides the kind for all three writers.

### Exact-type dispatch preserves subclass fallbacks

Exact native JSON types should use direct hot paths while compatible subclasses retain fallback behavior and unsupported objects raise consistently regardless of truthiness.

The complete Python suite is also a 100% statement-coverage gate so these less common compatibility paths cannot silently fall out of validation.

### Valid-name helpers preserve caller attrs

Helpers that receive prevalidated XML names should add type metadata only to the emitted element and must not mutate caller-owned attribute dictionaries.

Public scalar helpers should provide the same non-mutating contract even when they normalize an invalid XML name and add metadata.

### Container helpers preserve caller attrs

Dict and list element helpers should add container type metadata only to emitted XML and must not mutate caller-owned attribute dictionaries.

### Typed attributes preserve caller attrs

Valid-name scalar helpers should overwrite emitted type metadata while preserving caller attribute order and never mutating the input dictionary.

### XML name validity fast and cached paths

XML name validation should agree across the ASCII fast path, parser-backed path, and repeated cached calls so optimization does not change accepted names.

### XML attribute name validation

Attribute name validation should accept ordinary ASCII names without a parser and reject malformed custom keys while preserving parser-accepted edge names.

### Rust invalid-name attrs escape once

Rust XML-name helpers should return raw invalid keys for later attribute escaping so borrowed-name optimizations cannot reintroduce double escaping.

### Rust XML escape scanner

Rust XML escaping should locate every escapable byte while allowing clean text spans to be copied in bulk, including UTF-8 text and all five XML substitutions.

### Dense Rust XML escape scanning remains linear

Dense inputs containing one escape class should switch from bounded sparse probes to monotonic scanners so repeated XML substitutions cannot trigger quadratic rescanning.
