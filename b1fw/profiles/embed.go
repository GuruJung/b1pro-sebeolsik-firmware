// Package profiles shares the device profile with the Python build tools.
package profiles

import "embed"

//go:embed b1pro-071a.json
var Device []byte

// trial.pub keeps this pattern valid in builds without a release key.
//
//go:embed *.pub
var keys embed.FS

// ReleaseKey never reads user-supplied files at run time.
func ReleaseKey() []byte {
	key, _ := keys.ReadFile("release.pub")
	return key
}
