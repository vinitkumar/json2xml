# Architecture

This file documents the main execution paths that turn JSON input into XML output across the library, CLI, and optional Rust accelerator.

## Core pipeline

The standard pipeline reads JSON into Python objects, passes that data through [[json2xml/json2xml.py#Json2xml]], and delegates validation and serialization to [[json2xml/dicttoxml_fast.py#serialize_with_limits]].

Library callers usually construct [[json2xml/json2xml.py#Json2xml]] with decoded JSON data. CLI callers reach the same bounded conversion path through [[json2xml/cli.py#read_input]]. Pretty output is indented by the serializer as it writes, so the library never parses XML.

## Conversion engine

The pure Python serializer recursively maps Python values to XML elements, attributes, and text while preserving the project-specific options around wrappers, list handling, and type metadata.

[[json2xml/dicttoxml.py#dicttoxml]] is the public serializer. It handles the XML declaration, root wrapper, namespace emission, XPath mode, and then routes nested values through helper functions such as [[json2xml/dicttoxml.py#convert]], [[json2xml/dicttoxml.py#convert_dict]], and [[json2xml/dicttoxml.py#convert_list]]. [[json2xml/dicttoxml.py#get_xml_type]] and [[json2xml/dicttoxml.py#convert]] accept broad caller input and classify unsupported values at runtime, so tests can probe failure paths without lying to the type checker. Invalid XML names are normalized by [[json2xml/dicttoxml.py#make_valid_xml_name]] instead of crashing immediately on user keys; common ASCII names use cached fast validation, while parser validation remains available for non-ASCII or unusual names. Dict and list scalar paths reuse validated element names and specialize generated type attributes so common payloads avoid repeated normalization and escaping work. Special `@attrs`/`@val` handling avoids mutating caller data.

The `dicttoxml()` entry point now normalizes options into `SerializerConfig` and delegates document shaping to a small renderer seam inside [[json2xml/dicttoxml.py#dicttoxml]]. That keeps XPath document framing, namespace emission, and root wrapping separate from the recursive element walkers.

The recursive serializer still streams normal and XPath serialization through [[json2xml/dicttoxml.py#_XMLWriter]] so dict and list payloads do not allocate a complete string for each nested subtree. The writer can enforce an exact UTF-8 byte ceiling before each write. `convert()`, `dict2xml_str()`, `list2xml_str()`, `convert_dict()`, and `convert_list()` are deliberately retained as a public compatibility surface with no callers inside the library; they return strings by delegating to the same append path, while library and CLI conversions write UTF-8 bytes incrementally and return the final `bytes` object. Attribute formatting stays centralized through `make_attrstring()`, and scalar plus `@attrs`/`@val` paths copy caller metadata before adding normalized names or types.

Text, CDATA, custom attributes, and namespace declarations share XML 1.0 character validation. Namespace declarations additionally validate prefixes before the renderer appends them to the root element.

## Backend selection

The fast-path module prefers the Rust extension when it can preserve Python semantics, and falls back to the Python serializer for unsupported features.

[[json2xml/dicttoxml_fast.py#serialize_with_limits]] uses a successful native budget check as proof of payload compatibility for that call alone. It still checks options before choosing a writer. When native validation is unavailable or declines the input, [[json2xml/dicttoxml_fast.py#_validate_conversion_budget]] runs before ordinary backend selection.

[[json2xml/dicttoxml_fast.py#dicttoxml]] normalizes each call into the serializer's own `SerializerConfig` and asks a tiny backend selector seam to choose Rust or Python; the Python adapter hands that record to [[json2xml/dicttoxml.py#serialize]] unchanged. The Rust adapter accepts only requests whose semantics it can preserve, namely no `ids`, custom `item_func`, XML namespaces, XPath mode, root scalar payloads, or special `@` keys. At import time, the wrapper also verifies that an installed Rust backend rejects XML 1.0 forbidden characters; outdated or broken accelerators stay disabled so the Python security boundary cannot be bypassed.

The backend adapter protocol exposes its diagnostic name as a read-only property, matching the frozen adapter implementations while still allowing selector code to inspect backend metadata.

A local stub for the optional `json2xml_rs` module keeps static analysis aligned with that fallback design, so type checking still passes when the extension is not installed. This keeps fast installs fast without letting the optimized path silently change behavior.

The Rust backend writes serializer output into Python's bytes writer instead of building a Rust string and copying it across the extension boundary. This keeps the fast path's peak output memory closer to the final `bytes` object.

The Rust extension crate targets the Rust 2024 edition and requires Rust 1.101. CI and the release wheel builders pin 1.101.0 so the compiler used for testing also builds the published binaries.

The native writer checks UTF-8 blocks for possible forbidden XML characters before decoding individual characters to identify an error. It borrows exact string keys, shares normalized list parent names and writes signed decimal digits directly, retaining CDATA delimiters.

The Cargo feature layout separates normal Rust/PyO3 tests from extension-module builds. `cargo test` uses the default `python` feature without extension-module linking, while maturin enables the `extension-module` feature for wheel builds.

Linux release wheels build on native x86-64 and ARM64 runners. This keeps the manylinux2014 target while avoiding an old cross-linker that cannot read Rust 1.101 GNU properties. The wheel matrix tests the ARM64 artifact on CPython 3.14 before publication.

Release and CI workflows install the pinned Rust toolchain before building wheels or running Rust checks, so hosted runners do not silently use an older default compiler. Maturin actions also receive that pin directly because Linux wheel containers otherwise install their own floating stable toolchain. The macOS release build also provisions Python 3.11 explicitly so maturin emits wheels for the oldest supported interpreter even when runner images omit it.

## Development checks

Make-based lint, type-check, and Python test targets run through uv's locked development environment so results do not depend on globally installed tools or optional extensions.

The pre-commit pyupgrade hook uses `--py311-plus` to keep Python source syntax aligned with the minimum supported interpreter.

The shared `UV_RUN` command installs the complete `dev` extra declared in `pyproject.toml` at the versions pinned in `uv.lock`. [[architecture#Dependency security|Documentation builds]] use a separate requirements file. The type-check target overlays `ty`, while pytest configuration has one source in `pyproject.toml` and enforces 100% coverage for bare local runs. Rust extension integration stays in its dedicated workflow.

## Release packaging

Publish and verify the Rust accelerator on PyPI before raising the Python package’s optional `fast` requirement. Publishing the Python GitHub release triggers the PyPI workflow.

json2xml 8.1.0 and json2xml-rs 1.1.0 require Python 3.11 or later. The `fast` extra requires `json2xml-rs>=1.1.0`. Building the accelerator from source requires Rust 1.101 or later. Python 3.10 users must stay on json2xml 7.x. CI covers CPython and PyPy 3.11+.

The Python package version lives in `pyproject.toml` and `json2xml/__init__.py`. The Rust accelerator version lives in both `rust/Cargo.toml` and `rust/pyproject.toml`, with `rust/uv.lock` synchronized, and the Python `fast` extra should require the Rust package version that contains any expected accelerator behavior. Refresh the root lockfile with `uv lock --refresh-package json2xml-rs` and check that unrelated packages are unchanged. Release notes live in `HISTORY.rst`, with the current release also summarized in `RELEASE_NOTES.md` for tag and PyPI copy. Each release includes matching versioned entries, security advisories and upgrade guidance where applicable, verified check results, and a changelog comparison from the previous Python `v*` tag rather than an intervening Rust tag. The release stays marked unreleased until its publication is scheduled. After publication, verify the wheel and source archive on PyPI and test fresh installs with and without the `fast` extra.

## Performance benchmarks

The benchmark docs record measured implementation tradeoffs so users can choose between Python, Rust, Go, and Zig without guessing.

The [1.1.0 native writer comparison](../BENCHMARKS.md#native-writer-in-json2xml-rs-110) uses Rust 1.101.0 for both releases. The median for 5,000 nested records fell from 7.326 ms to 6.416 ms. All six workloads produced identical bytes across versions.

The May 2026 benchmark on Apple Silicon shows the Rust extension as the best option for Python library calls, with 4-14x speedups over the optimized pure Python path and no process overhead. Go and Zig remain useful for native CLI workflows where startup cost is acceptable.

Reproduction docs require contributors to record machine, OS, Python, and tool availability before comparing results. `benchmarks/benchmark_all.py` mixes library calls and CLI subprocesses intentionally, so its Go and Zig rows include process startup overhead.

The August 2026 public-wrapper benchmark uses [[benchmarks/benchmark_security_hardening.py#main]] to compare pre-hardening `826439f` with hardened `48dfd38` using fresh ABBA/BAAB-interleaved workers.

Its [[benchmarks/benchmark_security_hardening.py#make_payload]] generator derives every field from a record index, while four workers × 17 samples give each revision 68 observations per cell. Raw JSON includes every timing plus output type, byte count, and SHA-256.

Harness subprocesses use inline argv lists with shell parsing disabled. Revision arguments follow Git's end-of-options marker, and worktrees receive only full commit IDs resolved by Git.

Default calls improved 74-80% and pretty calls 27-42%, while explicit compact calls regressed 45-61% from the resource-budget scan.

An identical uv-managed CPython 3.15.0rc1 follow-up confirmed the result: default calls improved 75-80%, pretty calls improved 28-43%, and compact calls regressed 44-60%.

The August 2026 generation-time pretty-printing rerun compares `78ea9ea` with `7b29472` using the same harness. Moving indentation into the serializer made pretty conversion 46-53% faster, with the gain growing by payload size because the removed re-tokenizing pass was proportional to output length. Default and compact calls moved within noise, and all nine cells kept identical output SHA-256 values.

The detailed record includes interquartile ranges, exact uv and interpreter provenance, and output checks showing that compact bytes remained identical across revisions.

The June 2026 Rust memory benchmark uses [[benchmarks/benchmark_memory_rust.py#main]] under hyperfine to compare release builds in fresh Python processes. The bytes-writer implementation cuts serializer peak RSS by about half for large outputs, with a documented throughput tradeoff.

The June 2026 multi-interpreter CLI rerun uses [[benchmarks/benchmark_multi_python.py#main]] with per-interpreter virtual environments. On the recorded Apple Silicon run, CPython 3.15.0rc1 beat CPython 3.14.6 on every case, PyPy 3.11.15 only won the largest case, and Go remained the fastest end-to-end CLI path overall.

The Rust serializer's bytes-writer hot path uses monomorphized `Write` helpers and a bounded 16 KiB buffer instead of dynamic dispatch and one output write per XML fragment, reducing CPU overhead while retaining direct output into the final Python bytes object and its lower peak-memory profile. A controlled CPython 3.14 benchmark improved a 5,000-record payload from roughly 4.8 ms to 2.4 ms median while keeping the 100,000-record serializer delta near 80 MiB.

The benchmark script now tracks uv-managed current-series interpreters through a configurable `JSON2XML_UV_PYTHON_DIR` base path plus per-interpreter overrides, with the documented defaults targeting CPython 3.14.6, CPython 3.15.0rc1, and PyPy 3.11.15. That keeps the published setup reproducible without hard-coding one contributor's home directory.

The July 2026 CPython 3.15.0rc1 flamegraph for a 5,000-record nested payload identified repeated abstract type dispatch inside [[json2xml/dicttoxml.py#_append_convert_dict]] as the pure-Python bottleneck. Exact JSON-native type paths now precede compatibility fallbacks, while [[json2xml/dicttoxml.py#_is_number]] preserves `Decimal`, `Fraction`, complex, and custom `Number` support. [[json2xml/dicttoxml.py#_classify]] holds that ordering once — an exact `type()` lookup followed by the subclass and date-like fallbacks — so every element writer dispatches on the same result and supported types cannot diverge between root, dict, and list positions. The fixed workload improved from 83.0 ms to 57.2 ms per conversion; a 20-loop tracing profile fell from 8.311 s and 48.17 million calls to 5.782 s and 30.13 million calls. The committed [before](../docs/flamegraphs/python315-before.svg) and [after](../docs/flamegraphs/python315-after.svg) flamegraphs preserve the call-tree evidence.

The July 2026 native Rust flamegraph identified the scalar byte loop in the XML escape writer as the largest avoidable Rust cost. The shared scanner now uses `memchr` word/SIMD search for the five XML escape bytes and copies clean UTF-8 spans in bulk without changing the bounded bytes writer. A bounded sparse fast path switches to monotonic scanners after four matches, retaining normal-payload speed while keeping dense escape input linear. On the same deterministic 5,000-record CPython 3.15.0rc1 workload, paired release medians improved from 6.007 ms to 5.632 ms per conversion, or 6.23%, while the escape writer's exclusive native sample share fell from 14.31% to 7.97%. A follow-up 4–128 KiB capacity sweep retained the 16 KiB buffer: the stable range plateaued at 16–64 KiB, and an interleaved confirmation measured 16 KiB about 0.8% faster than 32 KiB without extra per-call memory. The committed [Rust before](../docs/flamegraphs/rust-before.svg) and [Rust after](../docs/flamegraphs/rust-after.svg) flamegraphs preserve the symbolized native-stack evidence.

## Dependency security

Dependency floors and lockfiles keep known vulnerable packages out of runtime and development environments.

Runtime dependencies are declared in `pyproject.toml` and mirrored by `uv.lock`; legacy requirements inputs remain pinned for tooling that still consumes requirements files. Security fixes should update both resolver paths so `uv audit` and requirements-based installs agree.

The urllib3 runtime floor is 2.8.0, excluding CVE-2026-97687 (HTTPS proxy TLS configuration), CVE-2026-97688 (Deflate streaming loop), and CVE-2026-97689 (unbounded chunk-size buffering). The lockfile, standalone benchmark commands and documentation pins meet this floor. urllib3 supports Python 3.10+, so this preserves json2xml's Python 3.11+ requirement.

The Rust accelerator requires PyO3 0.29.1 or newer in the 0.29 series, excluding releases affected by GHSA-36hh-v3qg-5jq4's out-of-bounds list and tuple iterator reads.

The Python build system and development extra require setuptools 84.1.0 or newer for GHSA-xmj3-9gf7-h52w. Runtime installations from wheels do not need setuptools.

Read the Docs uses Python 3.14 to match the interpreter used to generate `docs/requirements.txt`. Sphinx 9.2 requires Python 3.13 or newer. To refresh the pins, run `uv tool run --python 3.14 --from pip-tools pip-compile --upgrade` in `docs/`. The input file `docs/requirements.in` keeps Requests at 2.34.2 or newer.

Dependabot checks the root and documentation Python dependency manifests weekly, alongside the existing GitHub Actions monitoring, so stale security pins are surfaced automatically.

## Workflow supply-chain hardening

GitHub Actions workflows run with read-only tokens by default and use full SHA pins so third-party action updates are explicit.

Test fixtures keep one import form per module and avoid custom hashes without matching equality so CodeQL findings stay actionable.

The `.github/workflows/` files declare the minimum `permissions:` scopes needed by each workflow, with CodeQL retaining `security-events: write` for result upload and TestPyPI retaining `id-token: write` for explicit trusted-publishing runs. The Python test job also scopes `id-token: write` and `FLAKINESS_PROJECT` to its pytest matrix so the flakiness reporter can authenticate through GitHub OIDC without exposing that permission to lint. Release-branch pushes build distributions and runs Twine checks; TestPyPI upload is a manual opt-in because that external registry requires separate publisher configuration. Action references are pinned to immutable commits with the upstream tag retained in comments for reviewability, and all CodeQL phases use the same release commit because mixed action versions reject each other's configuration. `.github/dependabot.yml` checks the `github-actions` ecosystem weekly so those pins do not silently age. The Python test matrix pins its PyPy 3.11 job to an explicit PyPy release so CI keeps exercising the intended CPython 3.11.15-compatible runtime instead of silently drifting with runner cache updates. The Python, Rust extension, and Rust wheel test workflows exercise stable CPython 3.15.0; Python 3.15 free-threaded builds remain outside the CI matrix.

The native backend is only selected for payloads it renders byte-identically. [[json2xml/backend_selector.py#rust_renders_identically]] is the reference definition of that subset -- dict, list, and exact `str`, `bool`, `int`, `float`, and `None` values, under keys both implementations name the same way -- and `payload_is_supported` in the crate is its native form, used at dispatch so the walk does not cost more than the conversion it guards. Subclasses and non-JSON-native values stay on Python because its isinstance fallbacks classify them in ways the native writer does not reproduce. Tuples also stay on Python: it applies its list-shape rules to them, while the native writer only recognizes lists.

Key naming is the subtle half of that subset. Python resolves any name its ASCII fast path rejects through a real XML parser, whose verdict the crate cannot reproduce, so non-ASCII names, colon names, and names ending in whitespace stay on Python. For ASCII colon-free names the two agree by construction, because the XML Name production restricted to ASCII is exactly the fast path.

An extension that predates `payload_is_supported` also predates the output parity fixes, so [[json2xml/dicttoxml_fast.py]] refuses it in the same way it already refuses builds that permit invalid XML characters.

Rust extension CI triggers on Rust sources, Rust integration tests, and Python fast-path files such as [[json2xml/backend_selector.py]] and [[json2xml/dicttoxml_fast.py]]. That keeps native backend tests attached to the Python dispatch code that decides whether the accelerator is used.

## CLI entrypoint

The CLI is a thin adapter that parses options, resolves one input source, and forwards those options into the same converter used by the library API.

[[json2xml/cli.py#create_parser]] defines the user-facing flags. A small `CLIApplication` seam now owns source resolution, stdin parsing, conversion, and output writing, while [[json2xml/cli.py#read_input]] and [[json2xml/cli.py#main]] remain the stable wrapper functions used by tests and callers. Command-line use and library use still meet at [[json2xml/json2xml.py#Json2xml]].
