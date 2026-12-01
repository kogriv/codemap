"""Source-only join for literal calls through an internal decorator registry."""

from __future__ import annotations

import ast
from collections import Counter, defaultdict
from dataclasses import dataclass
from importlib.util import resolve_name

from codemap.extract.behavior import _shadow_map
from codemap.model import Edge, confidence_of

_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
_SCOPES = (*_FUNCTIONS, ast.ClassDef, ast.Lambda, ast.ListComp, ast.SetComp,
           ast.DictComp, ast.GeneratorExp)


def _body(node):
    body = node.body
    return body[1:] if ast.get_docstring(node) is not None else body


def _parameters(node, count, *, variadic=False):
    args = node.args
    positional = args.posonlyargs + args.args
    if (len(positional) == count and not node.decorator_list
            and not (args.defaults or args.kwonlyargs)
            and (variadic or not (args.vararg or args.kwarg))):
        return tuple(arg.arg for arg in positional)
    return (None,) * count


def _mapping_slot(node, receiver, key):
    match node:
        case ast.Subscript(value=ast.Attribute(value=ast.Name(id=obj), attr=field),
                           slice=ast.Name(id=index)) if obj == receiver and index == key:
            return field
    return None


def _registrar(method, receiver, key):
    match _body(method):
        case [ast.FunctionDef(name=name) as decorator, ast.Return(value=ast.Name(id=result))] if name == result:
            handler, = _parameters(decorator, 1)
            if handler in (None, receiver, key) or name in (receiver, key):
                return None
            match _body(decorator):
                case [ast.Assign(targets=[slot], value=ast.Name(id=value)),
                      ast.Return(value=ast.Name(id=returned))] if value == returned == handler:
                    return _mapping_slot(slot, receiver, key)
    return None


@dataclass(frozen=True)
class _Dispatcher:
    field: str
    receiver: str
    key: str
    positional_payload: bool
    keyword_payload: bool

    def literal_key(self, call):
        if not call.args or not isinstance(call.args[0], ast.Constant):
            return None
        key = call.args[0].value
        if not isinstance(key, str):
            return None
        if len(call.args) > 1 and not self.positional_payload:
            return None
        if any(isinstance(arg, ast.Starred) for arg in call.args[1:]):
            return None
        if call.keywords and not self.keyword_payload:
            return None
        if any(kw.arg in (None, self.receiver, self.key) for kw in call.keywords):
            return None
        return key


def _dispatcher(method):
    receiver, key = _parameters(method, 2, variadic=True)
    if receiver is None:
        return None
    match _body(method):
        case [ast.Return(value=ast.Call() as call)] | [ast.Expr(value=ast.Call() as call)]:
            field = _mapping_slot(call.func, receiver, key)
            if not field:
                return None
            positional, keywords = method.args.vararg, method.args.kwarg
            if positional or keywords:
                # Forward each declared payload channel directly and unchanged.
                match call.args:
                    case [ast.Starred(value=ast.Name(id=name))] if positional and name == positional.arg:
                        pass
                    case [] if positional is None:
                        pass
                    case _:
                        return None
                match call.keywords:
                    case [ast.keyword(arg=None, value=ast.Name(id=name))] if keywords and name == keywords.arg:
                        pass
                    case [] if keywords is None:
                        pass
                    case _:
                        return None
            elif any(isinstance(n, ast.NamedExpr) for n in ast.walk(method)):
                # Keep the original direct dispatcher without payload parameters.
                return None
            return _Dispatcher(field, receiver, key, bool(positional), bool(keywords))
    return None


def _scope_nodes(body):
    for node in body:
        yield node
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            # Comprehension iteration targets are local, but walrus targets escape.
            yield from (n.target for n in ast.walk(node) if isinstance(n, ast.NamedExpr))
        elif not isinstance(node, _SCOPES):
            yield from _scope_nodes(ast.iter_child_nodes(node))


def _bound_names(node):
    match node:
        case ast.Name(id=name, ctx=ast.Store() | ast.Del()) | ast.arg(arg=name):
            return (name,)
        case ast.FunctionDef(name=name) | ast.AsyncFunctionDef(name=name) | ast.ClassDef(name=name):
            return (name,)
        case ast.Import(names=names):
            return tuple(a.asname or a.name.split(".")[0] for a in names)
        case ast.ImportFrom(names=names):
            return tuple(a.asname or a.name for a in names)
        case ast.Global(names=names) | ast.Nonlocal(names=names):
            return names
        case ast.ExceptHandler(name=name) | ast.MatchAs(name=name) | ast.MatchStar(name=name) | ast.MatchMapping(rest=name):
            return (name,) if name else ()
    return ()


def _registry(cls):
    """Map ordinary method names to the fresh instance dict they share."""
    if cls.bases or cls.keywords or cls.decorator_list:
        return {}, {}
    methods = {n.name: n for n in cls.body if isinstance(n, ast.FunctionDef)}
    counts = Counter(name for n in _scope_nodes(cls.body) for name in _bound_names(n))
    if any(name.startswith("__") and name != "__init__" for name in counts):
        return {}, {}
    init = methods.get("__init__")
    if init is None or counts["__init__"] != 1:
        return {}, {}
    receiver, = _parameters(init, 1)
    fields = {}
    for stmt in _body(init):
        match stmt:
            case ast.Assign(targets=[ast.Attribute() as target], value=value):
                pass
            case ast.AnnAssign(target=ast.Attribute() as target, value=value):
                pass
            case _:
                return {}, {}
        if not isinstance(target.value, ast.Name) or target.value.id != receiver or counts[target.attr]:
            return {}, {}
        if isinstance(value, ast.Dict) and not value.keys:
            fields[target.attr] = target
        elif not isinstance(value, ast.Constant):
            return {}, {}

    registrars, dispatchers = {}, {}
    for name, method in methods.items():
        if counts[name] != 1 or name in fields or name == "__init__":
            continue
        receiver, key = _parameters(method, 2)
        if receiver is not None and (field := _registrar(method, receiver, key)):
            registrars[name] = field
        if dispatcher := _dispatcher(method):
            dispatchers[name] = dispatcher

    shared = fields.keys() & set(registrars.values()) & {d.field for d in dispatchers.values()}
    # Any other access to a candidate attribute could mutate or replace the dict.
    supported = {methods[name] for name in registrars.keys() | dispatchers.keys()}
    for stmt in cls.body:
        if stmt in supported:
            continue
        for node in ast.walk(stmt):
            if (isinstance(node, ast.Attribute) and node.attr in shared
                    and node is not fields[node.attr]):
                shared.discard(node.attr)
    return ({name: field for name, field in registrars.items() if field in shared},
            {name: dispatcher for name, dispatcher in dispatchers.items() if dispatcher.field in shared})


@dataclass(frozen=True)
class _Instance:
    module: str
    name: str
    cls: str


@dataclass(frozen=True)
class _Method:
    instance: _Instance
    name: str


class _Module:
    def __init__(self, mid, tree, *, package=False, imports=None):
        self.id, self.tree = mid, tree
        self.bindings = {}
        self.lines = {}
        self.counts = Counter(name for n in _scope_nodes(tree.body) for name in _bound_names(n))
        # Explicit global writes and a star import can invalidate module bindings.
        for node in ast.walk(tree):
            if isinstance(node, ast.Global):
                self.counts.update(node.names)
        if self.counts["*"]:
            return
        if imports is not None:
            self.bindings.update(imports)
        for stmt in tree.body:
            self.lines.update(dict.fromkeys(_bound_names(stmt), stmt.lineno))
            match stmt:
                case ast.Import() | ast.ImportFrom() if imports is None:
                    self.bindings.update(self._imports(stmt, package))
                case ast.Assign(targets=[ast.Name(id=name)], value=value):
                    self.bindings[name] = value
                    self.lines[name] = stmt.lineno
                case ast.AnnAssign(target=ast.Name(id=name), value=value) if value is not None:
                    self.bindings[name] = value
                    self.lines[name] = stmt.lineno
                case ast.ClassDef(name=name):
                    self.bindings[name] = stmt

    def _imports(self, stmt, package):
        if isinstance(stmt, ast.Import):
            return {a.asname or a.name.split(".")[0]: a.name if a.asname else a.name.split(".")[0]
                    for a in stmt.names}
        parent = self.id if package else self.id.rpartition(".")[0]
        module = stmt.module or ""
        if stmt.level:
            try:
                module = resolve_name("." * stmt.level + module, parent)
            except ImportError:
                return {}
        return {a.asname or a.name: f"{module}.{a.name}" for a in stmt.names}


class _RegistryIndex:
    def __init__(self, graph, base, index):
        self.modules = {}
        self.classes = {}
        self.registrations = defaultdict(list)
        self.uncertain = set()
        self.mutated = set()
        # A supported class needs an initializer and at least two ordinary methods.
        methods = Counter()
        initializers = set()
        for edge in graph.edges:
            if edge.type == "contains" and graph.nodes[edge.source].kind == "class":
                if graph.nodes[edge.target].kind == "function":
                    methods[edge.source] += 1
                    if edge.target == edge.source + ".__init__":
                        initializers.add(edge.source)

        def load(mid):
            node = graph.nodes[mid]
            if not node.file or node.extras.get("root") != "core":
                return
            path = base / node.file
            try:
                tree = ast.parse(path.read_bytes())
            except (OSError, SyntaxError, ValueError):
                return
            module = self.modules[mid] = _Module(mid, tree, package=path.name == "__init__.py")
            return module

        candidates = {cid for cid in initializers if methods[cid] >= 3}
        for mid in sorted({cid.rpartition(".")[0] for cid in candidates} & index.module_set):
            module = load(mid)
            if module is None:
                continue
            for name, stmt in module.bindings.items():
                cid = f"{mid}.{name}"
                if cid in candidates and module.counts[name] == 1 and isinstance(stmt, ast.ClassDef):
                    registrars, dispatchers = _registry(stmt)
                    if registrars:
                        self.classes[cid] = registrars, dispatchers
        if not self.classes:
            return
        for mid in sorted(index.module_set - self.modules.keys()):
            load(mid)
        for module in self.modules.values():
            self._find_mutations(module)
        for module in self.modules.values():
            self._register(graph, module)

    def _path(self, path, seen):
        if path in self.modules:
            parent, _, name = path.rpartition(".")
            if parent not in self.modules or not self.modules[parent].counts[name]:
                return path
        parent, _, name = path.rpartition(".")
        module = self.modules.get(parent)
        return self._binding(module, name, seen) if module else None

    def _binding(self, module, name, seen, before=None):
        marker = (module.id, name)
        if (marker in seen or module.counts[name] != 1
                or (before is not None and module.lines.get(name, before) >= before)):
            return None
        seen = seen | {marker}
        value = module.bindings.get(name)
        if isinstance(value, str):
            # `from . import submodule` can name the submodule itself.
            if value == f"{module.id}.{name}" and value in self.modules:
                return value
            return self._path(value, seen)
        if isinstance(value, ast.ClassDef):
            cid = f"{module.id}.{name}"
            return cid if cid in self.classes else None
        if isinstance(value, ast.Call) and not (value.args or value.keywords):
            cls = self._resolve(value.func, module, seen, before=value.lineno)
            if isinstance(cls, str) and cls in self.classes:
                return _Instance(module.id, name, cls)
        # Only a direct bound registrar alias is supported as a value assignment.
        if isinstance(value, ast.Attribute):
            method = self._resolve(value, module, seen, before=value.lineno)
            if isinstance(method, _Method) and method.name in self.classes[method.instance.cls][0]:
                return method
        return None

    def _resolve(self, expr, module, seen=frozenset(), blocked=frozenset(), before=None):
        if isinstance(expr, ast.Name) and expr.id not in blocked:
            return self._binding(module, expr.id, seen, before)
        if isinstance(expr, ast.Attribute):
            value = self._resolve(expr.value, module, seen, blocked, before)
            if isinstance(value, _Instance):
                return _Method(value, expr.attr)
            if isinstance(value, str) and value in self.modules:
                return self._path(f"{value}.{expr.attr}", seen)
        return None

    def _find_mutations(self, module):
        for node, blocked, _ in _sites(module.tree, (ast.Attribute, ast.Subscript)):
            receiver = self._resolve(node.value, module, blocked=blocked)
            if isinstance(node.ctx, ast.Load):
                if (isinstance(receiver, _Instance) and isinstance(node, ast.Attribute)
                        and node.attr in self.classes[receiver.cls][0].values()):
                    # External access can let the mapping escape the supported registrar.
                    self.mutated.add(receiver)
                continue
            if isinstance(receiver, _Method):
                self.mutated.add(receiver.instance)
            elif isinstance(receiver, _Instance) or receiver in self.classes:
                self.mutated.add(receiver)
            elif isinstance(receiver, str) and receiver in self.modules and isinstance(node, ast.Attribute):
                value = self._path(f"{receiver}.{node.attr}", frozenset())
                if isinstance(value, (_Instance, _Method)) or value in self.classes:
                    self.mutated.add(value.instance if isinstance(value, _Method) else value)

    def _register(self, graph, module):
        # Count call sites before filtering handlers: an unrepresentable earlier
        # definition may still have registered its function at import time.
        definitions = [n for n in module.tree.body if isinstance(n, _FUNCTIONS)]
        definition_counts = Counter(n.name for n in definitions)
        surviving = {n.name: n for n in definitions}
        handlers = {id(n.decorator_list[0]): n for n in surviving.values()
                    if len(n.decorator_list) == 1 and module.counts[n.name] == definition_counts[n.name]}
        for call, blocked, in_function in _sites(module.tree, ast.Call):
            handler = handlers.get(id(call))
            method = self._resolve(call.func, module, blocked=blocked,
                                   before=None if in_function else call.lineno)
            if not isinstance(method, _Method):
                continue
            field = self.classes[method.instance.cls][0].get(method.name)
            if field is None:
                continue
            key = _literal_key(call)
            if key is None:
                self.uncertain.add((method.instance, field))
                continue
            target = None
            if handler is not None:
                node = graph.nodes.get(f"{module.id}.{handler.name}")
                if (node and node.kind == "function" and node.extras.get("root") == "core"
                        and node.lineno in (handler.lineno, call.lineno)):
                    target = node.id
            self.registrations[method.instance, key].append((field, target))

    def consumer_calls(self, module):
        if not self.registrations:
            return
        tree = module.tree
        replaced = _shadow_map(tree)[0]

        for call, blocked, in_function in _sites(tree, ast.Call, replaced):
            if not in_function:
                continue
            method = self._resolve(call.func, module, blocked=blocked)
            if not isinstance(method, _Method):
                continue
            dispatcher = self.classes[method.instance.cls][1].get(method.name)
            if dispatcher is None or (key := dispatcher.literal_key(call)) is None:
                continue
            field = dispatcher.field
            targets = self.registrations.get((method.instance, key), ())
            if (len(targets) == 1 and targets[0][0] == field and targets[0][1]
                    and (method.instance, field) not in self.uncertain
                    and method.instance not in self.mutated
                    and method.instance.cls not in self.mutated):
                yield call, targets[0][1]


def _sites(tree, kinds, replaced=frozenset()):
    """Expressions paired with enclosing lexical bindings and their evaluation scope."""
    def visit(node, blocked, in_function):
        if id(node) in replaced:
            return
        if isinstance(node, (*_FUNCTIONS, ast.ClassDef)):
            for decorator in node.decorator_list:
                # Keep registrations and avoid attributing decorators to a function body.
                yield from visit(decorator, blocked, False)
            body_bindings = {name for n in _scope_nodes(node.body) for name in _bound_names(n)}
            if isinstance(node, ast.ClassDef):
                # A method's body does not capture the class namespace.
                for stmt in node.body:
                    scope = blocked if isinstance(stmt, _FUNCTIONS) else blocked | body_bindings
                    yield from visit(stmt, scope, False)
            else:
                names = body_bindings | {name for n in ast.iter_child_nodes(node.args)
                                         for name in _bound_names(n)}
                if "*" not in names:
                    for stmt in node.body:
                        yield from visit(stmt, blocked | names, True)
            return
        if isinstance(node, _SCOPES):
            return
        if isinstance(node, kinds):
            yield node, blocked, in_function
        for child in ast.iter_child_nodes(node):
            yield from visit(child, blocked, in_function)

    yield from visit(tree, frozenset(), False)


def _literal_key(call):
    match call:
        case ast.Call(args=[ast.Constant(value=str() as key)], keywords=[]):
            return key
    return None


def add_named_dispatch(graph, base, index, test_modules, source_for, consumer_imports):
    registries = _RegistryIndex(graph, base, index)
    if not registries.registrations:
        return
    modules = []
    for mid, file, tree, ranges in test_modules:
        # The ordinary consumer resolver also sees local imports. Only direct
        # module imports can serve as stable bindings for this join.
        imports = [stmt for stmt in tree.body if isinstance(stmt, (ast.Import, ast.ImportFrom))]
        symbols, aliases, _ = consumer_imports(ast.Module(body=imports, type_ignores=[]), index)
        module = _Module(mid, tree, imports={**symbols, **aliases})
        modules.append((module, file, ranges))
        registries._find_mutations(module)
        registries._register(graph, module)

    pairs = set()
    for module, file, ranges in modules:
        for call, target in registries.consumer_calls(module):
            source = source_for(call, module.id, ranges)
            node = graph.nodes[source]
            if node.kind == "function" and node.file == file:
                pairs.add((source, target))
    if not pairs:
        return
    pairs.difference_update(
        (edge.source, edge.target) for edge in graph.edges
        if edge.type == "calls" and (edge.source, edge.target) in pairs
        and confidence_of(edge, strict=False) != "heuristic"
    )
    for source, target in sorted(pairs):
        graph.add_edge(Edge("calls", source, target, extras={"resolution": "named-dispatch"}))
