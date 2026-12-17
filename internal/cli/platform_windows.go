package cli

import (
	"golang.org/x/sys/windows"
	"time"
	"unsafe"
)

func lock() (func(), bool) {
	name, _ := windows.UTF16PtrFromString(`Global\B1Pro-3434-071A-b1fw`)
	h, err := windows.CreateMutex(nil, false, name)
	if err != nil {
		if h != 0 {
			windows.CloseHandle(h)
		}
		return nil, false
	}
	return func() { windows.CloseHandle(h) }, true
}
func flush(fd int) error { return windows.FlushConsoleInputBuffer(windows.Handle(fd)) }
func keepWindow() {
	// Explorer creates a new console. Leave the result visible without a prompt
	// even if the device is still in boot mode. Do not delay an existing shell.
	var pid uint32
	n, _, _ := windows.NewLazySystemDLL("kernel32.dll").NewProc("GetConsoleProcessList").Call(uintptr(unsafe.Pointer(&pid)), 1)
	if n == 1 {
		time.Sleep(30 * time.Second)
	}
}
