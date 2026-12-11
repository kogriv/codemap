package lib

type Runner interface {
	Run()
}

type A struct{}

func (*A) Run() {}

type B struct{}

func (B) Run() {}

func Identity[T any](value T) T { return value }
