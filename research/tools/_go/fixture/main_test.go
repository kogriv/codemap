package fixture_test

import (
	"testing"

	"example.invalid/gofixture/lib"
)

func TestDirect(t *testing.T) {
	var a lib.A
	a.Run()
}
