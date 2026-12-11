//go:build alternate

package fixture

import "example.invalid/gofixture/lib"

func alternate() {
	var a lib.A
	a.Run()
}
