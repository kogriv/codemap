# R1-C107 — named registry dispatch results

[Criteria N1–N5](../../../docs/design/named_test_dispatch.md) ·
[Implementation shape](../../../docs/design/named_dispatch.md) ·
[Pinned source survey](CORPUS.md).

The independent replay exercised two instances of the same registry class.
Both used the key `status`. The public case called through a helper and
passed positional and keyword payload to the registered function. Both
synthetic tests ran against the fixture and passed.

| Verification | Published 0.0.51 | R1-C107 candidate |
| --- | --- | --- |
| `tests` in fast and deep | Both handler queries returned empty test lists. | Each handler returned its own test with `low` confidence. |
| `covers` in fast and deep | Neither test reached a handler. | Each test reached only its own handler, including the helper call. |
| Graph | No named edges. | Two `calls:named-dispatch` edges in each tier. |
| MCP STDIO | — | `tests` and `covers` agreed with the CLI on both tiers, with answer format 13. |

[Replay driver](replay.py) · [Independent output](results/replay.json).
Run the driver in a clean environment with the published `codmap[mcp]==0.0.51`
installed and pass the candidate checkout path. The baseline subprocess
loads the wheel. The candidate subprocess loads source from that checkout.

The targeted suite passed 89 tests with normal capture. These include
duplicate-key, shadowed-name, dynamic-key, ordinary-call grade, and repo-scope
controls. Incremental and fresh builds agreed after a handler key change, a
consumer key change, and removal of a registration. The initial targeted
attempt found an import-order interaction between the new test's `capsys`
fixture and MCP's default stderr. The final test isolates that import.

The full suite passed with **1573 passed and 3 skipped** in 258.97 s on
Python 3.12.16 on m99. The skips were for the optional `ccc`, `readtags` and
`scip` CLIs. The strict architecture check passed on the rebuilt graph.
[Change-set review](results/change-set-review.md) identifies the affected
extractor, test query and template paths.

Codex `pde` agents on k99 implemented the feature and updated both managed
devkit instructions to v9. The final patch against `ce56847` had SHA-256
`965306cac20b2a10f08c585a07dd3689d8e970b96b706122ce3d8942e38d1273`.
The final two-CPU m99 slot ran from 17:58:33 to 18:03:44
Asia/Novosibirsk on 2026-11-24, exited 0 and was released.

The cited historical 359/361 figure still describes the independent manual
consumer audit. The public sample had no proven same-map pair, so the
independent replay supplies the positive evidence for this implementation.
