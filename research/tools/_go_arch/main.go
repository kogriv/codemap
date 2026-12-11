package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"go/parser"
	"go/token"
	"io"
	"os"
	"os/exec"
	"path"
	"path/filepath"
	"reflect"
	"sort"
	"strconv"
	"strings"
)

type Config struct {
	GoVersion string            `json:"go_version"`
	GOOS      string            `json:"goos"`
	GOARCH    string            `json:"goarch"`
	CGO       string            `json:"cgo_enabled"`
	Workspace string            `json:"workspace"`
	Tags      string            `json:"tags"`
	BuildEnv  map[string]string `json:"build_env"`
}
type Evidence struct {
	File   string `json:"file"`
	Line   int    `json:"line"`
	Import string `json:"import"`
}
type Edge struct {
	From     string     `json:"from"`
	To       string     `json:"to"`
	Evidence []Evidence `json:"evidence"`
}
type Package struct {
	Name  string   `json:"name"`
	Files []string `json:"files"`
	Tests []string `json:"tests"`
}
type Snapshot struct {
	Schema   int       `json:"schema"`
	Revision string    `json:"revision"`
	Module   string    `json:"module"`
	Config   Config    `json:"config"`
	Packages []Package `json:"packages"`
	Edges    []Edge    `json:"edges"`
}
type Rule struct {
	ID   string   `json:"id"`
	From string   `json:"from"`
	Deny []string `json:"deny"`
}
type Policy struct {
	Rules []Rule `json:"rules"`
}
type Violation struct {
	Rule string `json:"rule"`
	Edge Edge   `json:"edge"`
}
type Check struct {
	Status     string      `json:"status"`
	Violations []Violation `json:"violations"`
}
type Impact struct {
	Package  string   `json:"package"`
	Distance int      `json:"distance"`
	Chain    []string `json:"chain"`
	Snapshot string   `json:"snapshot"`
}
type Review struct {
	Status     string   `json:"status"`
	Production []string `json:"production_paths"`
	Tests      []string `json:"test_only_paths"`
	Other      []string `json:"other_paths"`
	Changed    []string `json:"changed_packages"`
	Direct     []string `json:"direct_dependents"`
	Transitive []string `json:"transitive_dependents"`
	Evidence   []Impact `json:"impact"`
}
type listPackage struct {
	Dir, ImportPath                                       string
	GoFiles, CgoFiles, TestGoFiles, XTestGoFiles, Imports []string
	Incomplete                                            bool
	Error                                                 *json.RawMessage
	DepsErrors                                            []json.RawMessage
	Module                                                *struct {
		Path, Dir string
		Main      bool
	}
}

func strict(data []byte, v any) error {
	d := json.NewDecoder(bytes.NewReader(data))
	d.DisallowUnknownFields()
	if err := d.Decode(v); err != nil {
		return err
	}
	if err := d.Decode(new(any)); err != io.EOF {
		return errors.New("trailing JSON")
	}
	return nil
}
func readJSON(file string, v any) error {
	b, e := os.ReadFile(file)
	if e != nil {
		return e
	}
	return strict(b, v)
}
func cleanPath(s string) bool {
	return s != "" && s != "." && !strings.ContainsAny(s, "\\\x00\r\n") && !strings.HasPrefix(s, "/") && path.Clean(s) == s && s != ".." && !strings.HasPrefix(s, "../")
}
func pkgName(s string) bool { return s == "." || (cleanPath(s) && !strings.ContainsAny(s, " \t:*?[]")) }
func sortedUnique(xs []string) []string {
	sort.Strings(xs)
	r := []string{}
	for _, x := range xs {
		if len(r) == 0 || r[len(r)-1] != x {
			r = append(r, x)
		}
	}
	return r
}
func normalizeTags(s string) string {
	return strings.Join(sortedUnique(strings.FieldsFunc(s, func(r rune) bool { return r == ',' || r == ' ' || r == '\t' || r == '\n' })), ",")
}
func localName(mod, imp string) (string, bool) {
	if imp == mod {
		return ".", true
	}
	if strings.HasPrefix(imp, mod+"/") {
		return strings.TrimPrefix(imp, mod+"/"), true
	}
	return "", false
}
func capture(root, revision, tags string) (Snapshot, error) {
	s := Snapshot{Schema: 1, Revision: revision, Packages: []Package{}, Edges: []Edge{}}
	abs, e := filepath.Abs(root)
	if e != nil {
		return s, e
	}
	env := append(os.Environ(), "GOWORK=off", "CGO_ENABLED=0", "GOFLAGS=")
	run := func(args ...string) ([]byte, error) {
		c := exec.Command("go", args...)
		c.Dir = abs
		c.Env = env
		b, err := c.Output()
		if err != nil {
			var exitErr *exec.ExitError
			if errors.As(err, &exitErr) {
				return nil, fmt.Errorf("go metadata command failed: %w: %s", err, strings.TrimSpace(string(exitErr.Stderr)))
			}
			return nil, fmt.Errorf("go metadata command failed: %w", err)
		}
		return b, nil
	}
	b, e := run("env", "-json", "GOVERSION", "GOOS", "GOARCH", "CGO_ENABLED", "GOWORK", "GOEXPERIMENT", "GOAMD64", "GO386", "GOARM", "GOARM64", "GOMIPS", "GOMIPS64", "GOPPC64", "GORISCV64", "GOWASM")
	if e != nil {
		return s, e
	}
	var cfg map[string]string
	if e = json.Unmarshal(b, &cfg); e != nil {
		return s, e
	}
	buildEnv := map[string]string{}
	for _, key := range buildEnvKeys {
		buildEnv[key] = cfg[key]
	}
	s.Config = Config{cfg["GOVERSION"], cfg["GOOS"], cfg["GOARCH"], cfg["CGO_ENABLED"], "off", normalizeTags(tags), buildEnv}
	b, e = run("list", "-m", "-json")
	if e != nil {
		return s, e
	}
	var mod struct {
		Path, Dir string
		Main      bool
	}
	if e = json.Unmarshal(b, &mod); e != nil {
		return s, e
	}
	if !mod.Main || mod.Path == "" || mod.Dir == "" {
		return s, errors.New("main module required")
	}
	if filepath.Clean(mod.Dir) != filepath.Clean(abs) {
		return s, errors.New("root must be the main module directory")
	}
	s.Module = mod.Path
	args := []string{"list", "-json", "-mod=readonly"}
	if s.Config.Tags != "" {
		args = append(args, "-tags", s.Config.Tags)
	}
	args = append(args, "./...")
	b, e = run(args...)
	if e != nil {
		return s, e
	}
	dec := json.NewDecoder(bytes.NewReader(b))
	ps := []listPackage{}
	for {
		var p listPackage
		e = dec.Decode(&p)
		if e == io.EOF {
			break
		}
		if e != nil {
			return s, e
		}
		if p.Incomplete || p.Error != nil || len(p.DepsErrors) > 0 {
			return s, errors.New("incomplete package metadata")
		}
		if p.Module != nil && p.Module.Main && p.Module.Path == s.Module {
			ps = append(ps, p)
		}
	}
	names := map[string]bool{}
	for _, p := range ps {
		n, ok := localName(s.Module, p.ImportPath)
		if !ok {
			return s, errors.New("invalid module package")
		}
		names[n] = true
	}
	// An import with the module path prefix can belong to a nested dependency
	// module. Resolve those candidates before deciding that an edge is local.
	external := map[string]bool{}
	unresolved := []string{}
	for _, p := range ps {
		for _, imp := range p.Imports {
			if n, ok := localName(s.Module, imp); ok && !names[n] {
				unresolved = append(unresolved, imp)
			}
		}
	}
	unresolved = sortedUnique(unresolved)
	if len(unresolved) > 0 {
		args := []string{"list", "-json", "-mod=readonly"}
		if s.Config.Tags != "" {
			args = append(args, "-tags", s.Config.Tags)
		}
		args = append(args, unresolved...)
		data, err := run(args...)
		if err != nil {
			return s, err
		}
		d := json.NewDecoder(bytes.NewReader(data))
		for {
			var p listPackage
			err = d.Decode(&p)
			if err == io.EOF {
				break
			}
			if err != nil {
				return s, err
			}
			if p.Incomplete || p.Error != nil || len(p.DepsErrors) > 0 || p.Module == nil || p.Module.Main {
				return s, errors.New("unmappable module import")
			}
			external[p.ImportPath] = true
		}
		for _, imp := range unresolved {
			if !external[imp] {
				return s, errors.New("unresolved import metadata")
			}
		}
	}
	for _, p := range ps {
		n, _ := localName(s.Module, p.ImportPath)
		q := Package{Name: n, Files: []string{}, Tests: []string{}}
		evs := map[string][]Evidence{}
		source := func(file string, test bool) error {
			full := filepath.Join(p.Dir, file)
			rel, err := filepath.Rel(mod.Dir, full)
			if err != nil {
				return err
			}
			rel = filepath.ToSlash(rel)
			if !cleanPath(rel) {
				return errors.New("source outside module")
			}
			if test {
				q.Tests = append(q.Tests, rel)
				return nil
			}
			q.Files = append(q.Files, rel)
			fs := token.NewFileSet()
			f, err := parser.ParseFile(fs, full, nil, parser.ImportsOnly)
			if err != nil {
				return errors.New("cannot parse active production source")
			}
			for _, im := range f.Imports {
				v, err := strconv.Unquote(im.Path.Value)
				if err != nil {
					return err
				}
				evs[v] = append(evs[v], Evidence{rel, fs.PositionFor(im.Path.Pos(), false).Line, v})
			}
			return nil
		}
		for _, f := range append(append([]string{}, p.GoFiles...), p.CgoFiles...) {
			if e = source(f, false); e != nil {
				return s, e
			}
		}
		for _, f := range append(append([]string{}, p.TestGoFiles...), p.XTestGoFiles...) {
			if e = source(f, true); e != nil {
				return s, e
			}
		}
		q.Files = sortedUnique(q.Files)
		q.Tests = sortedUnique(q.Tests)
		s.Packages = append(s.Packages, q)
		for _, imp := range p.Imports {
			if external[imp] {
				continue
			}
			to, ok := localName(s.Module, imp)
			if !ok {
				continue
			}
			if !names[to] || len(evs[imp]) == 0 {
				return s, errors.New("unmappable production edge")
			}
			es := evs[imp]
			sort.Slice(es, func(i, j int) bool {
				if es[i].File != es[j].File {
					return es[i].File < es[j].File
				}
				return es[i].Line < es[j].Line
			})
			s.Edges = append(s.Edges, Edge{n, to, es})
		}
	}
	sort.Slice(s.Packages, func(i, j int) bool { return s.Packages[i].Name < s.Packages[j].Name })
	sort.Slice(s.Edges, func(i, j int) bool {
		a, b := s.Edges[i], s.Edges[j]
		if a.From != b.From {
			return a.From < b.From
		}
		return a.To < b.To
	})
	return s, validate(s)
}

var buildEnvKeys = []string{"GOEXPERIMENT", "GOAMD64", "GO386", "GOARM", "GOARM64", "GOMIPS", "GOMIPS64", "GOPPC64", "GORISCV64", "GOWASM"}

func validate(s Snapshot) error {
	if len(s.Packages) == 0 || s.Edges == nil || len(s.Config.BuildEnv) != len(buildEnvKeys) {
		return errors.New("missing snapshot metadata")
	}
	for _, key := range buildEnvKeys {
		if _, ok := s.Config.BuildEnv[key]; !ok {
			return errors.New("missing build environment")
		}
	}
	version := strings.Split(strings.TrimPrefix(s.Config.GoVersion, "go"), ".")
	if len(version) < 2 || version[0] != "1" {
		return errors.New("Go 1.24 or newer required")
	}
	minor, err := strconv.Atoi(version[1])
	if err != nil || minor < 24 {
		return errors.New("Go 1.24 or newer required")
	}
	if s.Schema != 1 || s.Module == "" || strings.ContainsAny(s.Module, "\\ \r\n") || strings.HasPrefix(s.Module, "/") || s.Config.GoVersion == "" || s.Config.GOOS == "" || s.Config.GOARCH == "" || s.Config.CGO != "0" || s.Config.Workspace != "off" || s.Config.Tags != normalizeTags(s.Config.Tags) {
		return errors.New("invalid snapshot configuration")
	}
	names := map[string]Package{}
	files := map[string]bool{}
	for _, p := range s.Packages {
		if !pkgName(p.Name) {
			return errors.New("invalid package name")
		}
		if _, ok := names[p.Name]; ok {
			return errors.New("duplicate package")
		}
		names[p.Name] = p
		for _, f := range append(append([]string{}, p.Files...), p.Tests...) {
			if !cleanPath(f) || !strings.HasSuffix(f, ".go") || files[f] || path.Dir(f) != p.Name {
				return errors.New("invalid source mapping")
			}
			files[f] = true
		}
		if len(p.Files)+len(p.Tests) == 0 {
			return errors.New("missing active files")
		}
	}
	edges := map[string]bool{}
	for _, e := range s.Edges {
		p, ok := names[e.From]
		if !ok {
			return errors.New("unknown edge source")
		}
		if _, ok := names[e.To]; !ok {
			return errors.New("unknown edge target")
		}
		key := e.From + "\x00" + e.To
		if edges[key] || len(e.Evidence) == 0 {
			return errors.New("invalid edge provenance")
		}
		edges[key] = true
		imp := s.Module
		if e.To != "." {
			imp += "/" + e.To
		}
		for _, v := range e.Evidence {
			found := false
			for _, f := range p.Files {
				if f == v.File {
					found = true
				}
			}
			if !found || v.Line < 1 || v.Import != imp {
				return errors.New("invalid import provenance")
			}
		}
	}
	return nil
}
func pattern(p string) bool {
	if p == "**" {
		return true
	}
	if strings.HasSuffix(p, "/**") {
		p = strings.TrimSuffix(p, "/**")
	}
	return pkgName(p) && !strings.Contains(p, "*")
}
func match(p, n string) bool {
	if p == "**" {
		return true
	}
	if strings.HasSuffix(p, "/**") {
		p = strings.TrimSuffix(p, "/**")
		return p == "." || n == p || strings.HasPrefix(n, p+"/")
	}
	return p == n
}
func check(s Snapshot, p *Policy) (Check, int, error) {
	r := Check{"unconfigured", []Violation{}}
	if e := validate(s); e != nil {
		return r, 2, e
	}
	if p == nil {
		return r, 0, nil
	}
	if p.Rules == nil {
		return r, 2, errors.New("policy requires rules array")
	}
	ids := map[string]bool{}
	for _, v := range p.Rules {
		if v.ID == "" || ids[v.ID] || !pattern(v.From) || len(v.Deny) == 0 {
			return r, 2, errors.New("invalid policy rule")
		}
		ids[v.ID] = true
		for _, d := range v.Deny {
			if !pattern(d) {
				return r, 2, errors.New("invalid deny pattern")
			}
		}
	}
	r.Status = "pass"
	for _, v := range p.Rules {
		for _, e := range s.Edges {
			if match(v.From, e.From) {
				for _, d := range v.Deny {
					if match(d, e.To) {
						r.Violations = append(r.Violations, Violation{v.ID, e})
						break
					}
				}
			}
		}
	}
	sort.Slice(r.Violations, func(i, j int) bool {
		a, b := r.Violations[i], r.Violations[j]
		return a.Rule+"\x00"+a.Edge.From+"\x00"+a.Edge.To < b.Rule+"\x00"+b.Edge.From+"\x00"+b.Edge.To
	})
	if len(r.Violations) > 0 {
		r.Status = "violation"
		return r, 1, nil
	}
	return r, 0, nil
}

type change struct {
	old, new string
}

func parseDiff(b []byte) ([]change, error) {
	r := []change{}
	if len(b) == 0 {
		return r, nil
	}
	if b[len(b)-1] != 0 {
		return nil, errors.New("diff must be NUL terminated")
	}
	tokens := strings.Split(string(b[:len(b)-1]), "\x00")
	for i := 0; i < len(tokens); {
		s := tokens[i]
		i++
		if s == "" {
			return nil, errors.New("empty diff status")
		}
		c := s[0]
		count := 1
		if c == 'R' || c == 'C' {
			count = 2
			if len(s) == 1 {
				return nil, errors.New("missing rename score")
			}
			score, e := strconv.Atoi(s[1:])
			if e != nil || score < 0 || score > 100 {
				return nil, errors.New("invalid rename score")
			}
		} else if len(s) != 1 || !strings.ContainsRune("AMDT", rune(c)) {
			return nil, errors.New("unsupported diff status")
		}
		if i+count > len(tokens) {
			return nil, errors.New("truncated diff")
		}
		a := tokens[i]
		i++
		if !cleanPath(a) {
			return nil, errors.New("invalid diff path")
		}
		v := change{old: a, new: a}
		if c == 'A' {
			v.old = ""
		}
		if c == 'D' {
			v.new = ""
		}
		if count == 2 {
			v.new = tokens[i]
			i++
			if c == 'C' {
				v.old = ""
			}
			if !cleanPath(v.new) {
				return nil, errors.New("invalid diff path")
			}
		}
		r = append(r, v)
	}
	return r, nil
}
func review(base, head Snapshot, diff []byte) (Review, error) {
	r := Review{Status: "complete", Production: []string{}, Tests: []string{}, Other: []string{}, Changed: []string{}, Direct: []string{}, Transitive: []string{}, Evidence: []Impact{}}
	if e := validate(base); e != nil {
		return r, e
	}
	if e := validate(head); e != nil {
		return r, e
	}
	if base.Module != head.Module || !reflect.DeepEqual(base.Config, head.Config) {
		return r, errors.New("incompatible snapshot build identity")
	}
	cs, e := parseDiff(diff)
	if e != nil {
		return r, e
	}
	type mapping struct {
		pkg  string
		prod bool
	}
	maps := []map[string]mapping{{}, {}}
	for i, s := range []Snapshot{base, head} {
		for _, p := range s.Packages {
			for _, f := range p.Files {
				maps[i][f] = mapping{p.Name, true}
			}
			for _, f := range p.Tests {
				maps[i][f] = mapping{p.Name, false}
			}
		}
	}
	seeds := []map[string]bool{{}, {}}
	classes := map[string]int{}
	for _, c := range cs {
		for i, f := range []string{c.old, c.new} {
			if f == "" {
				continue
			}
			m, ok := maps[i][f]
			class := 1
			if ok {
				class = 2
				if m.prod {
					class = 3
					seeds[i][m.pkg] = true
					r.Changed = append(r.Changed, m.pkg)
				}
			}
			if class > classes[f] {
				classes[f] = class
			}
		}
	}
	for f, c := range classes {
		switch c {
		case 3:
			r.Production = append(r.Production, f)
		case 2:
			r.Tests = append(r.Tests, f)
		default:
			r.Other = append(r.Other, f)
		}
	}
	r.Changed = sortedUnique(r.Changed)
	changed := map[string]bool{}
	for _, n := range r.Changed {
		changed[n] = true
	}
	direct := map[string]bool{}
	trans := map[string]bool{}
	for i, s := range []Snapshot{base, head} {
		rev := map[string][]string{}
		for _, e := range s.Edges {
			rev[e.To] = append(rev[e.To], e.From)
		}
		for n := range rev {
			rev[n] = sortedUnique(rev[n])
		}
		queue := []Impact{}
		seen := map[string]bool{}
		ss := []string{}
		for n := range seeds[i] {
			ss = append(ss, n)
		}
		sort.Strings(ss)
		label := []string{"base", "head"}[i]
		for _, n := range ss {
			seen[n] = true
			queue = append(queue, Impact{n, 0, []string{n}, label})
		}
		for pos := 0; pos < len(queue); pos++ {
			v := queue[pos]
			r.Evidence = append(r.Evidence, v)
			for _, n := range rev[v.Package] {
				if !changed[n] {
					if v.Distance == 0 {
						direct[n] = true
					} else {
						trans[n] = true
					}
				}
				if !seen[n] {
					seen[n] = true
					chain := append(append([]string{}, v.Chain...), n)
					queue = append(queue, Impact{n, v.Distance + 1, chain, label})
				}
			}
		}
	}
	for n := range direct {
		r.Direct = append(r.Direct, n)
	}
	for n := range trans {
		if !direct[n] {
			r.Transitive = append(r.Transitive, n)
		}
	}
	r.Production = sortedUnique(r.Production)
	r.Tests = sortedUnique(r.Tests)
	r.Other = sortedUnique(r.Other)
	r.Direct = sortedUnique(r.Direct)
	r.Transitive = sortedUnique(r.Transitive)
	sort.Slice(r.Evidence, func(i, j int) bool {
		a, b := r.Evidence[i], r.Evidence[j]
		if a.Snapshot != b.Snapshot {
			return a.Snapshot < b.Snapshot
		}
		if a.Distance != b.Distance {
			return a.Distance < b.Distance
		}
		return a.Package < b.Package
	})
	return r, nil
}
func execute(args []string) (any, int, error) {
	if len(args) == 0 {
		return nil, 2, errors.New("expected snapshot, check or review")
	}
	fs := flag.NewFlagSet(args[0], flag.ContinueOnError)
	fs.SetOutput(io.Discard)
	switch args[0] {
	case "snapshot":
		root := fs.String("root", "", "module root")
		revision := fs.String("revision", "", "revision label")
		tags := fs.String("tags", "", "build tags")
		if e := fs.Parse(args[1:]); e != nil {
			return nil, 2, e
		}
		if *root == "" || fs.NArg() != 0 {
			return nil, 2, errors.New("snapshot requires --root")
		}
		s, e := capture(*root, *revision, *tags)
		if e != nil {
			return nil, 2, e
		}
		return s, 0, nil
	case "check":
		file := fs.String("snapshot", "", "snapshot JSON")
		policy := fs.String("policy", "", "policy JSON")
		if e := fs.Parse(args[1:]); e != nil {
			return nil, 2, e
		}
		if *file == "" || fs.NArg() != 0 {
			return nil, 2, errors.New("check requires --snapshot")
		}
		var s Snapshot
		if e := readJSON(*file, &s); e != nil {
			return nil, 2, e
		}
		var p *Policy
		if *policy != "" {
			p = &Policy{}
			if e := readJSON(*policy, p); e != nil {
				return nil, 2, e
			}
		}
		return check(s, p)
	case "review":
		b := fs.String("base", "", "base snapshot")
		h := fs.String("head", "", "head snapshot")
		d := fs.String("diff", "", "Git name-status -z bytes")
		if e := fs.Parse(args[1:]); e != nil {
			return nil, 2, e
		}
		if *b == "" || *h == "" || *d == "" || fs.NArg() != 0 {
			return nil, 2, errors.New("review requires --base, --head and --diff")
		}
		var base, head Snapshot
		if e := readJSON(*b, &base); e != nil {
			return nil, 2, e
		}
		if e := readJSON(*h, &head); e != nil {
			return nil, 2, e
		}
		data, e := os.ReadFile(*d)
		if e != nil {
			return nil, 2, e
		}
		r, e := review(base, head, data)
		if e != nil {
			return nil, 2, e
		}
		return r, 0, nil
	default:
		return nil, 2, errors.New("unknown command")
	}
}
func main() {
	r, code, e := execute(os.Args[1:])
	if e != nil {
		r = struct {
			Status string `json:"status"`
			Error  string `json:"error"`
		}{"invalid", e.Error()}
	}
	enc := json.NewEncoder(os.Stdout)
	enc.SetIndent("", "  ")
	if e := enc.Encode(r); e != nil {
		os.Exit(2)
	}
	os.Exit(code)
}
