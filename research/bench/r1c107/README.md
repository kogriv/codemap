# R1-C107 source survey

Run from the project root on m99 with Python 3.10 or newer. Point
`--click-checkout` at the archived R1-C132 Click Git checkout.

```sh
python3 research/bench/r1c107/survey.py --click-checkout /path/to/r1c132/click/src > r1c107-corpus.json
```

The driver uses the first eight distinct repos by `repo_order` with non-null
`pos` in the frozen RepoBench manifest. It requests each full commit SHA from
GitHub codeload. The separate Click 8.5.1 comparator reads the pinned Git object
from the archive checkout. Omitting the checkout option requests Click's same
commit from public codeload. No checkout files are modified. Archives stay in
memory, no modules are imported from them, and no tests run.

Each tree has a 32 MiB download limit, 128 MiB uncompressed archive limit,
512 KiB per Python file limit, 4,000 regular Python entry limit and 90-second
wall-clock budget. Status and counters distinguish failed or partial trees,
skips, unreadable encodings and parse failures. Absent counters mean zero
within the scanned portion. A timed-out worker contributes no file counts.
Test files are identified by path conventions. Submodule contents and
non-archive files are outside the sample.

The report contains public repo/commit and relative file locations, AST shapes,
and opaque equality IDs for literal values and receiver expressions. Receiver
IDs describe syntactic spellings or import bindings and can differ across
files. They do not prove object identity. API spellings are a review filter.
A known framework import is an origin hint. Unresolved calls may be local,
external or unrelated to named dispatch. URL route declarations and reversals,
Click decorators and methods, and task calls are included as review candidates.
Click command decorators can derive the name from the decorated function. Calls
through framework instances may require source review to establish their origin.

Shared-map evidence records a decorator closure assigning its callable into an
instance attribute subscript and a method directly returning a call through
that same attribute, both indexed by their method argument. Candidate pairs
add a simple same-file constructor binding and equal literal IDs. Direct
module-level bound aliases are included. The scan can miss cross-file bindings,
other registrars and wrapper forms. Pairs can include duplicates, shadowed or
rebound names, or keyword hints that do not bind the indexing parameter.

For the source review, open each public file at the reported commit using
`https://github.com/<repo>/blob/<commit>/<file>#L<line>`. Review candidate
pair site indices against the repo's zero-based `sites` list, check whether
they bind one stable instance and one callable under the same key, and mark
duplicates, shadows and incomplete evidence. Inspect repeated literal IDs
across receivers and framework forms separately. Keep the review to public
locations, shape labels and counts. RepoBench totals cover scanned files only
and exclude the Click comparator.
