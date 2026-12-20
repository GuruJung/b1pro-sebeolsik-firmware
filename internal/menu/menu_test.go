package menu

import (
	"bufio"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/manager"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/packagefile"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/testfixture"
)

func TestOnlyFreshApproval(t *testing.T) {
	for _, tc := range []struct {
		input, action string
		approved      bool
	}{
		{"\n", "install", false}, {"1", "install", false}, {"yes\n", "install", false}, {"1\n", "install", true}, {"1\n1\n", "restore", false}, {"0\n", "restore", false},
		{"1\r\n", "install-dev", true}, {"1 \n", "install-dev", false}, {" 1\n", "install-dev", false}, {"1\n", "install-dev", true},
	} {
		c := &Console{Context: t.Context(), In: bufio.NewReader(strings.NewReader(tc.input)), Out: io.Discard, ResetInput: func() error { return nil }}
		if c.Confirm(manager.Summary{Request: manager.Request{Action: tc.action}, Package: &packagefile.Package{}}) != tc.approved {
			t.Fatal(tc)
		}
	}
}

func TestDevelopmentSummary(t *testing.T) {
	for _, tc := range []struct{ variant, launcher, version, shown string }{
		{packagefile.Classic, "지원", "1.0.0-dev", "1.0.0-dev"},
		{packagefile.Standalone, "미지원", "", "없음"},
	} {
		p := &packagefile.Package{
			Kind: packagefile.Development, Variant: tc.variant, Version: tc.version,
			Commit: strings.Repeat("a", 40), CreatedAt: "2026-12-17T00:00:00Z",
		}
		var out strings.Builder
		c := &Console{Context: t.Context(), In: bufio.NewReader(strings.NewReader("1\n")), Out: &out,
			ResetInput: func() error { return io.ErrUnexpectedEOF }}
		if c.Confirm(manager.Summary{Request: manager.Request{Action: "install-dev", Source: "release.b1fw"},
			Package: p, BackupPath: "saved.b1fw"}) {
			t.Fatal("approval despite failed input reset")
		}
		for _, text := range []string{"3434:071A", "세벌식 390 · Launcher " + tc.launcher, "개발용 · 미서명",
			"출처를 확인할 수 없습니다", "직접 빌드한 파일", "안전성을 보증하지 않습니다", "빌드 " + p.Commit,
			"파일 버전 " + tc.shown, p.CreatedAt, fmt.Sprintf("SHA-256(패키지) %x", p.Digest),
			"파일 release.b1fw", "백업 완료 · saved.b1fw", "키맵과 Bluetooth 페어링"} {
			if !strings.Contains(out.String(), text) {
				t.Fatalf("missing %s in %s", text, out.String())
			}
		}
		for _, text := range []string{"배포판", "배포자 서명 확인", "설치 불가"} {
			if strings.Contains(out.String(), text) {
				t.Fatal(out.String())
			}
		}
	}
}

func TestFileFiltering(t *testing.T) {
	dir := t.TempDir()
	image := testfixture.Synthetic(2)
	backup, err := packagefile.Snapshot(image, "nRF52840-test")
	if err != nil {
		t.Fatal(err)
	}
	for name, data := range map[string][]byte{
		"release.b1fw": packagefile.TestDevelopment(image, packagefile.Classic),
		"backup.b1fw":  packagefile.TestDevelopment(image, packagefile.Standalone),
		"dev.b1fw":     backup,
		"damaged.b1fw": []byte("bad"),
	} {
		if err := os.WriteFile(filepath.Join(dir, name), data, 0600); err != nil {
			t.Fatal(err)
		}
	}
	for _, tc := range []struct{ action, names string }{
		{"install-dev", "backup.b1fw release.b1fw"}, {"install", ""}, {"restore", "dev.b1fw"},
		{"verify", "backup.b1fw damaged.b1fw dev.b1fw release.b1fw"}, {"unknown", ""},
	} {
		var out strings.Builder
		c := &Console{Context: t.Context(), In: bufio.NewReader(strings.NewReader("0\n")), Out: &out}
		if _, ok := c.File(tc.action, []string{dir}, nil); ok {
			t.Fatal("canceled")
		}
		for _, name := range []string{"backup.b1fw", "release.b1fw", "damaged.b1fw", "dev.b1fw"} {
			if strings.Contains(out.String(), name) != strings.Contains(tc.names, name) {
				t.Fatal(tc.action, out.String())
			}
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
