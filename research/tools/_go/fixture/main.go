package fixture

import "example.invalid/gofixture/lib"

type unrelated struct{}

func (unrelated) Run() int { return 0 }

func direct() {
	var a lib.A
	a.Run()
	unrelated{}.Run()
	lib.Identity[int](1)
}

func dispatch(r lib.Runner) { r.Run() }
