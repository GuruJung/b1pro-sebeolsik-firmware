// Package cli routes both interaction styles to the same manager.
package cli

import (
	"bufio"
	"context"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/device"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/manager"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/menu"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/packagefile"
	"golang.org/x/term"
)

const version = "1.0.0"
const help = `B1 Pro 펌웨어 관리자 v` + version + ` · 세벌식 390
  b1fw                               숫자 메뉴
  b1fw info                          연결된 키보드 확인
  b1fw backup [--output 폴더]        현재 펌웨어 백업
  b1fw install 파일 [--backup-dir 폴더]  서명된 세벌식 .b1fw 설치
  b1fw install-dev 파일.b1fw [--backup-dir 폴더]  미서명 개발용 세벌식 펌웨어 설치
  b1fw restore 파일                  직접 만든 .b1fw 복원
  b1fw verify 파일                   기기 없이 .b1fw 검사
  b1fw version                       버전
  b1fw help                          도움말

일반 USB 모드의 B1 Pro ANSI 3434:071A 한 대를 데이터 케이블로 연결하세요.
개발용 파일은 출처를 인증할 수 없습니다. 신뢰하는 소스에서 직접 빌드한 파일만 사용하세요.
설치·복원은 Win·Cable에서 안내에 따라 Fn과 빼기(-)를 3초간 두 차례 누릅니다.
첫 진입은 읽기 전용입니다. 일반 모드로 돌아와 승인한 뒤 두 번째 진입에서만 기록합니다.
같은 포트를 권장합니다. 모드 전환 때 포트가 달라져도 유효한 USB 일련번호가 같으면 계속합니다.
일련번호 확인이 안 되면 같은 포트에서 백업만 가능합니다. 일련번호가 다르면 백업도 중단합니다.
백업은 기본적으로 홈 폴더의 B1Pro-Backups에 저장합니다. 키맵과 페어링은 제외됩니다.
장치가 보이지 않으면 포트와 케이블, 이동식 볼륨 접근 권한을 확인하세요.
기록 중에는 USB를 분리하지 마세요. 실패하면 재시도 전에 복구 안내를 확인하세요.
https://github.com/GuruJung/b1pro-sebeolsik-firmware/blob/main/docs/recovery.md`

func parse(args []string) (r manager.Request, ok bool) {
	if len(args) == 0 {
		return r, true
	}
	r.Action = args[0]
	switch r.Action {
	case "version", "help", "--selftest", "info":
		ok = len(args) == 1
	case "backup":
		ok = len(args) == 1
		if len(args) == 3 && args[1] == "--output" {
			r.Folder = menu.Path(args[2])
			ok = r.Folder != ""
		}
	case "verify", "restore", "install", "install-dev":
		if len(args) < 2 || len(args[1]) == 0 || args[1][0] == '-' {
			return r, false
		}
		r.Source = menu.Path(args[1])
		if r.Source == "" {
			return r, false
		}
		ok = len(args) == 2
		if (r.Action == "install" || r.Action == "install-dev") && len(args) == 4 && args[2] == "--backup-dir" {
			r.Folder = menu.Path(args[3])
			ok = r.Folder != "" && !strings.HasPrefix(r.Folder, "--")
		}
	}
	return
}

type app struct {
	*menu.Console
	manager               manager.Manager
	defaultFolder, exeDir string
}

func (a app) info() (string, int) {
	unlock, ok := lock()
	if !ok {
		return "다른 관리자 실행 여부와 잠금 권한을 확인하세요.", 1
	}
	defer unlock()
	if _, f := a.manager.Detect(); f != nil {
		return f.Message, f.Code
	}
	return "연결됨 · Keychron B1 Pro ANSI · USB 3434:071A · 지원 모델\n  현재 펌웨어 버전 확인 불가", 0
}
func (a app) execute(r manager.Request) int {
	switch r.Action {
	case "info":
		s, code := a.info()
		fmt.Fprintln(a.Out, s)
		return code
	case "version":
		fmt.Fprintln(a.Out, "b1fw", version)
		return 0
	case "help":
		fmt.Fprintln(a.Out, help)
		return 0
	case "--selftest":
		if manager.SelfTest() != nil {
			fmt.Fprintln(a.Out, "모의 설치·복원 검사 실패")
			return 1
		}
		fmt.Fprintln(a.Out, "모의 설치·복원 검사 통과")
		return 0
	case "verify":
		p, err := packagefile.Load(r.Source, a.manager.Key)
		if err != nil {
			fmt.Fprintln(a.Out, err)
			return 4
		}
		fmt.Fprintln(a.Out, menu.Describe(p))
		return 0
	}
	unlock, ok := lock()
	if !ok {
		fmt.Fprintln(a.Out, "다른 관리자 실행 여부와 잠금 권한을 확인하세요.")
		return 1
	}
	defer unlock()
	if r.Action != "backup" && a.ResetInput == nil {
		fmt.Fprintln(a.Out, "설치와 복원은 직접 승인할 수 있는 터미널에서 실행하세요.")
		return 6
	}
	if r.Action == "install" && len(a.manager.Key) == 0 {
		fmt.Fprintln(a.Out, "배포자 공개키가 없어 설치할 수 없습니다.")
		return 4
	}
	if r.Action != "restore" && r.Folder == "" {
		if a.defaultFolder == "" || os.MkdirAll(a.defaultFolder, 0700) != nil {
			fmt.Fprintln(a.Out, "기본 백업 폴더를 만들 수 없습니다. 다른 폴더를 지정하세요.")
			return 5
		}
		r.Folder = a.defaultFolder
	}
	if f := a.manager.Run(a.Context, r, a.Console); f != nil {
		fmt.Fprintln(a.Out, f.Message)
		if f.Code != 8 {
			fmt.Fprintln(a.Out, "기록하지 않았습니다. 부트로더에 머물러 있다면 작업이 끝난 후 안전하게 꺼내고 다시 연결하세요.")
		}
		return f.Code
	}
	return 0
}
func (a app) interactive() int {
	for a.Context.Err() == nil {
		status, _ := a.info()
		action, ok := a.Main(status, version)
		if !ok {
			return 0
		}
		r := manager.Request{Action: action}
		switch action {
		case "help", "info":
			a.execute(r)
			continue
		case "install", "install-dev", "restore", "verify":
			if action == "install" && len(a.manager.Key) == 0 {
				fmt.Fprintln(a.Out, "배포자 공개키가 없어 설치할 수 없습니다.")
				continue
			}
			r.Source, ok = a.File(action, []string{a.exeDir, a.defaultFolder}, a.manager.Key)
			if !ok {
				continue
			}
			if action == "verify" {
				a.execute(r)
				continue
			}
		}
		if action != "restore" {
			fmt.Fprintln(a.Out, "백업 폴더 · 기본 위치", a.FileLabel(a.defaultFolder))
			path, ok := a.Line("기본 위치는 Enter / 다른 폴더 경로 / 0 취소")
			if !ok || path == "0" {
				continue
			}
			r.Folder = menu.Path(path)
		}
		// A terminal prompt is unsafe after a backup or an interrupted operation:
		// the only keyboard may still be offline.
		code := a.execute(r)
		keepWindow()
		return code
	}
	return 6
}
func Run(ctx context.Context, args []string) int {
	r, ok := parse(args)
	if !ok {
		fmt.Fprintln(os.Stderr, "명령어와 인수를 확인하세요. b1fw help")
		return 2
	}
	c := &menu.Console{Context: ctx, In: bufio.NewReader(os.Stdin), Out: os.Stdout}
	fd := int(os.Stdin.Fd())
	c.TerminalOutput = term.IsTerminal(int(os.Stdout.Fd()))
	if term.IsTerminal(fd) && c.TerminalOutput {
		c.ResetInput = func() error { return flush(fd) }
	}
	a := app{Console: c, manager: manager.Manager{Device: device.Native{Context: ctx}, Key: packagefile.PublicKey()}}
	if home, e := os.UserHomeDir(); e == nil {
		a.defaultFolder = filepath.Join(home, "B1Pro-Backups")
	}
	if exe, e := os.Executable(); e == nil {
		a.exeDir = filepath.Dir(exe)
	}
	if r.Action == "" {
		return a.interactive()
	}
	return a.execute(r)
}
