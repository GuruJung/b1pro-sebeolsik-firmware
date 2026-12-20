// Package manager owns the complete two-visit protocol. Approval is local to a
// single Run, never serialized and never obtained while the keyboard is offline.
package manager

import (
	"bytes"
	"context"
	"crypto/ed25519"
	"crypto/sha256"
	"time"

	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/backup"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/device"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/firmware"
	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/packagefile"
)

type Failure struct {
	Code    int
	Message string
}

func (f *Failure) Error() string { return f.Message }

var (
	changed     = &Failure{3, "같은 키보드의 USB 연결을 확인할 수 없습니다. 한 대만 연결하고 처음부터 다시 시도하세요."}
	canceled    = &Failure{6, "승인하지 않았거나 취소했습니다. 펌웨어를 기록하지 않았습니다."}
	timeout     = &Failure{7, "연결 대기 시간이 지났습니다. 케이블과 스위치를 확인하고 처음부터 다시 시도하세요."}
	uncertain   = &Failure{8, "기록 결과를 확인할 수 없습니다. 자동 재시도하지 않습니다. 기록 중에는 케이블을 유지하세요. 정상 모드로 돌아오지 않으면 제조사 복구 안내를 확인하세요."}
	fileChanged = &Failure{4, "파일 또는 백업이 변경되었습니다. 원본 파일을 확인하고 다시 시작하세요."}
)

type Request struct{ Action, Source, Folder string }
type Summary struct {
	Request
	Package    *packagefile.Package
	BackupPath string
}
type Stage int

const (
	Info Stage = iota
	FirstVisit
	Return
	SecondVisit
)

type UI interface {
	Status(Stage, string)
	Saved(string)
	Confirm(Summary) bool
}

type Manager struct {
	Device device.Device
	Key    ed25519.PublicKey
	// A clock override for deterministic tests without hardware.
	now   func() time.Time
	pause func(context.Context)
}

func (m Manager) Detect() (device.Keyboard, *Failure) {
	s, err := m.Device.Scan()
	if err != nil {
		return device.Keyboard{}, &Failure{3, "USB 기기를 확인할 수 없습니다. Mac 또는 Windows에서 연결과 접근 권한을 확인하세요."}
	}
	if len(s.Boots) > 0 {
		return device.Keyboard{}, &Failure{3, "부트로더가 연결되어 있습니다. 일반 USB 모드에서 시작하세요."}
	}
	if len(s.Keyboards) == 0 {
		return device.Keyboard{}, &Failure{3, "Cable 모드에서 USB 데이터 케이블로 연결하세요."}
	}
	if len(s.Keyboards) != 1 || s.Keyboards[0].Token == "" || s.Keyboards[0].Port == "" {
		return device.Keyboard{}, changed
	}
	k := s.Keyboards[0]
	if k.VID != 0x3434 || k.PID != 0x071a {
		return device.Keyboard{}, &Failure{3, "지원하지 않는 모델입니다. B1 Pro ANSI 3434:071A만 지원합니다."}
	}
	return k, nil
}

func (m Manager) wait(ctx context.Context, limit time.Duration, scanDevice func() (device.Scan, error), match func(device.Scan) (bool, *Failure)) *Failure {
	now := m.now
	if now == nil {
		now = time.Now
	}
	end := now().Add(limit)
	for now().Before(end) {
		if ctx.Err() != nil {
			return canceled
		}
		scan, err := scanDevice()
		if err != nil {
			return changed
		}
		if !now().Before(end) {
			return timeout
		}
		if ctx.Err() != nil {
			return canceled
		}
		if ok, f := match(scan); ok || f != nil {
			return f
		}
		if m.pause != nil {
			m.pause(ctx)
		} else {
			select {
			case <-ctx.Done():
				return canceled
			case <-time.After(650 * time.Millisecond):
			}
		}
	}
	return timeout
}

// Only a mode transition may change ports. Within a visit the entire
// Keyboard or Boot must still match, including its connection token.
func matchesTransition(k device.Keyboard, b device.Boot, writing bool) bool {
	if k.Port == "" || b.Port == "" {
		return false
	}
	normal, boot := device.SerialID(k.Serial), device.SerialID(b.Serial)
	if normal == "" || boot == "" {
		return !writing && k.Port == b.Port
	}
	return normal == boot
}

func reportPortChange(ui UI, k device.Keyboard, b device.Boot) {
	if k.Port != b.Port {
		ui.Status(Info, "USB 포트가 바뀌었지만 일련번호가 일치해 계속 진행합니다.")
	}
}

func (m Manager) boot(ctx context.Context, k device.Keyboard, writing bool) (b device.Boot, fail *Failure) {
	scan := m.Device.Scan
	if poller, ok := m.Device.(interface {
		ScanForBoot(device.Keyboard) (device.Scan, error)
	}); ok {
		scan = func() (device.Scan, error) { return poller.ScanForBoot(k) }
	}
	fail = m.wait(ctx, 120*time.Second, scan, func(s device.Scan) (bool, *Failure) {
		if len(s.Boots) == 0 && (len(s.Keyboards) == 0 || len(s.Keyboards) == 1 && s.Keyboards[0] == k) {
			return false, nil
		}
		if len(s.Boots) != 1 || len(s.Keyboards) != 0 {
			return false, changed
		}
		b = s.Boots[0]
		if b.Token == "" || b.Root == "" || b.BoardID == "" || b.VID == 0 || b.PID == 0 ||
			!matchesTransition(k, b, writing) {
			return false, changed
		}
		return true, nil
	})
	return
}

func (m Manager) normal(ctx context.Context, previous device.Keyboard, b device.Boot, limit time.Duration) (k device.Keyboard, fail *Failure) {
	scan := m.Device.Scan
	if poller, ok := m.Device.(interface {
		ScanForReturn(device.Boot) (device.Scan, error)
	}); ok {
		scan = func() (device.Scan, error) { return poller.ScanForReturn(b) }
	}
	fail = m.wait(ctx, limit, scan, func(s device.Scan) (bool, *Failure) {
		if len(s.Keyboards) == 0 && (len(s.Boots) == 0 || len(s.Boots) == 1 && s.Boots[0] == b) {
			return false, nil
		}
		if len(s.Keyboards) != 1 || len(s.Boots) != 0 {
			return false, changed
		}
		k = s.Keyboards[0]
		if k.VID != previous.VID || k.PID != previous.PID || k.Token == "" ||
			!matchesTransition(k, b, true) || device.SerialID(k.Serial) != device.SerialID(previous.Serial) {
			return false, changed
		}
		return true, nil
	})
	return
}
func (m Manager) sameBoot(b device.Boot) bool {
	s, e := m.Device.Scan()
	return e == nil && len(s.Keyboards) == 0 && len(s.Boots) == 1 && s.Boots[0] == b
}
func (m Manager) safeFolder(b device.Boot, f *backup.Folder) bool {
	same, err := m.Device.IsBootVolume(b, f.Path())
	return err == nil && !same && f.Valid()
}

func (m Manager) guideReturn(ctx context.Context, first device.Boot, writing bool, ui UI) *Failure {
	if ctx.Err() != nil {
		return canceled
	}
	guide := "NRF52BOOT를 안전하게 꺼내세요."
	if disk, ok := m.Device.(interface {
		UnmountReadOnly(context.Context, device.Boot) (bool, error)
	}); ok {
		ui.Status(Info, "읽기 전용 검사가 끝났습니다. NRF52BOOT 마운트 해제 중입니다. 케이블을 유지하세요.")
		done, err := disk.UnmountReadOnly(ctx, first)
		if ctx.Err() != nil {
			return canceled
		}
		if err != nil {
			return changed
		}
		if done {
			guide = "NRF52BOOT 마운트 해제 완료. Finder에서 꺼낼 필요가 없습니다."
		} else {
			guide = "자동 마운트 해제를 확인하지 못했습니다. 디스크 유틸리티에서 이 키보드의 NRF52BOOT가 마운트돼 있으면 마운트 해제하세요. 해제를 확인한 뒤에만 다음 단계로 진행하세요."
		}
	}
	guide += "\nUSB 케이블을 5초간 뺐다가 다시 연결하세요. 같은 포트를 권장합니다."
	if writing {
		guide += " 일반 모드로 돌아오면 최종 확인 화면이 표시됩니다."
	} else {
		guide += " 스위치를 원래 위치로 돌려 주세요."
	}
	ui.Status(Return, guide)
	return nil
}

func requiredPackageKind(action string) string {
	switch action {
	case "install":
		return packagefile.Release
	case "install-dev":
		return packagefile.Development
	case "restore":
		return packagefile.Backup
	default:
		return ""
	}
}

// AcceptsPackage matches a validated package to a write action.
func AcceptsPackage(action, kind string) bool {
	return kind != "" && requiredPackageKind(action) == kind
}

func (m Manager) Run(ctx context.Context, r Request, ui UI) *Failure {
	writing := r.Action != "backup"
	if writing && requiredPackageKind(r.Action) == "" {
		return &Failure{2, "알 수 없는 작업입니다."}
	}
	k, fail := m.Detect()
	if fail != nil {
		return fail
	}
	if writing {
		ui.Status(Info, "[1/6] Keychron B1 Pro ANSI · 3434:071A 확인")
	} else {
		ui.Status(Info, "[1/2] Keychron B1 Pro ANSI · 3434:071A 확인")
	}
	if writing && device.SerialID(k.Serial) == "" {
		return &Failure{3, "유효한 USB 일련번호를 확인할 수 없습니다. 연결을 확인하고 처음부터 다시 시도하세요."}
	}
	var src *packagefile.Package
	if writing {
		var err error
		src, err = packagefile.Load(r.Source, m.Key)
		if err != nil {
			return &Failure{4, err.Error()}
		}
		if !AcceptsPackage(r.Action, src.Kind) {
			return &Failure{4, "선택한 작업과 파일 용도가 다릅니다. 정식 설치는 서명된 배포용 파일, 개발용 설치는 개발용 파일, 복원은 개인 백업만 선택하세요."}
		}
		switch src.Kind {
		case packagefile.Release:
			ui.Status(Info, "[2/6] 설치 파일 무결성 및 배포자 서명 확인")
		case packagefile.Development:
			ui.Status(Info, "[2/6] 개발용 파일 사양 및 무결성 확인 · 미서명 · 출처를 확인할 수 없습니다. 신뢰하는 소스에서 직접 빌드한 파일만 사용하세요.")
		case packagefile.Backup:
			ui.Status(Info, "[2/6] 개인 백업 무결성 확인 · 서명과 출처는 확인할 수 없습니다. 현재 상태는 자동 백업되지 않습니다.")
		}
	}
	var folder *backup.Folder
	if r.Action != "restore" {
		var err error
		folder, err = backup.Open(r.Folder)
		if err != nil {
			return &Failure{5, err.Error()}
		}
		defer folder.Close()
	}
	if next, f := m.Detect(); f != nil || next != k {
		return changed
	}
	if ctx.Err() != nil {
		return canceled
	}
	step := "[3/6] 첫 번째 진입"
	if !writing {
		step = "[2/2] 기존 펌웨어 백업"
	}
	ui.Status(FirstVisit, step+" · 읽기 전용\nMac은 이동식 볼륨 접근 권한을 확인하세요. Win·Cable에서 Fn과 빼기(-)를 3초간 누르세요.\n자동으로 검사합니다. 계정 정보나 키맵, 페어링 설정은 백업하지 않습니다.")
	first, fail := m.boot(ctx, k, writing)
	if fail != nil {
		return fail
	}
	if r.Action == "restore" && first.BoardID != src.BoardID {
		return changed
	}
	reportPortChange(ui, k, first)
	var saved string
	var snapshot []byte
	if r.Action != "restore" {
		if !m.safeFolder(first, folder) {
			return &Failure{5, "백업 위치가 바뀌었거나 부트로더 드라이브입니다."}
		}
		current, err := m.Device.Read(first)
		if ctx.Err() != nil {
			return canceled
		}
		if err == device.ErrChanged {
			return changed
		}
		if err != nil {
			return &Failure{5, "CURRENT.UF2를 두 번 동일하게 읽지 못했습니다. 백업을 중단합니다."}
		}
		snapshot, err = packagefile.Snapshot(current, first.BoardID)
		if err != nil {
			return &Failure{5, "전체 코드 영역을 확인할 수 없습니다. 백업을 중단합니다."}
		}
		if !m.sameBoot(first) || !m.safeFolder(first, folder) {
			return changed
		}
		if ctx.Err() != nil {
			return canceled
		}
		saved, err = folder.Save(ctx, snapshot)
		if ctx.Err() != nil {
			return canceled
		}
		if err != nil {
			return &Failure{5, "백업 저장 또는 재검증 실패. 쓰기 권한, 여유 공간과 파일 시스템을 확인하세요."}
		}
		ui.Saved(saved)
	}
	if !m.sameBoot(first) {
		return changed
	}
	if fail := m.guideReturn(ctx, first, writing, ui); fail != nil || !writing {
		return fail
	}
	returned, fail := m.normal(ctx, k, first, 120*time.Second)
	if fail != nil {
		return fail
	}
	reportPortChange(ui, returned, first)
	// Only reach the approval prompt after a verified normal-mode reconnection.
	if ctx.Err() != nil || !ui.Confirm(Summary{r, src, saved}) || ctx.Err() != nil {
		return canceled
	}
	if next, f := m.Detect(); f != nil || next != returned {
		return changed
	}
	ui.Status(SecondVisit, "[5/6] 두 번째 진입 · 같은 키보드인지 확인한 뒤 자동 기록합니다.\nWin·Cable에서 Fn과 빼기(-)를 다시 3초간 누르세요. 기록 중에는 USB 케이블을 분리하지 마세요.")
	second, fail := m.boot(ctx, returned, true)
	if fail != nil {
		return fail
	}
	if second.BoardID != first.BoardID || second.VID != first.VID || second.PID != first.PID {
		return changed
	}
	reportPortChange(ui, returned, second)
	if r.Action != "restore" {
		if !m.safeFolder(second, folder) {
			return changed
		}
		raw, err := m.Device.Read(second)
		if ctx.Err() != nil {
			return canceled
		}
		if err == device.ErrChanged {
			return changed
		}
		if err != nil {
			return &Failure{5, "현재 펌웨어를 다시 읽지 못했습니다."}
		}
		current, err := firmware.Snapshot(raw)
		if err != nil {
			return fileChanged
		}
		previous, err := packagefile.Load(saved, nil)
		if err != nil || previous.Digest != sha256.Sum256(snapshot) || !bytes.Equal(current, previous.Image) {
			return fileChanged
		}
	}
	approved, err := packagefile.Load(r.Source, m.Key)
	if err != nil || approved.Digest != src.Digest {
		return fileChanged
	}
	if !m.sameBoot(second) {
		return changed
	}
	if ctx.Err() != nil {
		return canceled
	}
	// Bind the final check to this one operation. USB enumeration inside
	// Write can take seconds, so check the files again on the open volume.
	guard := func() error {
		if ctx.Err() != nil {
			return context.Canceled
		}
		source, err := packagefile.Load(r.Source, m.Key)
		if err != nil || source.Digest != approved.Digest {
			return fileChanged
		}
		if saved != "" {
			if !folder.Valid() {
				return fileChanged
			}
			b, err := packagefile.Load(saved, nil)
			if err != nil || b.Digest != sha256.Sum256(snapshot) {
				return fileChanged
			}
		}
		return ctx.Err()
	}
	// Write only from validated memory. Never retry even on a short write.
	transferErr := m.Device.Write(second, approved.Image, guard)
	switch transferErr {
	case device.ErrChanged:
		return changed
	case fileChanged:
		return fileChanged
	case context.Canceled:
		return canceled
	case device.ErrTransfer, device.ErrSync, device.ErrClose:
		ui.Status(Info, "[6/6] "+transferErr.Error()+" 케이블을 유지하세요. USB 재연결만 확인합니다.")
	case nil:
		ui.Status(Info, "[6/6] 파일 전송 완료 · 케이블을 연결한 채 USB 재연결을 기다려 주세요.")
	default:
		return uncertain
	}
	reconnected, f := m.normal(ctx, returned, second, 60*time.Second)
	if f != nil {
		ui.Status(Info, "같은 키보드의 USB 재연결을 확인할 수 없습니다.")
		return uncertain
	}
	reportPortChange(ui, reconnected, second)
	if transferErr != nil {
		msg := "같은 키보드의 USB 재연결을 확인했습니다. "
		if transferErr == device.ErrSync {
			msg += "동기화 도중 키보드가 재부팅됐을 수 있습니다. "
		}
		return &Failure{8, msg + "펌웨어 기록 결과는 불확실합니다. 다시 기록하지 말고 입력 동작과 코드 영역을 확인하세요."}
	}
	ui.Status(Info, "USB 재연결 확인. 스위치를 원래 위치로 돌려 주세요. 펌웨어 내용과 실제 입력은 아직 확인되지 않았습니다.")
	if r.Action != "restore" {
		ui.Status(Info, "iPad 하드웨어 키보드를 한국어 두벌식으로 설정하고 영어에서 Caps Lock을 누른 뒤 메모에 mfskgw를 입력하세요. 예상 결과는 ‘한글’입니다.")
	} else {
		ui.Status(Info, "복원한 펌웨어의 입력 동작을 직접 확인하세요.")
	}
	return nil
}
