package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"go/ast"
	"go/token"
	"go/types"
	"os"
	"os/exec"
	"path/filepath"
	"sort"
	"strconv"
	"strings"

	"golang.org/x/tools/go/packages"
)

type location struct {
	File string `json:"file"`
	Line int    `json:"line"`
	Col  int    `json:"column,omitempty"`
}

type symbol struct {
	location
	Package  string `json:"package"`
	Name     string `json:"name"`
	Receiver string `json:"receiver,omitempty"`
}

type query struct {
	ID      string   `json:"id"`
	Kind    string   `json:"kind"`
	Scope   string   `json:"scope"`
	Use     location `json:"use"`
	Target  symbol   `json:"target"`
	Package string   `json:"package"`
}

type item struct {
	Symbol      *symbol `json:"symbol,omitempty"`
	Target      *symbol `json:"target,omitempty"`
	From        string  `json:"from,omitempty"`
	To          string  `json:"to,omitempty"`
	PointerOnly *bool   `json:"pointer_only,omitempty"`
}

type answer struct {
	Status   string `json:"status"`
	Reason   string `json:"reason,omitempty"`
	Dispatch string `json:"dispatch,omitempty"`
	Items    []item `json:"items"`
}

type sourceFile struct {
	Package    string `json:"package"`
	Scope      string `json:"scope"`
	ImportFrom string `json:"import_from"`
}

type declaration struct {
	Symbol symbol `json:"symbol"`
	Kind   string `json:"kind"`
}

type call struct {
	Use      location
	Owner    *symbol
	Target   symbol
	Dispatch string
}

type state struct {
	root, module     string
	files            map[string]sourceFile
	decls            map[symbol]string
	types            map[symbol]*types.TypeName
	calls            []call
	callLines        map[string]map[int]int
	interfaceMethods map[symbol]bool
	imports          map[string]map[item]bool
}

func (s *state) relative(path string) string {
	name, err := filepath.Rel(s.root, path)
	if err != nil || name == ".." || strings.HasPrefix(name, "../") ||
		strings.Contains("/"+name+"/", "/vendor/") {
		return ""
	}
	return filepath.ToSlash(name)
}

func (s *state) position(fset *token.FileSet, pos token.Pos) location {
	p := fset.PositionFor(pos, false)
	return location{s.relative(p.Filename), p.Line, p.Column}
}

func (s *state) identity(fset *token.FileSet, obj types.Object) symbol {
	out := symbol{location: s.position(fset, obj.Pos()), Name: obj.Name()}
	if obj.Pkg() != nil {
		out.Package = obj.Pkg().Path()
	}
	if fn, ok := obj.(*types.Func); ok && fn.Signature().Recv() != nil {
		t := fn.Signature().Recv().Type()
		if ptr, ok := t.(*types.Pointer); ok {
			t = ptr.Elem()
			out.Receiver = "*"
		}
		if named, ok := t.(interface{ Obj() *types.TypeName }); ok {
			out.Receiver += named.Obj().Name()
		} else {
			out.Receiver = ""
		}
	}
	return out
}

func callee(info *types.Info, expr ast.Expr) (*ast.Ident, *types.Func) {
	switch e := ast.Unparen(expr).(type) {
	case *ast.IndexExpr:
		id, fn := callee(info, e.X)
		if _, ok := info.Instances[id]; ok {
			return id, fn
		}
	case *ast.IndexListExpr:
		return callee(info, e.X)
	case *ast.SelectorExpr:
		fn, _ := info.Uses[e.Sel].(*types.Func)
		return e.Sel, fn
	case *ast.Ident:
		fn, _ := info.Uses[e].(*types.Func)
		return e, fn
	}
	return nil, nil
}

func (s *state) collect(pkg *packages.Package, scope string) {
	for _, file := range pkg.Syntax {
		path := s.position(pkg.Fset, file.Pos()).File
		test := strings.HasSuffix(path, "_test.go")
		if path == "" || ast.IsGenerated(file) || test != (scope == "test") {
			continue
		}
		from := pkg.PkgPath
		if pkg.ForTest != "" {
			from = pkg.ForTest
		}
		s.files[path] = sourceFile{pkg.PkgPath, scope, from}
		for _, spec := range file.Imports {
			var obj types.Object
			if spec.Name != nil {
				obj = pkg.TypesInfo.Defs[spec.Name]
			} else {
				obj = pkg.TypesInfo.Implicits[spec]
			}
			if imp, ok := obj.(*types.PkgName); ok {
				to := imp.Imported().Path()
				importPath, _ := strconv.Unquote(spec.Path.Value)
				if dependency := pkg.Imports[importPath]; to != from && dependency != nil &&
					dependency.Module != nil && dependency.Module.Main && dependency.Module.Path == s.module {
					s.imports[scope][item{From: from, To: to}] = true
				}
			}
		}
		for _, decl := range file.Decls {
			var owner *symbol
			if fn, ok := decl.(*ast.FuncDecl); ok {
				if obj := pkg.TypesInfo.Defs[fn.Name]; obj != nil {
					sym := s.identity(pkg.Fset, obj)
					owner = &sym
				}
			}
			ast.Inspect(decl, func(node ast.Node) bool {
				if id, ok := node.(*ast.Ident); ok {
					switch obj := pkg.TypesInfo.Defs[id].(type) {
					case *types.Func:
						sym := s.identity(pkg.Fset, obj)
						s.decls[sym] = "func"
						if recv := obj.Signature().Recv(); recv != nil && types.IsInterface(recv.Type()) {
							s.interfaceMethods[sym] = true
						}
					case *types.TypeName:
						if obj.Parent() == pkg.Types.Scope() && !obj.IsAlias() {
							sym := s.identity(pkg.Fset, obj)
							s.decls[sym] = "type"
							s.types[sym] = obj
						}
					}
				}
				return visitCall(node, pkg, s, owner)
			})
		}
	}
}

func visitCall(node ast.Node, pkg *packages.Package, s *state, owner *symbol) bool {
	if expr, ok := node.(*ast.CallExpr); ok {
		pos := s.position(pkg.Fset, expr.Fun.Pos())
		if s.callLines[pos.File] == nil {
			s.callLines[pos.File] = map[int]int{}
		}
		s.callLines[pos.File][pos.Line]++
		id, fn := callee(pkg.TypesInfo, expr.Fun)
		if id != nil {
			end := s.position(pkg.Fset, id.Pos())
			if end.Line != pos.Line {
				s.callLines[pos.File][end.Line]++
			}
		}
		if fn != nil {
			dispatch := "static"
			if recv := fn.Signature().Recv(); recv != nil && types.IsInterface(recv.Type()) {
				dispatch = "interface"
			}
			s.calls = append(s.calls, call{s.position(pkg.Fset, id.Pos()), owner,
				s.identity(pkg.Fset, fn.Origin()), dispatch})
		}
	}
	return true
}

func matches(got, want symbol) bool {
	return got.File == want.File && got.Line == want.Line && got.Name == want.Name &&
		got.Package == want.Package && got.Receiver == want.Receiver && (want.Col == 0 || got.Col == want.Col)
}

func (s *state) solve(q query) answer {
	a := answer{Status: "ok", Items: []item{}}
	seen := map[string]bool{}
	add := func(i item) {
		key, _ := json.Marshal(i)
		if !seen[string(key)] {
			seen[string(key)] = true
			a.Items = append(a.Items, i)
		}
	}
	fail := func(status, reason string) answer {
		a.Status, a.Reason = status, reason
		return a
	}
	switch q.Kind {
	case "definition":
		if s.files[q.Use.File].Scope != q.Scope {
			return fail("missing", "use file is outside the active query scope")
		}
		for _, c := range s.calls {
			if c.Use == q.Use {
				if s.files[c.Target.File].Package != c.Target.Package || c.Target.File == "" {
					return fail("unsupported", "call target is outside the active local source")
				}
				a.Dispatch = c.Dispatch
				add(item{Symbol: &c.Target})
			}
		}
		if len(a.Items) == 0 {
			return fail("missing", "no typed direct call at this callee identifier position")
		}
	case "callers", "implementations":
		var targets []symbol
		wantKind := "func"
		if q.Kind == "implementations" {
			wantKind = "type"
		}
		for sym, kind := range s.decls {
			if kind == wantKind && matches(sym, q.Target) {
				targets = append(targets, sym)
			}
		}
		if len(targets) == 0 {
			return fail("missing", "target declaration is absent from the active source")
		}
		if len(targets) != 1 {
			return fail("ambiguous", "target matches multiple declarations")
		}
		target := targets[0]
		if q.Kind == "callers" {
			a.Dispatch = "static"
			if s.interfaceMethods[target] {
				a.Dispatch = "interface"
			}
			for _, c := range s.calls {
				if c.Target == target && s.files[c.Use.File].Scope == q.Scope {
					if c.Owner != nil {
						add(item{Symbol: c.Owner, Target: &target})
					} else {
						a.Status = "unsupported"
						a.Reason = "matching calls include a package initializer without a declaring function"
					}
				}
			}
			break
		}
		obj := s.types[target]
		if obj == nil {
			return fail("missing", "target type is unavailable")
		}
		iface, ok := obj.Type().Underlying().(*types.Interface)
		if !ok || !iface.IsMethodSet() {
			return fail("unsupported", "target is not a method-set interface")
		}
		for sym, candidate := range s.types {
			if s.files[sym.File].Scope != q.Scope || types.IsInterface(candidate.Type()) {
				continue
			}
			value := types.Implements(candidate.Type(), iface)
			pointer := types.Implements(types.NewPointer(candidate.Type()), iface)
			if value || pointer {
				only := !value
				add(item{Symbol: &sym, PointerOnly: &only})
			}
		}
	case "imports":
		active := map[string]bool{}
		for _, file := range s.files {
			active[file.ImportFrom] = true
		}
		if !active[q.Package] {
			return fail("missing", "source package is absent from the active source")
		}
		for dep := range s.imports[q.Scope] {
			if dep.From == q.Package && active[dep.To] {
				add(dep)
			}
		}
	}
	sort.Slice(a.Items, func(i, j int) bool {
		left, _ := json.Marshal(a.Items[i])
		right, _ := json.Marshal(a.Items[j])
		return bytes.Compare(left, right) < 0
	})
	return a
}

func validPath(path string) bool {
	return path != "" && path != "." && filepath.IsLocal(path) &&
		filepath.ToSlash(filepath.Clean(path)) == path && !strings.Contains(path, "\\")
}

func loadQueries(path string) ([]query, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	var manifest struct {
		Queries []query `json:"queries"`
	}
	if err := json.Unmarshal(data, &manifest); err != nil {
		return nil, err
	}
	ids := map[string]bool{}
	for _, q := range manifest.Queries {
		if q.ID == "" || ids[q.ID] || (q.Scope != "production" && q.Scope != "test") {
			return nil, fmt.Errorf("invalid or duplicate query ID or invalid scope: %q", q.ID)
		}
		ids[q.ID] = true
		switch q.Kind {
		case "definition":
			if validPath(q.Use.File) && q.Use.Line > 0 && q.Use.Col > 0 {
				continue
			}
		case "callers", "implementations":
			if validPath(q.Target.File) && q.Target.Line > 0 && q.Target.Col >= 0 &&
				q.Target.Name != "" && q.Target.Package != "" {
				continue
			}
		case "imports":
			if q.Package != "" {
				continue
			}
		}
		return nil, fmt.Errorf("invalid query %q (%s)", q.ID, q.Kind)
	}
	if len(ids) == 0 {
		return nil, errors.New("manifest contains no queries")
	}
	return manifest.Queries, nil
}

func run() error {
	rootFlag := flag.String("root", "", "source root containing go.mod")
	manifest := flag.String("manifest", "", "JSON query manifest")
	tags := flag.String("tags", "", "Go build tags")
	tests := flag.Bool("tests", true, "load test packages")
	revision := flag.String("revision", "", "source revision supplied by the collector")
	flag.Parse()
	if *rootFlag == "" || *manifest == "" {
		return errors.New("-root and -manifest are required")
	}
	queries, err := loadQueries(*manifest)
	if err != nil {
		return err
	}
	root, err := filepath.Abs(*rootFlag)
	if err != nil {
		return err
	}
	root, err = filepath.EvalSymlinks(root)
	if err != nil {
		return err
	}
	cmd := exec.Command("go", "env", "-json", "GOVERSION", "GOOS", "GOARCH", "CGO_ENABLED", "GOFLAGS", "GOMOD")
	cmd.Dir = root
	cmd.Env = append(os.Environ(), "GOWORK=off", "GOPACKAGESDRIVER=off")
	data, err := cmd.Output()
	if err != nil {
		return fmt.Errorf("go env: %w", err)
	}
	config := map[string]any{}
	if err := json.Unmarshal(data, &config); err != nil {
		return err
	}
	if config["GOMOD"] != filepath.Join(root, "go.mod") {
		return errors.New("-root must be a Go module root")
	}
	delete(config, "GOMOD")
	config["tags"], config["tests"], config["revision"] = *tags, *tests, *revision
	cfg := &packages.Config{
		Mode: packages.LoadSyntax | packages.NeedModule | packages.NeedForTest,
		Dir:  root, Env: cmd.Env, Tests: *tests,
		BuildFlags: []string{"-mod=readonly", "-tags=" + *tags},
	}
	pkgs, err := packages.Load(cfg, "./...")
	if err != nil {
		return err
	}
	if packages.PrintErrors(pkgs) != 0 {
		return errors.New("package loading/type checking failed; no baseline emitted")
	}
	s := state{root: root, files: map[string]sourceFile{}, decls: map[symbol]string{},
		types: map[symbol]*types.TypeName{}, callLines: map[string]map[int]int{}, interfaceMethods: map[symbol]bool{},
		imports: map[string]map[item]bool{"production": {}, "test": {}}}
	for _, pkg := range pkgs {
		if pkg.Module != nil && pkg.Module.Main && pkg.Module.Dir == root {
			s.module = pkg.Module.Path
			if pkg.ForTest != "" {
				s.collect(pkg, "test")
			} else {
				s.collect(pkg, "production")
			}
		}
	}
	if s.module == "" || len(s.files) == 0 {
		return errors.New("no active local Go source found")
	}
	config["module"] = s.module
	config["GOWORK"] = "off"
	var decls []declaration
	for sym, kind := range s.decls {
		decls = append(decls, declaration{sym, kind})
	}
	sort.Slice(decls, func(i, j int) bool {
		left, _ := json.Marshal(decls[i])
		right, _ := json.Marshal(decls[j])
		return bytes.Compare(left, right) < 0
	})
	answers := map[string]answer{}
	for _, q := range queries {
		if q.Scope == "test" && !*tests {
			answers[q.ID] = answer{Status: "unsupported", Reason: "tests disabled", Items: []item{}}
		} else {
			answers[q.ID] = s.solve(q)
		}
	}
	result := map[string]any{"tool": "native", "config": config, "queries": queries,
		"answers": answers, "files": s.files, "declarations": decls, "call_lines": s.callLines}
	enc := json.NewEncoder(os.Stdout)
	enc.SetIndent("", "  ")
	return enc.Encode(result)
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
