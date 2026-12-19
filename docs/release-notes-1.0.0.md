# B1 Pro 세벌식 390과 펌웨어 관리자 1.0.0

**Keychron B1 Pro ANSI n-version USB `3434:071A` 한정**입니다. Keychron과 별개로 개발한 비공식 펌웨어입니다. iPadOS 26에서 한국어 하드웨어 키보드를 두벌식으로 설정하면 세벌식 390으로 입력할 수 있습니다. iPad에 별도 앱이 필요 없습니다.

**설치 전 알아두세요.** 배포판은 기본 키맵을 사용합니다. Keychron Launcher와 사용자 매크로, 키를 이용한 포인터 이동·클릭·스크롤은 지원하지 않습니다. 공장 초기화로도 Launcher 저장값이 지워지지 않아 기존판에 돌아가면 이전 배정이 다시 적용될 수 있습니다. 기존판 설치 파일은 제공하지 않습니다.

## 받을 파일과 첫 실행

[프로젝트 릴리스](https://github.com/GuruJung/b1pro-sebeolsik-firmware/releases)에서 공통 펌웨어 `b1pro-sebeolsik390-1.0.0.zip`과 `SHA256SUMS`를 받고 아래 관리자 중 **한 개**를 고르세요. GitHub가 생성한 Source code 파일은 설치에 쓰지 않습니다.

| 컴퓨터 | 관리자 |
|---|---|
| macOS 13 이상 · Apple Silicon | `b1fw-1.0.0-macos-arm64.zip` |
| macOS 13 이상 · Intel | `b1fw-1.0.0-macos-amd64.zip` |
| Windows 10·11 x64 | `b1fw-1.0.0-windows-amd64.zip` |

1. 다운로드 폴더에서 Mac 터미널은 `shasum -a 256 b1*.zip`, Windows PowerShell은 `Get-FileHash -Algorithm SHA256 .\b1*.zip | Format-List Path,Hash`로 각 ZIP의 해시를 구하세요. `SHA256SUMS`에서 같은 파일명의 값과 대조합니다. 해시가 다르거나 출처가 불확실하면 중단하세요.
2. ZIP 두 개를 각각 한 번 풀고 고지를 함께 보관하세요. `b1pro-071a-standalone.b1fw`는 풀거나 수정하지 말고 `b1fw` 또는 `b1fw.exe` 옆에 놓으세요.
3. Mac은 Developer ID 서명·공증이 없어 [첫 실행이 차단될 수 있습니다](https://support.apple.com/ko-kr/guide/mac-help/mh40616/mac). ad hoc 서명은 개발자 신원을 증명하지 않습니다. Windows는 Authenticode 서명이 없어 [SmartScreen 경고](https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation)가 나올 수 있습니다. 출처와 해시를 먼저 확인하세요. 보호 기능을 끄지 마세요. 손상·악성 코드 경고가 뜨거나 조직 정책으로 차단되면 중단하세요.

## 설치와 복원

1. 데이터 USB 케이블로 키보드 한 대만 **Win·Cable**로 연결하세요. 관리자 1.0.0의 **5번**으로 `3434:071A`를 확인하세요. **4번**으로 `.b1fw`의 배포자 서명(Ed25519), 모델, 파일 버전 `1.0.0`, 세벌식 390 배포판과 Launcher 미지원을 확인하세요. 연결된 기기의 현재 버전은 확인할 수 없습니다.
2. 키맵은 따로 보관하세요. **2번 설치**에서 안내에 따라 Fn과 빼기(-) 키를 3초씩 두 번 누릅니다. 첫 진입은 읽기 전용입니다. 설치 전 자동 백업에 실패하면 기록하지 않습니다. 일반 USB 모드로 돌아와 대상과 파일을 확인하고 직접 승인한 뒤 두 번째 진입에서만 한 번 기록합니다. 기록 중에는 케이블을 뽑지 마세요.
3. 홈 폴더 `B1Pro-Backups` 또는 지정한 폴더에서 백업을 찾아 따로 보관하세요. 백업은 코드만 담습니다. 키맵과 페어링이 사라지면 복원할 수 없습니다. 이전 펌웨어로 돌아갈 때는 **3번 복원**으로 해당 키보드에서 직접 만든 백업을 선택하세요. 복원도 두 번 진입하고 직접 승인합니다. 현재 상태도 필요하다면 복원 전에 **1번 백업**을 사용하세요.
4. **종료 코드 8은 기록 결과 미확인입니다. 다시 기록하지 마세요.** 연결을 유지하고 프로그램 종료 후 일반 USB 연결과 실제 입력을 확인하세요. 재연결만으로 성공 여부를 알 수 없습니다. [상세 설치 순서](https://github.com/GuruJung/b1pro-sebeolsik-firmware/blob/v1.0.0/docs/firmware-manager.md) · [복구 안내](https://github.com/GuruJung/b1pro-sebeolsik-firmware/blob/v1.0.0/docs/recovery.md)
5. iPad의 하드웨어 키보드를 영어 U.S.와 한국어 두벌식으로 설정하고 Caps Lock 언어 전환을 켜세요. 영어에서 Caps Lock을 한 번 누르고 `kf`를 입력하면 ‘가’가 나옵니다. 재연결 뒤 한국어인데 ‘ㅏㄹ’로 나오면 **Fn+Caps Lock**으로 키보드 쪽 언어만 한 번 바꾸세요.

## 검증 범위와 한계

- 대상 OS별 관리자 자동 검사는 ZIP의 구성과 고지, 압축을 푼 실행 파일의 버전·도움말과 모의 설치·복원을 확인합니다.
- [071A 한 대로 진행한 실물 시험](https://github.com/GuruJung/b1pro-sebeolsik-firmware/blob/v1.0.0/docs/release-checks.md)에서는 Apple Silicon Mac과 Parallels Windows 11 ARM에서 시험 서명본을 설치하고 기존판을 복원했습니다. 두 환경 모두 설치·복원에서 전송 후 동기화가 불확실해 코드 8이 나왔습니다. 다시 쓰지 않고 별도 읽기로 시험본의 코드와 복원한 원본을 대조했습니다. iPad 메모의 `kf 가 한글` 표본과 기존 Bluetooth 프로필 간 전환을 확인했습니다.
- 정식 서명본과 최종 관리자로 하는 실물 기록, 실제 Windows x64 PC, 별도 컴퓨터에서 다운로드 후 첫 실행, 최소 지원 OS 일반 계정, 2.4GHz 동글과 2시간 자동 절전은 미검증입니다.
- [재배포 검토](https://github.com/GuruJung/b1pro-sebeolsik-firmware/blob/v1.0.0/docs/firmware-redistribution.md)에서 [Keychron 빌드 파일](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/app/src/24G/CMakeLists.txt)의 라이선스 표기를 참고했습니다. 사전 컴파일된 라이브러리를 포함해 `app/src/24G` 전체에 Nordic 5-Clause를 적용하는 것은 프로젝트의 판단입니다. 제조사가 아카이브 전체의 재배포를 명시적으로 확인한 것은 아닙니다. 펌웨어 ZIP의 `b1pro-071a-standalone.notices.txt`에 구성 요소별 고지가 있습니다.
