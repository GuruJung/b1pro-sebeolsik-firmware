package packagefile

import (
	"crypto/ed25519"
	"errors"
	"io"
	"os"
	"path/filepath"
	"strings"
)

var fileError = errors.New("읽을 수 있는 일반 .b1fw 파일을 선택하세요. 링크나 너무 큰 파일은 열 수 없습니다.")

// Load bounds reads even if another process replaces or extends the file.
// Never return an OS error containing the user's path.
func Load(path string, key ed25519.PublicKey) (*Package, error) {
	if !strings.EqualFold(filepath.Ext(path), ".b1fw") {
		return nil, fileError
	}
	before, err := os.Lstat(path)
	if err != nil || !before.Mode().IsRegular() || before.Size() <= 0 || before.Size() > MaxSize {
		return nil, fileError
	}
	f, err := openFile(path)
	if err != nil {
		return nil, fileError
	}
	defer f.Close()
	info, err := f.Stat()
	if err != nil || !info.Mode().IsRegular() || !os.SameFile(before, info) {
		return nil, fileError
	}
	data, err := io.ReadAll(io.LimitReader(f, MaxSize+1))
	if err != nil || int64(len(data)) != before.Size() {
		return nil, fileError
	}
	return Parse(data, key)
}
