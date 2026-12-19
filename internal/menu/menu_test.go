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

func TestVariantAtConfirmation(t *testing.T) {
	for _, tc := range []struct{ variant, text string }{
		{packagefile.Classic, "기존판 · Launcher 지원"},
		{packagefile.Standalone, "배포판 · Launcher 미지원"},
	} {
		var out strings.Builder
		c := &Console{Context: t.Context(), In: bufio.NewReader(strings.NewReader("0\n")), Out: &out, ResetInput: func() error { return nil }}
		p := &packagefile.Package{Kind: packagefile.Release, Variant: tc.variant, Version: "1.0.0"}
		if c.Confirm(manager.Summary{Request: manager.Request{Action: "install", Source: "renamed.b1fw"}, Package: p}) || !strings.Contains(out.String(), tc.text) {
			t.Fatal(out.String())
		}
		for _, text := range []string{"3434:071A", "파일 버전 1.0.0", "배포자 서명 확인"} {
			if !strings.Contains(out.String(), text) {
				t.Fatal(out.String())
			}
		}
		if tc.variant == packagefile.Standalone && !strings.Contains(out.String(), "적용하지 않으며 공장 초기화 때도 지우지 않습니다") {
			t.Fatal("missing Launcher data notice")
		}
	}
}
