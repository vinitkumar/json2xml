# json2xml 8.1.0

Released 2027-01-02.

## First-time contributors

Thank you to two new contributors for fixing cases where a conversion could appear to succeed while producing unexpected output.

- **Pawan Kumar ([@pawanriko](https://github.com/pawanriko))** reported [#513](https://github.com/vinitkumar/json2xml/issues/513) and fixed malformed XML tags for keys containing colons in [#514](https://github.com/vinitkumar/json2xml/pull/514). The regression tests cover empty name components, multiple colons, whitespace and reserved prefixes.
- **[@Bulquerque](https://github.com/Bulquerque)** fixed a CLI bug that silently sent XML to stdout when a script supplied an empty output path. [#516](https://github.com/vinitkumar/json2xml/pull/516) also added regression tests and documented the expected behavior.

## Faster compact XML

The optional Rust accelerator now checks XML characters in blocks, writes signed integers directly and avoids redundant work on dictionary keys and list wrappers. The Python wrapper uses the native depth and item check to decide whether the same payload can use Rust. Each conversion checks the input again, so changing a value between calls still triggers validation.

With 5,000 nested records on an Apple M1 Pro, median `Json2xml(data).to_xml()` time fell from 9.959 ms to 7.579 ms (23.9% less time). The XML matched byte for byte. See the [benchmark method and native results](https://github.com/vinitkumar/json2xml/blob/v8.1.0/BENCHMARKS.md#native-writer-in-json2xml-rs-110) and [accelerator PR #518](https://github.com/vinitkumar/json2xml/pull/518).

## Compatibility and fixes

- Malformed qualified names and keys using the reserved `xmlns` prefix now use the fallback `key` element with the original name in an attribute. Valid qualified names still work. [PR #514](https://github.com/vinitkumar/json2xml/pull/514)
- An explicitly empty `--output` path now produces a CLI error. Omit the option to write to stdout. [PR #516](https://github.com/vinitkumar/json2xml/pull/516)
- Documentation builds use Python 3.14 and refreshed dependency pins. [PR #517](https://github.com/vinitkumar/json2xml/pull/517)

## Dependency security

This is the first Python release since 8.0.0. It includes the fixes prepared for 8.0.1 in [PR #456](https://github.com/vinitkumar/json2xml/pull/456). The minimum urllib3 version is 2.8.0 for [HTTPS proxy TLS settings](https://github.com/urllib3/urllib3/security/advisories/GHSA-8988-9cw3-xx77), [Deflate streaming](https://github.com/urllib3/urllib3/security/advisories/GHSA-gh4c-6fx4-qh6g) and [chunk-size buffering](https://github.com/urllib3/urllib3/security/advisories/GHSA-vxq7-64xx-v4gw).

Build and development environments require setuptools 84.1.0 or newer for [GHSA-xmj3-9gf7-h52w](https://github.com/advisories/GHSA-xmj3-9gf7-h52w). Wheel users have no new runtime dependency on setuptools.

## Upgrade

Python 3.11 or newer is required. The optional fast extra uses json2xml-rs 1.1.0 or newer. Building that extension from source requires Rust 1.101 or newer. Prebuilt wheels do not require a local Rust compiler.

```sh
python -m pip install --upgrade 'json2xml==8.1.0'
# With the optional Rust accelerator
python -m pip install --upgrade 'json2xml[fast]==8.1.0'
```

[Full changelog from v8.0.0 to v8.1.0](https://github.com/vinitkumar/json2xml/compare/v8.0.0...v8.1.0)


# json2xml 8.0.1

Unreleased. The changes prepared on 2026-10-16 are included in 8.1.0.

## Security fixes

Require `urllib3>=2.8.0` so new installations cannot select releases affected by the following upstream advisories:

| Advisory | Severity | Upstream issue | Fixed in |
| --- | --- | --- | --- |
| [CVE-2026-97687 / GHSA-8988-9cw3-xx77](https://github.com/urllib3/urllib3/security/advisories/GHSA-8988-9cw3-xx77) | High | HTTPS proxy TLS settings | urllib3 2.8.0 |
| [CVE-2026-97688 / GHSA-gh4c-6fx4-qh6g](https://github.com/urllib3/urllib3/security/advisories/GHSA-gh4c-6fx4-qh6g) | Moderate | Deflate streaming loop | urllib3 2.8.0 |
| [CVE-2026-97689 / GHSA-vxq7-64xx-v4gw](https://github.com/urllib3/urllib3/security/advisories/GHSA-vxq7-64xx-v4gw) | High | Unbounded chunk-size buffering | urllib3 2.8.0 |

The root lockfile selects urllib3 2.8.0 with updated distribution hashes. Standalone benchmark commands use the same secure minimum. No other dependency versions were upgraded in the security fix.

## Compatibility and upgrade

Python 3.11 or later remains required. Conversion APIs and XML output are unchanged. The optional accelerator remains `json2xml-rs>=1.0.0`; this release does not include a new Rust package.

After 8.0.1 is published, upgrade with:

```sh
python -m pip install --upgrade 'json2xml==8.0.1'
# With the optional accelerator:
python -m pip install --upgrade 'json2xml[fast]==8.0.1'
```

Downstream projects that maintain their own lockfiles should regenerate them and confirm that urllib3 resolves to 2.8.0 or later.

## Validation

The security fix in [PR #456](https://github.com/vinitkumar/json2xml/pull/456) passed all 37 reported GitHub checks and the Snyk and Read the Docs commit statuses. Hosted tests covered CPython 3.11–3.15, free-threaded 3.14, and PyPy 3.11 across Linux, macOS, Windows, and Linux ARM64 where configured.

Previously recorded validation of PR #456 (not rerun in this release environment) passed Ruff, ty, 509 Python tests with 149 optional Rust tests skipped, and 100% statement coverage. The locked dependency audit and wheel/source builds passed. Native Rust tests were not run locally because Cargo was unavailable; no Rust sources changed.

Previously recorded PR #457 preparation validation (not verification of the final release commit) passed local Ruff, ty, 509 tests with 149 optional Rust tests skipped, 100% statement coverage, lockfile validation, the dependency audit, and architecture documentation checks. Both built distributions passed Twine metadata checks and declare version 8.0.1, Python >=3.11, and urllib3>=2.8.0. Final release validation remains pending. On 2026-10-16, remote master `a8f5d5ed0fa802f47a25583f7538243c51bcb5bd` passed hosted Python tests and lint, but CodeQL failed because its analysis action used 4.38.2 with configuration generated by 4.38.3. This preparation aligns all CodeQL actions to 4.38.3; hosted checks must pass on the exact final commit before publication.

In the saved release environment, `uv lock --check` passed. `make check-all` could not install its locked dependencies because package downloads were blocked; Cargo and `lat` were unavailable. No new passing local tests, Rust tests, build, Twine, or architecture checks are claimed. Publication must remain blocked until the required final checks and package verification are completed.

## Changelog

- [#456](https://github.com/vinitkumar/json2xml/pull/456): require urllib3 2.8.0 for security fixes.
- [#457](https://github.com/vinitkumar/json2xml/pull/457): prepare version metadata and security release documentation.
- [#458](https://github.com/vinitkumar/json2xml/pull/458): update documentation type hints dependency.
- [#459](https://github.com/vinitkumar/json2xml/pull/459), [#460](https://github.com/vinitkumar/json2xml/pull/460), and [#463](https://github.com/vinitkumar/json2xml/pull/463): update setup-uv and artifact actions.
- [#461](https://github.com/vinitkumar/json2xml/pull/461) and [#462](https://github.com/vinitkumar/json2xml/pull/462): update CodeQL initialization and autobuild; align analysis to the same 4.38.3 commit before release.
- [Full changelog from v8.0.0 to v8.0.1](https://github.com/vinitkumar/json2xml/compare/v8.0.0...v8.0.1) (available after the release tag is created).

Generate the GitHub release changelog from the previous **Python** tag, `v8.0.0`, and combine it with this release's curated security notes. Do not use a `rust-v*` tag as the comparison baseline.


# json2xml 8.0.0

Released 2026-10-12.

## Highlights

- Requires Python 3.11 or later; Python 3.10 support is removed.
- Requires json2xml-rs 1.0.0 or later for the optional fast install.
- Tests stable CPython 3.15.0 in Python, native extension, and release wheel workflows.
- Uses pyupgrade's Python 3.11+ target. Existing Python sources needed no rewrites.

## Migration guidance

Upgrade to Python 3.11+ before installing json2xml 8.0.0. Python 3.10 users must remain on json2xml 7.x. Conversion APIs and output behavior are unchanged from 7.1.1.

## Package versions

- Python package: `json2xml==8.0.0`
- Rust accelerator: `json2xml-rs==1.0.0`
- Fast install: `pip install "json2xml[fast]==8.0.0"`


# json2xml_rs 1.0.0

Released 2026-10-12.

## Highlights

- First stable major release of the Rust accelerator.
- Requires Python 3.11 or later; Python 3.9 and 3.10 are no longer supported.
- Preserves the serializer behavior from 0.6.0.
- Tests release wheels against stable CPython 3.15.0 and pins Rust 1.96.0 inside Linux build containers.

## Migration guidance

Upgrade to Python 3.11+ before installing this release. Python 8.0.0 uses this accelerator through its optional fast extra.

## Package version

- Rust accelerator: `json2xml-rs==1.0.0`


# json2xml_rs 0.7.0

Released 2026-10-12.

## Highlights

- Requires Python 3.11 or later. Python 3.9 and 3.10 are no longer supported.
- Tests the native extension and release wheels against stable CPython 3.15.0.
- Preserves the serializer behavior from 0.6.0.

## Migration guidance

Upgrade to Python 3.11+ before installing this release. Existing Python 3.9 and 3.10 environments must stay on an older accelerator release.

## Package version

- Rust accelerator: `json2xml-rs==0.7.0`
- Intermediate release; use Rust 1.0.0 with Python 8.0.0.


# json2xml 7.1.1

Released 2026-09-23.

## Highlights

- Reader errors now carry the JSON decoder's line and column, so `json2xml-py` says where a document breaks: `Invalid JSON File: Expecting ',' delimiter: line 372 column 3 (char 8920)`.
- A UTF-8 byte order mark, as written by PowerShell and Notepad, no longer makes file, URL, string, or stdin input fail as invalid JSON.
- The test suite type-checks cleanly under ty 0.0.83.

## Behaviour changes and migration guidance

- `JSONReadError`, `StringReadError`, and `URLReadError` messages keep their existing prefixes and append the decoder message after a colon. Callers matching on the prefix are unaffected; callers comparing whole messages should match on the prefix.
- A leading U+FEFF in string input is dropped before parsing. No other input handling changed.

## Package Versions

- Python package: `json2xml==7.1.1`
- Rust accelerator: `json2xml-rs==0.6.0` (unchanged)
- Fast install: `pip install "json2xml[fast]==7.1.1"`

## Verification

The release passed Ruff, ty 0.0.83, and 658 Python tests with 100% statement coverage on CPython and PyPy 3.10. No Rust sources changed.


# json2xml 7.1.0

Released 2026-09-03.

## Highlights

- Enforces conversion depth and item limits inside the native payload walk when `json2xml-rs>=0.6.0` is installed, so the accelerated path no longer pays for a second Python-level traversal. A 2,000-record conversion drops from 7.1 ms to 1.4 ms.
- Keeps tuples on the Python serializer, closing the last known case where the two backends rendered the same payload differently.
- Writes identical CLI output to stdout and `--output` files: UTF-8 bytes ending in exactly one newline.
- Accepts numbers and other scalars in `dicttoxml_fast.escape_xml` and `wrap_cdata` whichever backend is active, and raises `InvalidDataError` from `Json2xml.to_xml` for every value the serializer rejects.
- Loads the optional Rust backend through one tested function that also keeps working with `json2xml-rs` 0.5.0.

## Behaviour changes and migration guidance

- Files written with `--output` now end with a single newline, matching stdout. Stdout is written as UTF-8 bytes regardless of the console encoding.
- `readfromjson` raises `JSONReadError("Could not read JSON file")` when the file cannot be opened; only parse failures keep the `Invalid JSON File` message.
- `Json2xml.to_xml` raises `InvalidDataError` instead of `TypeError` for unsupported values such as a Mapping that is not a dict.
- `json2xml.backend_selector.ConversionRequest` and `has_special_keys` are removed. Use `json2xml.dicttoxml.SerializerConfig`, which the selector now shares with the serializer, and `rust_renders_identically` for the payload gate.
- `json2xml_rs.dicttoxml` called directly with tuples, sets, iterators, or arbitrary objects raises `TypeError` in 0.6.0; the `json2xml` wrapper routes such payloads to Python as before.

## Package Versions

- Python package: `json2xml==7.1.0`
- Rust accelerator: `json2xml-rs==0.6.0`
- Fast install: `pip install "json2xml[fast]==7.1.0"`

## Verification

The release passed Ruff, ty, 650 Python tests with 100% statement coverage, Rust formatting, Clippy with warnings denied, 47 Rust unit tests, package builds, Twine metadata checks, an isolated fast-install smoke test, and the hosted Python and Rust compatibility matrices.


# json2xml_rs 0.6.0

Released 2026-09-03.

## Highlights

- Enforces conversion limits inside the native payload walk: `payload_is_supported()` accepts `max_depth` and `max_items`, visits values in the same order as the Python budget walk, and raises the same messages. With json2xml 7.1.0 this removes the Python-level traversal from the accelerated path, taking a 2,000-record conversion from 7.1 ms to 1.4 ms.
- Keeps tuples on the Python serializer. Python applies its list-shape rules to tuples while the native writer only recognizes lists, so under `item_wrap=False` or `list_headers=True` the two rendered them differently; the gate now rejects them.
- Raises `TypeError` for values outside the supported subset when called directly, instead of guessing an output shape through iteration or `str()`.
- Shares one escaping routine between attribute values and character data, as the Python serializer does, and drops the duplicate helpers.

## Migration guidance

Direct callers that pass tuples, sets, iterators, or arbitrary objects to `json2xml_rs.dicttoxml()` now receive `TypeError`. Convert such values to lists or JSON scalars first, or call `json2xml.dicttoxml_fast.dicttoxml()`, which routes them to the Python serializer.

Python wrappers may pass `max_depth` and `max_items` to `payload_is_supported()`. json2xml 7.1.0 probes for that support and keeps its own walk on older builds, so 0.5.0 remains compatible with the wrapper.

## Package Version

- Rust accelerator: `json2xml-rs==0.6.0`

## Verification

The release passed Rust formatting, Clippy with warnings denied, 47 Rust unit tests, the fuzz crate build, and 650 Python tests with 100% statement coverage. Publication is additionally gated on built-wheel tests across Linux, macOS, Windows, and CPython 3.10-3.15.


# json2xml 7.0.1

Released 2026-08-28.

## Highlights

- Validates explicitly supplied CLI input sources by presence, so empty `--string`, `--url`, and file-path values no longer fall back to piped stdin.
- Reports a dedicated error for an empty file path instead of a misleading missing-file message.
- Keeps the Python and Rust package boundary unchanged; `json2xml[fast]` continues to use `json2xml-rs>=0.5.0`.

## Package Versions

- Python package: `json2xml==7.0.1`
- Rust accelerator: `json2xml-rs==0.5.0`
- Fast install: `pip install "json2xml[fast]==7.0.1"`

## Verification

The release passed Ruff, ty, 600 Python tests with 100% statement coverage, Rust formatting, Clippy with warnings denied, 47 Rust unit tests, package builds, Twine metadata checks, an isolated fast-install smoke test, and the hosted Python and Rust compatibility matrices.


# json2xml 7.0.0

Released 2026-08-23.

## Highlights

- Makes compact UTF-8 `bytes` the default output for the Python API and CLI, avoiding a second XML formatting pass on the common path.
- Generates explicit pretty output during serialization instead of re-tokenizing completed XML, improving measured pretty conversion time by 46-53%.
- Enforces output limits against the exact generated UTF-8 bytes so valid payloads are no longer rejected by a conservative size estimate.
- Requires the independently published `json2xml-rs>=0.5.0`, whose native capability gate preserves byte-for-byte parity with the Python serializer.
- Fixes malformed rootless `list_headers` output, inconsistent date-like values, unsupported falsy objects serialized as null, and caller attribute dictionaries being mutated.

## Breaking changes and migration guidance

- `Json2xml(...).to_xml()` now returns compact `bytes` by default. Pass `pretty=True` to retain pretty Unicode `str` output, or decode compact output explicitly when text is required.
- The CLI now writes compact XML by default. Pass `--pretty` to retain indented output.
- Unsupported falsy objects now raise `TypeError` instead of silently serializing as XML null. Convert such values to a supported JSON-native type before serialization.
- Pretty output keeps empty elements such as `<h type="null"></h>` on one line because indentation is generated from serializer structure rather than reconstructed from markup.

## Correctness and performance

- The Rust selector admits only payloads whose names and values the native backend reproduces exactly; unsupported inputs continue through Python without losing functionality.
- Conversion depth and item limits remain preflight checks, while compact and pretty byte limits include the exact emitted markup, indentation, and trailing newline.
- `datetime.time` and other date-like values now serialize consistently at the root, in dictionaries, and in lists.
- ASCII XML attribute-name validation avoids constructing a DOM for the common case.
- The Rust 1,000-record capability gate improved from 1.14 ms to 0.09 ms, reducing the complete accelerated conversion from 1.51 ms to 0.49 ms.

## Package Versions

- Python package: `json2xml==7.0.0`
- Rust accelerator: `json2xml-rs==0.5.0`
- Fast install: `pip install "json2xml[fast]==7.0.0"`

## Verification

The release passed Ruff, ty, 596 Python tests with 100% statement coverage, Rust formatting, Clippy with warnings denied, 47 Rust unit tests, package builds, and the complete hosted Python and Rust compatibility matrices. The published Rust 0.5.0 wheel was also installed and smoke-tested before the Python dependency floor was raised.


# json2xml_rs 0.5.0

Released 2026-08-23.

## Highlights

- Makes the Rust serializer byte-identical to the Python serializer for every payload routed to it, correcting CDATA handling, nested list shapes, list member tags, dictionary type metadata, rootless output, and names beginning with `xml`.
- Adds a native payload capability gate so non-JSON-native values and parser-resolved names fall back to Python instead of producing different XML.
- Cuts the 1,000-record payload gate from 1.14 ms to 0.09 ms and the complete accelerated conversion from 1.51 ms to 0.49 ms.
- Normalizes borrowed list member names so rootless dictionaries under `list_headers` remain well-formed.

## Migration guidance

The native backend now accepts only the subset it can reproduce exactly: dictionaries, lists, tuples, and exact string, boolean, integer, float, and null values with mutually compatible element names. Other payloads continue to work through the Python serializer.

Python wrappers should require `json2xml-rs>=0.5.0` before relying on the native `payload_is_supported()` gate. Older extensions remain safe with the current wrapper because the missing capability causes automatic fallback to Python.

## Package Version

- Rust accelerator: `json2xml-rs==0.5.0`

## Verification

The release passed Rust formatting, Clippy with warnings denied, 47 Rust unit tests, and 596 Python tests with 100% statement coverage. Publication is additionally gated on built-wheel tests across Linux, macOS, Windows, CPython 3.10-3.15, and PyPy.


# json2xml 6.5.1

Released 2026-08-05.

## Highlights

- Pins public URL connections to the validated DNS address while preserving the requested Host header and TLS certificate hostname, preventing DNS-rebinding bypasses of private-network blocking.
- Bounds encoded input and incremental gzip or deflate output so compressed responses cannot consume unbounded network I/O or memory before rejection.
- Rejects XML 1.0-forbidden characters consistently across the Python serializer and the newly published Rust accelerator instead of emitting invalid XML.
- Updates `json2xml[fast]` to require the compatible `json2xml-rs>=0.4.3` release.

## Security

- URL reads reject redirects and private, loopback, link-local, and other non-global destinations by default, including destinations reached through DNS rebinding.
- Encoded and decoded response bodies are independently limited to 10 MiB by default.
- Only `gzip`, `x-gzip`, `deflate`, and `identity` content encodings are accepted; malformed or stacked encodings are rejected.
- `allow_private_networks` accepts only `True` or `False`, avoiding truthiness-based policy bypasses.
- Malformed Unicode hostnames consistently raise `URLReadError` when IDNA encoding or DNS resolution fails.

## Migration guidance

- Trusted callers that intentionally read private endpoints must pass `allow_private_networks=True` as an actual boolean.
- Set `max_response_bytes` explicitly when a trusted endpoint needs a positive response limit other than the 10 MiB default.
- Servers returning Brotli, Zstandard, stacked encodings, or malformed compressed streams must be reconfigured or read outside `readfromurl()`.
- Inputs containing forbidden XML 1.0 characters now fail validation. Low-level serializer functions raise `ValueError`; `Json2xml.to_xml()` raises `InvalidDataError`.

## Package Versions

- Python package: `json2xml==6.5.1`
- Rust accelerator: `json2xml-rs==0.4.3`
- Fast install: `pip install "json2xml[fast]==6.5.1"`

## Verification

The release passed 496 tests with 100% statement coverage, Ruff, ty, sdist and wheel builds, Twine metadata checks, and an isolated install against the published `json2xml-rs==0.4.3` wheel. The pull request also runs the complete cross-platform Python matrix before merge.


# json2xml_rs 0.4.3

Released 2026-08-05.

## Highlights

- Rejects XML 1.0-forbidden characters in serialized text, attributes, CDATA, and the exported `escape_xml_py()` and `wrap_cdata_py()` helpers instead of emitting invalid XML.
- Gives the Python package a compatible accelerator that passes its XML-safety probe, restoring automatic Rust dispatch for supported payloads.
- Updates PyO3 from 0.28.2 to 0.29.1 while preserving the existing Python 3.9+ package contract and wheel matrix.

## Migration guidance

Inputs containing forbidden XML 1.0 characters now raise `ValueError`. Remove or replace those characters before conversion; callers must not depend on invalid XML being emitted.

## Package Version

- Rust accelerator: `json2xml-rs==0.4.3`

## Verification

The release passed Rust formatting, Clippy with warnings denied, 48 Rust unit tests, and built-wheel tests across Linux, macOS, Windows, CPython 3.9-3.15, free-threaded builds, and PyPy before PyPI publication.


# json2xml 6.5.0

Released 2026-07-15.

## Highlights

- Reduced pure Python serializer time by 31.1% on the deterministic 5,000-record workload by using exact native-type dispatch on hot paths while preserving subclass fallbacks.
- Added explicit regression coverage for `Decimal`, `Fraction`, complex, custom `Number`, string, dictionary, list, and tuple subclasses.
- Made the complete Python suite an exact 100% statement-coverage gate: 421 tests cover all 762 statements.
- Updated `json2xml[fast]` to require the published `json2xml-rs>=0.4.2` accelerator.

## Performance

All profiles used uv-managed CPython 3.15.0b3 and the same deterministic 5,000-record nested payload.

| Pure Python metric | Before | After | Change |
| --- | ---: | ---: | ---: |
| Conversion time | 83.0 ms | 57.2 ms | 31.1% lower |
| 20-loop traced time | 8.311 s | 5.782 s | 30.4% lower |
| Function calls | 48.17 million | 30.13 million | 37.4% fewer |
| `isinstance` calls | 11.70 million | 2.80 million | 76.1% fewer |

The Rust 0.4.2 accelerator released first and improved its paired release median from 6.007 ms to 5.632 ms, or 6.23%, with identical 4,093,244-byte output. Its hybrid scanner keeps dense XML escape input linear, and the measured 16 KiB streaming buffer remains unchanged.

## Package Versions

- Python package: `json2xml==6.5.0`
- Rust accelerator: `json2xml-rs==0.4.2`
- Fast install: `pip install "json2xml[fast]==6.5.0"`

## Profiling Evidence

- [Python before flamegraph](docs/flamegraphs/python315-before.svg)
- [Python after flamegraph](docs/flamegraphs/python315-after.svg)
- [Rust before flamegraph](docs/flamegraphs/rust-before.svg)
- [Rust after flamegraph](docs/flamegraphs/rust-after.svg)

## Verification

The release passed the full cross-platform Python matrix, Rust formatting and Clippy checks, 48 Rust unit tests, 421 Python tests with exactly 100% statement coverage, and install tests against the published Rust 0.4.2 wheels.


# json2xml_rs 0.4.2

Released 2026-07-15.

## Highlights

- Replaced scalar XML escape-byte scanning with `memchr` word/SIMD-optimized searches for the five XML escape characters.
- Preserved the bounded 16 KiB streaming writer after a 4–128 KiB capacity sweep found no benefit from increasing it.
- Kept the serialized output byte-for-byte identical at 4,093,244 bytes for the release benchmark payload.

## Performance

The paired CPython 3.15.0b3 release benchmark serialized the deterministic 5,000-record payload in 21 rounds of 50 conversions.

| Metric | Before | After | Change |
| --- | ---: | ---: | ---: |
| Median conversion | 6.007 ms | 5.632 ms | 6.23% lower |
| Mean conversion | 6.013 ms | 5.643 ms | 6.14% lower |
| Escape scanner exclusive samples | 14.31% | 7.97% | 44.3% lower share |

The committed [before](docs/flamegraphs/rust-before.svg) and [after](docs/flamegraphs/rust-after.svg) flamegraphs show the reduced escape-scanner cost. Rejected tag-building and dispatch experiments regressed the same workload by 6–38%, so this release keeps the optimization deliberately narrow.

## Package Version

- Rust accelerator: `json2xml-rs==0.4.2`

## Verification

The release is gated on Rust formatting and Clippy checks, Rust unit tests, the full Python suite, and built-wheel tests for Linux, macOS, and Windows before PyPI publication.


# json2xml 6.4.0 and json2xml_rs 0.4.1

Released 2026-07-13.

## Highlights

- Added bounded 16 KiB buffering to the Rust serializer's direct Python-bytes output path.
- Reduced the 5,000-record benchmark median from roughly 4.8 ms to 2.4 ms while keeping serializer memory near 80 MiB.
- Kept XML output byte-for-byte identical.

## Package Versions

- Python package: `json2xml==6.4.0`
- Rust accelerator package: `json2xml-rs==0.4.1`
- Fast install: `pip install "json2xml[fast]"`

## Verification

The release passed the Python and Rust test suites, Rust wheel builds across supported platforms, and the Rust wheel compatibility matrix.


# json2xml 6.3.0 and json2xml_rs 0.4.0

Released 2026-06-10.

## Highlights

- Reduced allocation pressure in the pure Python serializer hot paths for dicts, lists, scalar values, XML names, and emitted attributes.
- Kept the Python and Rust release line aligned: `json2xml[fast]` now requires `json2xml-rs>=0.4.0`.
- Documented the Rust memory benchmark in enough detail to reproduce the 100,000-record RSS measurement and understand the throughput tradeoff.

## Why Upgrade

This release is focused on large conversion workloads. The 6.2.0 Rust release moved accelerator output directly into Python bytes to reduce peak serializer memory; 6.3.0 follows that with Python-side allocation reductions so fallback and unsupported-option paths also benefit.

No XML shape changes are intended. Existing callers should see the same output for supported options, including invalid-name normalization, `@attrs`/`@val` handling, list wrapping, XPath mode, and pure Python fallback behavior.

## Package Versions

- Python package: `json2xml==6.3.0`
- Rust accelerator package: `json2xml-rs==0.4.0`
- Fast install: `pip install "json2xml[fast]"`

## Changelog

- `feat`: reduce pure Python serializer allocations in hot dict, list, and scalar paths.
- `feat`: preserve XML output semantics while reusing validated element-name and attribute work.
- `perf`: lower peak memory pressure for large conversions after the 6.2.0 Rust bytes-writer release.
- `docs`: add hyperfine Rust memory benchmark notes with reproduction details and the measured throughput tradeoff.
- `chore`: release `json2xml-rs` 0.4.0 and require it from `json2xml[fast]` for accelerated installs.

## Verification

The release changes are covered by the existing serializer, fast-backend, and Rust parity tests. The benchmark documentation records the measurement setup separately from the functional test suite so release consumers can reproduce performance results on their own hardware.
