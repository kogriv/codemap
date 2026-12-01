# Named dispatch in test reachability (R1-C107)

A full repo-scoped build can link a test or its helper to a core function
registered through an internal decorator factory. The join uses the canonical
module-level registry instance and exact string key. The registrar and dispatch
method must use the same source-visible instance dictionary.

```python
class Registry:
    def __init__(self):
        self.handlers = {}

    def command(self, key):
        def decorate(handler):
            self.handlers[key] = handler
            return handler

        return decorate

    def dispatch(self, key, *args, **kwargs):
        return self.handlers[key](*args, **kwargs)


api = Registry()
command = api.command


@command("status")
def status(value, *, prefix):
    return prefix + value
```

A test can import `api` through a stable import, module alias or re-export and
call `api.dispatch("status", "status", prefix="public ")`. The first positional
argument selects the key. Extra positional and named arguments are supported
when the dispatcher directly forwards the corresponding `*args` or `**kwargs`.
The registrar still takes one positional string literal. A separate
`Registry()` has its own registrations, even for identical keys.

The constructor takes no arguments and initializes a fresh empty dictionary.
The handler must be an identifiable module-level function. Dynamic keys, call-site
unpacking, keywords that collide with the receiver or key, duplicate
registrations, shadowed or unstable bindings, class or external framework
registries, and other decorator or lookup semantics fall outside this shape.

The added edge is `calls:named-dispatch`, with heuristic confidence. Both
`tests` and `covers` use their existing reachability walk and report the named
dispatch caveat when relevant. A test reached only through heuristic call edges
has low confidence. Exact-only call queries exclude the route, while an ordinary
call between the same two functions keeps its own grade and takes precedence. A static match describes
potential reachability. Runtime execution and assertions require separate evidence.

The consumer pass runs for full repo builds in both tiers, including incremental
builds. Older graphs remain readable and gain the route on rebuild. Thin builds
omit test function nodes.
