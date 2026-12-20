// Package menu contains line-oriented Korean prompts. Only Confirm reads input
// during a device operation, after the manager verifies normal USB mode.
package menu

import (
	"bufio"
	"context"
	"crypto/ed25519"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"unicode"

	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/manager"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/packagefile"
)

type Console struct {
	In             *bufio.Reader
	Out            io.Writer
	Context        context.Context
	ResetInput     func() error
	TerminalOutput bool
}

func (c *Console) Line(prompt string) (string, bool) {
	line, ok := c.readLine(prompt)
	return strings.TrimSpace(line), ok
}

func (c *Console) readLine(prompt string) (string, bool) {
	fmt.Fprint(c.Out, prompt+" > ")
	type response struct {
		line string
		ok   bool
	}
	done := make(chan response, 1)
	go func() {
		s, err := c.In.ReadString('\n')
		s = strings.TrimSuffix(s, "\n")
		done <- response{strings.TrimSuffix(s, "\r"), err == nil}
	}()
	select {
	case <-c.Context.Done():
		return "", false
	case r := <-done:
		return r.line, r.ok
	}
}
func (c *Console) Status(_ manager.Stage, s string) { fmt.Fprintln(c.Out, s) }
func (c *Console) Saved(path string) {
	fmt.Fprintf(c.Out, "백업 저장 및 재검증 완료 · %s\n", c.FileLabel(path))
}

// Diagnostics redirected to a pipe or file must not expose account paths.
func (c *Console) FileLabel(path string) string {
	if !c.TerminalOutput {
		path = filepath.Base(path)
	}
	return Display(path)
}

func Display(s string) string {
	return strings.Map(func(r rune) rune {
		if unicode.IsControl(r) || unicode.Is(unicode.Cf, r) {
			return '�'
		}
		return r
	}, s)
}
func Describe(p *packagefile.Package) string {
	version := p.Version
	if version == "" {
		version = "확인 불가"
		if p.Kind == packagefile.Development {
			version = "없음"
		}
	}
	var detail string
	switch p.Kind {
	case packagefile.Release:
		detail = "배포자 서명 확인 · 빌드 " + p.Commit
	case packagefile.Development:
		detail = "개발용 · 미서명 · 출처를 확인할 수 없습니다.\n" +
			"해시는 파일의 변경 여부만 확인하며 제작자나 안전성을 보증하지 않습니다.\n" +
			"신뢰하는 소스에서 직접 빌드한 파일만 사용하세요.\n빌드 " + p.Commit
	case packagefile.Backup:
		detail = "개인 백업 · 출처 미인증 · " + Display(p.BoardID)
	}
	classic, standalone := "세벌식 390", "세벌식 390"
	if p.Kind == packagefile.Release {
		classic += " 기존판"
		standalone += " 배포판"
	}
	switch p.Variant {
	case packagefile.Classic:
		detail = classic + " · Launcher 지원\n" + detail
	case packagefile.Standalone:
		detail = standalone + " · Launcher 미지원\n" +
			"기본 키맵만 사용합니다. 저장된 Launcher 사용자 배정과 매크로를 적용하지 않으며 공장 초기화 때도 지우지 않습니다.\n" + detail
	}
	return fmt.Sprintf("Keychron B1 Pro ANSI 3434:071A\n%s\n파일 버전 %s · %s\n사양 및 무결성 검사 통과 · SHA-256(패키지) %x", detail, version, p.CreatedAt, p.Digest)
}
func (c *Console) yes(question string) bool {
	// Discard lines pasted ahead of time, including the OS console queue.
	if c.ResetInput == nil || c.ResetInput() != nil {
		return false
	}
	c.In.Discard(c.In.Buffered())
	s, ok := c.readLine(question + " [1 확인 / 0 취소, 기본 취소]")
	return ok && s == "1"
}
func (c *Console) Confirm(s manager.Summary) bool {
	fmt.Fprintf(c.Out, "\n[4/6] 최종 확인\n파일 %s\n%s\n", c.FileLabel(s.Source), Describe(s.Package))
	action := "설치를"
	if s.Action == "restore" {
		action = "복원을"
		fmt.Fprintln(c.Out, "현재 상태는 자동 백업되지 않습니다. 다른 사람이 만든 백업은 복원하지 마세요.")
		if !c.yes("직접 만든 백업입니까?") {
			return false
		}
	} else {
		if s.Action == "install-dev" {
			action = "개발용 펌웨어 설치를"
		}
		fmt.Fprintln(c.Out, "백업 완료 ·", c.FileLabel(s.BackupPath))
	}
	fmt.Fprintln(c.Out, "백업에는 앱 코드만 담깁니다. 설치·복원 중 키맵과 Bluetooth 페어링이 사라질 수 있습니다. 다시 부트로더에 진입하면 자동 기록합니다.")
	return c.yes(action + " 승인하시겠습니까?")
}

func (c *Console) Main(status, version string) (string, bool) {
	fmt.Fprintf(c.Out, `
==================================================
  B1 Pro 펌웨어 관리자 v%s · 세벌식 390
==================================================
  %s

  1. 현재 펌웨어 백업
  2. 세벌식 펌웨어 설치
  3. 백업한 펌웨어 복원
  4. 펌웨어 파일 검사
  5. 키보드 정보 확인
  6. 개발용 펌웨어 설치

  9. 사용 방법 및 문제 해결
  0. 종료

`, version, status)
	for {
		n, ok := c.Line("선택")
		if !ok || n == "0" {
			return "", false
		}
		switch n {
		case "1":
			return "backup", true
		case "2":
			return "install", true
		case "3":
			return "restore", true
		case "4":
			return "verify", true
		case "5":
			return "info", true
		case "6":
			return "install-dev", true
		case "9":
			return "help", true
		}
		fmt.Fprintln(c.Out, "메뉴에 표시된 번호를 입력하세요.")
	}
}

func Path(s string) string {
	s = strings.TrimSpace(s)
	if len(s) >= 2 && (s[0] == '"' || s[0] == '\'') && s[0] == s[len(s)-1] {
		s = s[1 : len(s)-1]
	}
	return s
}

func (c *Console) File(action string, dirs []string, key ed25519.PublicKey) (string, bool) {
	names := map[int]string{}
	seen := map[string]bool{}
	number := 1
	fmt.Fprintln(c.Out, "\n파일 선택")
	for _, dir := range dirs {
		if dir == "" || seen[dir] {
			continue
		}
		seen[dir] = true
		entries, _ := os.ReadDir(dir)
		for _, entry := range entries {
			if !entry.Type().IsRegular() || !strings.EqualFold(filepath.Ext(entry.Name()), ".b1fw") {
				continue
			}
			path := filepath.Join(dir, entry.Name())
			if action != "verify" {
				p, err := packagefile.Load(path, key)
				if err != nil || !manager.AcceptsPackage(action, p.Kind) {
					continue
				}
			}
			if number == 8 {
				number++
			}
			fmt.Fprintf(c.Out, "  %d. %s\n", number, c.FileLabel(path))
			names[number] = path
			number++
		}
	}
	if len(names) == 0 {
		fmt.Fprintln(c.Out, "선택할 수 있는 파일이 없습니다. 파일 검사에서 원인을 확인하거나 경로를 입력하세요.")
	}
	fmt.Fprintln(c.Out, "  8. 파일 경로 직접 입력\n  0. 이전 메뉴")
	for {
		s, ok := c.Line("선택")
		if !ok || s == "0" {
			return "", false
		}
		if s == "8" {
			path, ok := c.Line(".b1fw 파일 경로")
			return Path(path), ok && Path(path) != ""
		}
		if n, e := strconv.Atoi(s); e == nil && names[n] != "" {
			return names[n], true
		}
		fmt.Fprintln(c.Out, "목록에 있는 번호를 선택하세요.")
	}
}
