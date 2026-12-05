"""Source proof for an immediate call through builtin getattr in core code."""

from __future__ import annotations

import ast
from collections import Counter
from functools import cached_property

from codemap.extract.gsource import _bound_names, _scope_nodes

_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
_DEFINITIONS = (*_FUNCTIONS, ast.ClassDef)
_GETATTR = frozenset({"getattr"})
_CUSTOM_LOOKUP = {"__init__", "__new__", "__getattribute__", "__getattr__"}


def _lookup_operands(node, builtins):
    match node:
        case ast.Call(func=ast.Name(id=getter), args=[receiver, ast.Constant(value=str() as name)],
                      keywords=[]) if getter in builtins and name.isidentifier():
            return receiver, name
    return None


def _first_receiver_escapes(body, receivers, lookup_loads):
    """Treat other loads as possible escapes, ordered only by outer statement."""
    first_use = {}
    if receivers:
        for index, stmt in enumerate(body):
            for node in ast.walk(stmt):
                if (isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
                        and node.id in receivers and node not in lookup_loads):
                    first_use.setdefault(node.id, index)
    return first_use


def _constructor_name(expr):
    match expr:
        case ast.Call(func=ast.Name(id=name), args=[], keywords=[]):
            # Private names can be mangled in methods. __class__ can be a cell.
            if not name.startswith("__"):
                return name
    return None


def _bindings(node):
    yield from _bound_names(node)
    if isinstance(node, (*_DEFINITIONS, ast.Lambda)):
        # The lexical walker skips nested definitions. Walrus targets in their
        # defaults, decorators and bases can still bind in the enclosing scope.
        for field, value in ast.iter_fields(node):
            if field not in ("body", "type_params"):
                for header in value if isinstance(value, list) else (value,):
                    if isinstance(header, ast.AST):
                        for part in ast.walk(header):
                            if isinstance(part, ast.NamedExpr):
                                yield part.target.id
    elif hasattr(ast, "TypeAlias") and isinstance(node, ast.TypeAlias):
        yield node.name.id


def _attribute_writes(nodes):
    """Names with visible attribute writes, including dictionary-based mutations."""
    for node in nodes:
        match node:
            case ast.Attribute(value=ast.Name(id=name), ctx=ast.Store() | ast.Del()):
                yield name
            case ast.Attribute(value=ast.Name(id=name), attr="__dict__"):
                yield name
            case ast.Subscript(value=ast.Name(id="__builtins__"), ctx=ast.Store() | ast.Del()):
                yield "__builtins__"
            case ast.Call(func=ast.Name(id="setattr" | "delattr"), args=[ast.Name(id=name), *_]):
                yield name


class LiteralGetattr:
    def __init__(self, tree, modpath, nodes):
        self.tree = tree
        self.modpath = modpath
        self.nodes = nodes
        self._class_methods = {}

    @cached_property
    def _module(self):
        bindings = Counter(name for n in _scope_nodes(self.tree.body) for name in _bindings(n))
        if any(bindings[name] for name in ("getattr", "__builtins__", "*")):
            return set(), {}, _GETATTR

        # A global declaration anywhere can expose a write to the module binding.
        all_nodes = list(ast.walk(self.tree))
        builtin_modules = {"__builtins__", "builtins"}
        for node in all_nodes:
            if isinstance(node, ast.Global):
                bindings.update(node.names)
            elif isinstance(node, ast.Import):
                builtin_modules.update(a.asname for a in node.names
                                       if a.name == "builtins" and a.asname)
        mutated = set(_attribute_writes(all_nodes))
        if bindings["getattr"] or bindings["__builtins__"] or builtin_modules & mutated:
            return set(), {}, _GETATTR

        owners = set()
        classes = {}
        for stmt in self.tree.body:
            if isinstance(stmt, _FUNCTIONS):
                owners.add(stmt)
            if not isinstance(stmt, ast.ClassDef) or getattr(stmt, "type_params", ()):
                continue
            owners.update(fn for fn in stmt.body if isinstance(fn, _FUNCTIONS))
            if (bindings[stmt.name] == 1 and stmt.name not in mutated
                    and not (stmt.bases or stmt.keywords or stmt.decorator_list)):
                classes[stmt.name] = stmt
        lookups = _GETATTR if bindings["hasattr"] else _GETATTR | {"hasattr"}
        return owners, classes, lookups

    def _methods(self, class_name, cls):
        class_id = f"{self.modpath}.{class_name}"
        node = self.nodes.get(class_id)
        if node is None or node.kind != "class" or node.lineno != cls.lineno:
            return {}
        bindings = Counter(name for part in _scope_nodes(cls.body) for name in _bindings(part))
        if _CUSTOM_LOOKUP.intersection(bindings) or bindings["*"]:
            return {}
        methods = {}
        for fn in cls.body:
            if (isinstance(fn, _FUNCTIONS) and bindings[fn.name] == 1
                    and not fn.decorator_list and not fn.name.startswith("__")):
                target = f"{class_id}.{fn.name}"
                node = self.nodes.get(target)
                if node is not None and node.kind == "function" and node.lineno == fn.lineno:
                    methods[fn.name] = target
        return methods

    def targets(self, fnode, calls):
        if not any(_lookup_operands(call.func, _GETATTR) for call in calls):
            return {}
        owners, classes, lookups = self._module
        if not classes or fnode not in owners or getattr(fnode, "type_params", ()):
            return {}

        bindings = Counter(arg.arg for arg in ast.iter_child_nodes(fnode.args)
                           if isinstance(arg, ast.arg))
        assignments = {}
        sites = []
        lookup_loads = {}
        scope_nodes = []
        for index, stmt in enumerate(fnode.body):
            match stmt:
                case ast.Assign(targets=[ast.Name(id=name)], value=value):
                    if class_name := _constructor_name(value):
                        assignments[name] = index, class_name
            for part in _scope_nodes((stmt,)):
                scope_nodes.append(part)
                bindings.update(_bindings(part))
                if isinstance(part, _DEFINITIONS):
                    # A closure can write an enclosing receiver through nonlocal.
                    for child in ast.walk(part):
                        if isinstance(child, ast.Nonlocal):
                            bindings.update(child.names)
                if isinstance(part, ast.Call):
                    if operands := _lookup_operands(part.func, _GETATTR):
                        sites.append((index, part, *operands))
                    if (lookup := _lookup_operands(part, lookups)) and isinstance(lookup[0], ast.Name):
                        receiver, member = lookup
                        if part.func.id == "hasattr" or member not in {"__dict__", "__class__"}:
                            lookup_loads[receiver] = part.func.id
        if bindings["getattr"] or bindings["*"]:
            return {}

        mutated = set(_attribute_writes(scope_nodes))
        local_receivers = {receiver.id for _, _, receiver, _ in sites
                           if isinstance(receiver, ast.Name) and receiver.id in assignments}
        read_only = {load for load, getter in lookup_loads.items() if not bindings[getter]}
        first_escape = _first_receiver_escapes(fnode.body, local_receivers, read_only)
        targets = {}
        for index, call, receiver, member in sites:
            class_name = _constructor_name(receiver)
            if isinstance(receiver, ast.Name):
                name = receiver.id
                assignment = assignments.get(name)
                if (assignment is None or assignment[0] >= index
                        or bindings[name] != 1 or name in mutated
                        or first_escape.get(name, index + 1) <= index):
                    continue
                class_name = assignment[1]
            if class_name not in classes or bindings[class_name]:
                continue
            if class_name not in self._class_methods:
                self._class_methods[class_name] = self._methods(class_name, classes[class_name])
            if target := self._class_methods[class_name].get(member):
                targets[call] = target
        return targets
