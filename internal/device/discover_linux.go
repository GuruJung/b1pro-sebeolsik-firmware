package device

import "errors"

func discover() (Scan, error) {
	return Scan{}, errors.New("USB 연결은 macOS 및 Windows에서 지원합니다.")
}
