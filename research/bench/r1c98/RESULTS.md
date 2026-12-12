# R1-C98 — watcher lifetime and output exclusion

2026-12-12 · [Reproduction](../../../gaps/watch_lifetime_2026-12-12.md) ·
[Decisions and acceptance](../../../docs/design/watch_lifetime.md) ·
[Operation](../../../docs/incremental.md#watch-lifetime-and-locks)

The baseline was `cdc4f4444cdcfb7ef9f593d6c413003c3eeafaed`. Two separately
launched writers, one under uv, rebuilt the same output for the same edit
after their shell wrappers exited. A JSON server with an open stdin also
survived and reloaded. The baseline experiment used uv 0.9.18.

## Candidate

Applied the patch to an isolated checkout of that base and verified file
hashes. The acceptance host was Linux on m99, with two CPUs allocated,
CPython 3.12.16, uv 0.13.7 and MCP SDK 2.3.0. All invocations imported the
checkout. The [process probe](lifetime.py) runs each wrapper in its own
session and adopts orphaned children for cleanup. Only the shell receives
SIGTERM in the owner-loss tests. Server stdin stays open.

| Case | Result |
|---|---|
| Two simultaneous launches, missing graph, alias of containing directory | One live writer, one refusal with status 2 |
| Idle writer, 60 s poll | Exited in 0.252 s |
| Idle writer via uv, 60 s poll | Exited in 0.227 s |
| MCP STDIO via uv, open stdin | Exited in 0.102 s |
| JSON STDIO, open stdin | Exited in 0.102 s |
| Autonomous writer and two readers | One stale startup rebuild and one rebuild after the edit. Both readers agreed on the node count before and after the edit |
| Autonomous reader | Answered after its wrapper exited and shut down on EOF |

Each time is a single observation from signalling the wrapper until the
group was reaped. The acceptance bound for idle exit was 3 s. A writer
already publishing may take longer. These observations do not cover
Windows, arbitrary launcher chains or network filesystem locks.

The focused suite passed 118 tests. It includes a stale output with the
graph and metadata checked byte-for-byte, PID diagnostics, independent
outputs, lock handover after SIGKILL and startup errors, publication
boundaries, unsafe filesystem entries, invalid intervals, plain serve,
embedded callers and normal EOF.

The first complete pytest run exposed stale installed 0.0.53 metadata and
a stale list of real components in the R1-C37 mutation fixture. The rerun
used an isolated environment with 0.0.54 metadata. The fixture now lists
`watch_lifetime` alongside `watch`. All assertions and the architecture
contract are unchanged. The focused rerun includes both previously failing
test modules.

Full pytest on the final code passed **1,618 tests** in 319.14 s. Three
optional integrations skipped because `ccc`, `readtags` and `scip` were
absent from PATH. The strict current architecture check passed all 13
declared layers and the eager import cycle rule. The diff touches the CLI
entry point shared by 123 test consumers. Its signature is unchanged.

## Replay

From the checkout in a Linux environment with the test dependencies,
`uv` on PATH and the MCP extra installed, run the following commands.
The process probe uses a temporary source tree. Set an absolute
`PYTHONPATH` so its child processes load the same checkout.

```sh
export PYTHONPATH="$PWD"
python -m pytest -q tests/test_r1c98_watch_lifetime.py tests/test_m32_watch.py \
  tests/test_m3_serve.py tests/test_mcp_surface_contract.py \
  tests/test_r1c25_provenance.py tests/test_r1c37_rule_mutation.py
python research/bench/r1c98/lifetime.py
python -m pytest -q -ra -p no:cacheprovider
out=$(mktemp -d)
python -m codemap build codemap --consumer tests --consumer research/bench/r1c98 --docs docs --mode full -o "$out/graph.json"
python -m codemap check --graph "$out/graph.json" --root . --require-contract --require-current
```
