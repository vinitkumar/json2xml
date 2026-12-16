.. highlight:: shell

============
Contributing
============

Contributions are welcome, and they are greatly appreciated! Every little bit
helps, and credit will always be given.

AI-assisted contributions
-------------------------

You can use AI tools to contribute to json2xml. You take responsibility
for everything you submit.

* Review your code, tests, documentation, commit messages and issue reports
  before submitting them. Check generated claims and examples yourself.
* Be ready to explain every changed line and why the change matters to
  json2xml users. Follow the project's existing code and documentation style.
* Only list people as authors or co-authors. Leave AI tools out of
  ``Co-authored-by`` trailers.

If you're stuck, open a draft pull request, mark any unreviewed material
and ask a specific question. Finish your own review before requesting one.

Maintainers may close issues or pull requests that don't meet these
expectations without review. Repeated violations may lead to a ban from
contributing.

Good First Contributions
------------------------

If you are new to the project, these are useful places to start:

* Improve examples for real-world API responses, files, and command-line usage.
* Add small tests around conversion options such as wrappers, list handling, CDATA, and XPath output.
* Improve benchmark documentation or add a reproducible benchmark case.
* Polish CLI behavior, error messages, and help text.
* Review the roadmap in ``ROADMAP.md`` and open a focused issue before starting larger changes.

Types of Contributions
----------------------

Report Bugs
~~~~~~~~~~~

Report bugs at https://github.com/vinitkumar/json2xml/issues. Report suspected
security vulnerabilities privately through the
`Tidelift security contact <https://tidelift.com/security>`_.

If you are reporting a bug, please include:

* What you observed, who it affects and what is still hypothetical.
* The smallest example that reproduces the problem. For conversion bugs,
  include anonymized JSON, the Python call or CLI command with options,
  the expected XML and the actual output or error.
* Your json2xml, Python and operating system versions. Mention the
  ``json2xml-rs`` version if you use the Rust extension.

Fix Bugs
~~~~~~~~

Look through the GitHub issues for bugs. Anything tagged with "bug" and "help
wanted" is open to whoever wants to implement it.

Implement Features
~~~~~~~~~~~~~~~~~~

Look through the GitHub issues for features. Anything tagged with "enhancement"
and "help wanted" is open to whoever wants to implement it.

Write Documentation
~~~~~~~~~~~~~~~~~~~

json2xml could always use more documentation, whether as part of the
official json2xml docs, in docstrings, or even on the web in blog posts,
articles, and such.

Submit Feedback
~~~~~~~~~~~~~~~

The best way to send feedback is to file an issue at https://github.com/vinitkumar/json2xml/issues.

If you are proposing a feature:

* Describe the use case, what you tried and how the feature would help.
* Keep the scope as narrow as possible, to make it easier to implement.
* Remember that this is a volunteer-driven project, and that contributions
  are welcome :)

Get Started!
------------

Ready to contribute? Here's how to set up `json2xml` for local development.

1. Fork the `json2xml` repo on GitHub.
2. Clone your fork locally::

    $ git clone git@github.com:your_name_here/json2xml.git

3. Install your local copy using uv (recommended) or pip::

    $ cd json2xml/
    $ uv venv
    $ source .venv/bin/activate
    $ uv pip install -e ".[dev]"

4. Create a branch for local development::

    $ git checkout -b name-of-your-bugfix-or-feature

   Now you can make your changes locally.

5. When you're done making changes, check that your changes pass linting and the
   tests::

    $ make check-all  # Runs lint, typecheck, and tests
    
    # Or individually:
    $ ruff check json2xml tests
    $ uvx ty check json2xml tests
    $ pytest tests/

6. Commit your changes and push your branch to GitHub::

    $ git add .
    $ git commit -m "Your detailed description of your changes."
    $ git push origin name-of-your-bugfix-or-feature

7. Submit a pull request through the GitHub website.

Rust Extension Development
--------------------------

The ``json2xml-rs`` Rust extension provides ~57-129x faster performance in the current benchmark. If you want to contribute to the Rust extension:

**Prerequisites**

Install Rust and maturin::

    $ curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
    $ uv pip install maturin

**Building the Extension**

::

    # Build and install in development mode
    $ cd rust
    $ uv pip install -e .
    
    # Or using maturin directly
    $ maturin develop --release

**Running Rust Tests**

::

    $ pytest tests/test_rust_dicttoxml.py -v

**Running Benchmarks**

::

    $ python benchmarks/benchmark_rust.py

**Rust Code Structure**

The Rust code is located in ``rust/src/lib.rs`` and includes:

- ``escape_xml()`` - XML character escaping
- ``wrap_cdata()`` - CDATA section wrapping
- ``convert_dict()`` - Dictionary to XML conversion
- ``convert_list()`` - List to XML conversion
- ``dicttoxml()`` - Main entry point exposed to Python

When making changes to the Rust code:

1. Ensure all existing tests pass
2. Add tests for new functionality
3. Run ``cargo fmt`` to format Rust code
4. Run ``cargo clippy`` for linting
5. Verify Python compatibility tests pass

Pull Request Guidelines
-----------------------

The self-review guidelines under `AI-assisted contributions`_ apply to every
pull request.

1. Start with a short summary, preferably in your own words. Explain what
   changes and why. For a bug fix, link to the report or show a failing
   example and explain the impact.
2. Add tests for behavior changes. For new features, update the docs,
   docstrings and feature list in ``README.rst``.
3. Keep compatibility with the Python versions supported in
   ``pyproject.toml``, including PyPy. List the checks you ran, their results
   and any relevant checks you couldn't run.

Tips
----

To run a subset of tests::


    $ python -m unittest tests.test_json2xml

Deploying
---------

A reminder for maintainers on how to deploy:

#. Update the version in ``pyproject.toml`` and ``json2xml/__init__.py``, then
   regenerate ``uv.lock`` without unrelated dependency upgrades.
#. Add matching, versioned entries to ``HISTORY.rst`` and ``RELEASE_NOTES.md``.
   Include security advisories, compatibility changes, upgrade instructions,
   merged pull requests, and a comparison link from the previous Python tag.
   Keep the date marked unreleased until publication is scheduled.
#. Run ``make check-all``, ``make test-rust``, ``uv lock --check``, and
   ``uv audit --locked``. Record any unavailable checks accurately. Build the
   wheel and source distribution, verify their version and requirements, and
   run Twine metadata checks. Wait for the release commit's hosted CI to pass.
#. Confirm the release date and target commit. Generate the GitHub changelog
   from the previous Python ``v*`` tag, not an intervening ``rust-v*`` tag.
   Combine the generated pull-request list with the matching curated release
   section from ``RELEASE_NOTES.md``; do not paste notes for older releases.
#. Replace the unreleased markers with the release date and publish the
   GitHub release against the verified commit using the matching ``v*`` tag.
   The published-release workflow builds and uploads the Python package to
   PyPI. Do not also run a duplicate manual upload. Use
   ``uv publish dist/*`` only as an intentional alternative publication path.
#. Verify the GitHub release notes and PyPI version, then smoke-test a fresh
   installation and check the resolved dependencies. A successful GitHub
   release creation alone does not establish that the PyPI upload succeeded.
