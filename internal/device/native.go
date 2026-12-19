package device

import (
	"bytes"
	"context"
	"errors"
	"io"
	"os"
	"regexp"
	"strings"

	"github.com/GuruJung/b1pro-sebeolsik-firmware/internal/firmware"
)

// Native operates only on a boot disk traced to a physical USB device by the OS.
// The manager checks the normal-mode identity, validates UF2 and owns approval.
type Native struct {
	Context context.Context // Optional. Once transfer starts, never interrupt it.
}

func (n Native) checkCanceled() error {
	if n.Context != nil && n.Context.Err() != nil {
		return context.Canceled
	}
	return nil
}

var (
	// ErrChanged signals a failed device or volume check before any firmware data was sent.
	ErrChanged   = errors.New("부트로더 연결이 변경되었습니다. 처음부터 다시 확인하세요.")
	errInfo      = errors.New("부트로더의 nRF52840 보드 정보를 확인할 수 없습니다.")
	errFile      = errors.New("부트로더 파일의 위치, 종류 또는 크기를 확인하지 못했습니다.")
	errScan      = errors.New("USB 장치와 드라이브의 연결을 확인할 수 없습니다.")
	boardPattern = regexp.MustCompile(`^[a-zA-Z0-9 ._()-]{1,80}$`)
	chipPattern  = regexp.MustCompile(`(?i)nrf52[0-9]{3,}`)
)

func boardID(info []byte) (string, error) {
	var board, model string
	var boards, models int
	for line := range strings.SplitSeq(string(info), "\n") {
		if id, ok := strings.CutPrefix(line, "Board-ID:"); ok {
			boards++
			board = strings.TrimSpace(id)
		}
		if value, ok := strings.CutPrefix(line, "Model:"); ok {
			models++
			model = value
		}
	}
	if boards != 1 || !boardPattern.MatchString(board) || models > 1 {
		return "", errInfo
	}
	text := board + " " + model
	chips := chipPattern.FindAllStringIndex(text, -1)
	if len(chips) == 0 {
		return "", errInfo
	}
	for _, pos := range chips {
		if pos[0] > 0 && isAlnum(text[pos[0]-1]) || !strings.EqualFold(text[pos[0]:pos[1]], "nrf52840") {
			return "", errInfo
		}
	}
	return board, nil
}

func isAlnum(c byte) bool {
	return c >= 'a' && c <= 'z' || c >= 'A' && c <= 'Z' || c >= '0' && c <= '9'
}

func (Native) Scan() (Scan, error) {
	out, err := discover()
	if err != nil {
		return Scan{}, err
	}
	if len(out.Boots) > 1 {
		return Scan{}, errors.New("NRF52BOOT 장치가 여러 개입니다. 하나만 연결하세요.")
	}
	if len(out.Boots) == 1 {
		b := &out.Boots[0]
		info, err := readFile(b.Root, "INFO_UF2.TXT", 4096)
		if err != nil {
			return Scan{}, err
		}
		b.BoardID, err = boardID(info)
		if err != nil {
			return Scan{}, err
		}
	}
	return out, nil
}

// Pin the volume rather than opening a path that could resolve to a new
// directory after an unplug. Children are always single, fixed file names.
func openVolume(path string) (*os.Root, error) {
	fi, err := os.Lstat(path)
	if err != nil || !fi.IsDir() || reparse(fi) {
		return nil, errFile
	}
	root, err := os.OpenRoot(path)
	if err != nil {
		return nil, errFile
	}
	got, err := root.Stat(".")
	if err != nil || !os.SameFile(fi, got) {
		root.Close()
		return nil, ErrChanged
	}
	return root, nil
}

func readFile(path, name string, limit int64) ([]byte, error) {
	r, err := openVolume(path)
	if err != nil {
		return nil, err
	}
	defer r.Close()
	before, err := r.Lstat(name)
	if err != nil || !before.Mode().IsRegular() || reparse(before) || before.Size() < 1 || before.Size() > limit {
		return nil, errFile
	}
	f, err := r.Open(name)
	if err != nil {
		return nil, errFile
	}
	defer f.Close()
	opened, err := f.Stat()
	if err != nil || !os.SameFile(before, opened) || !sameVolume(f, path) {
		return nil, ErrChanged
	}
	data, err := io.ReadAll(io.LimitReader(f, limit+1))
	if err != nil || int64(len(data)) != before.Size() {
		return nil, errFile
	}
	return data, nil
}

func (n Native) current(b Boot) error {
	if err := n.checkCanceled(); err != nil {
		return err
	}
	scan, err := n.Scan()
	if canceled := n.checkCanceled(); canceled != nil {
		return canceled
	}
	if err != nil || len(scan.Keyboards) != 0 || len(scan.Boots) != 1 || scan.Boots[0] != b {
		return ErrChanged
	}
	return nil
}

func (n Native) Read(b Boot) ([]byte, error) {
	return readSnapshot(b, n.current)
}

func readSnapshot(b Boot, current func(Boot) error) ([]byte, error) {
	var first []byte
	for i := range 2 {
		if err := current(b); err != nil {
			return nil, err
		}
		data, err := readFile(b.Root, "CURRENT.UF2", 2<<20)
		if err != nil {
			return nil, err
		}
		if i == 0 {
			first = data
		} else if !bytes.Equal(first, data) {
			return nil, errors.New("두 번 읽은 펌웨어가 다릅니다. 백업을 중단했습니다.")
		}
	}
	if err := current(b); err != nil {
		return nil, err
	}
	return first, nil
}

func (n Native) Write(b Boot, data []byte, guard func() error) error {
	return n.writeImage(b, data, guard, n.current)
}

func (n Native) writeImage(b Boot, data []byte, guard func() error, current func(Boot) error) error {
	if guard == nil {
		return ErrChanged
	}
	if err := firmware.Validate(data, false); err != nil {
		return err
	}
	if err := current(b); err != nil {
		return err
	}
	root, err := openVolume(b.Root)
	if err != nil {
		return err
	}
	defer root.Close()
	if err = current(b); err != nil {
		return err
	}
	dst, err := root.OpenFile("NEW.UF2", os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	if err != nil {
		return errors.New("새 펌웨어 파일을 만들 수 없습니다.")
	}
	if err = current(b); err != nil {
		dst.Close()
		return err
	}
	if !sameVolume(dst, b.Root) {
		dst.Close()
		return ErrChanged
	}
	// USB discovery can take seconds. The backup drive or source may have
	// disappeared while we pinned the destination volume.
	if err := guard(); err != nil {
		dst.Close()
		return err
	}
	// A UF2 device may disconnect on receiving the last block. Never retry
	// or remove an incomplete file, even if sync/close reports a failure.
	if err := n.checkCanceled(); err != nil {
		dst.Close()
		return err
	}
	return transferOnce(dst, data)
}

// Keep filesystem errors (which can include private paths) out of diagnostics.
var (
	ErrTransfer = errors.New("파일 쓰기 완료를 확인할 수 없습니다.")
	ErrSync     = errors.New("전체 파일을 썼으나 드라이브 동기화 결과를 확인할 수 없습니다.")
	ErrClose    = errors.New("드라이브 동기화 후 파일 닫기 결과를 확인할 수 없습니다.")
)

func transferOnce(dst interface {
	io.WriteCloser
	Sync() error
}, data []byte) error {
	if written, err := dst.Write(data); err != nil || written != len(data) {
		dst.Close()
		return ErrTransfer
	}
	if err := dst.Sync(); err != nil {
		dst.Close()
		return ErrSync
	}
	if err := dst.Close(); err != nil {
		return ErrClose
	}
	return nil
}
