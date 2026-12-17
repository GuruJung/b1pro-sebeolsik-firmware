package menu

import (
	"bufio"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/manager"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/packagefile"
	"io"
	"strings"
	"testing"
)

func TestOnlyFreshApproval(t *testing.T) {
	for _, tc := range []struct {
		input, action string
		approved      bool
	}{
		{"\n", "install", false}, {"1", "install", false}, {"yes\n", "install", false}, {"1\n", "install", true}, {"1\n1\n", "restore", false}, {"0\n", "restore", false},
	} {
		c := &Console{Context: t.Context(), In: bufio.NewReader(strings.NewReader(tc.input)), Out: io.Discard, ResetInput: func() error { return nil }}
		if c.Confirm(manager.Summary{Request: manager.Request{Action: tc.action}, Package: &packagefile.Package{}}) != tc.approved {
			t.Fatal(tc)
		}
	}
}
