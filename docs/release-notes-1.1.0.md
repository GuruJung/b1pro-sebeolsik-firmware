# B1 Pro 펌웨어 관리자 1.1.0 · 세벌식 390 펌웨어 1.0.0

**세벌식 펌웨어 1.0.0을 이미 쓰고 있다면 관리자만 업데이트하세요.** 펌웨어 ZIP은 이전 릴리스와 동일합니다. 키보드에 다시 설치할 필요가 없습니다.

[관리자 1.1.0](https://github.com/GuruJung/b1pro-sebeolsik-firmware/tree/v1.1.0)에 **6. 개발용 펌웨어 설치**(`install-dev`)를 추가했습니다. 이제 Keychron Launcher 지원 여부에 관계없이 직접 빌드한 세벌식 펌웨어를 설치할 수 있습니다. 관리자는 아래에서 받아 그대로 쓰세요.

**지원 기종은 USB ID `3434:071A`인 Keychron B1 Pro ANSI n-version입니다.** Keychron과 별개로 개발한 비공식 펌웨어입니다. ID를 확인할 수 없거나 다르면 설치하지 마세요.

## 받을 파일과 첫 실행

[이 릴리스의 첨부 파일](https://github.com/GuruJung/b1pro-sebeolsik-firmware/releases/tag/v1.1.0)에서 [`SHA256SUMS`](https://github.com/GuruJung/b1pro-sebeolsik-firmware/releases/download/v1.1.0/SHA256SUMS)와 컴퓨터에 맞는 **관리자 ZIP 한 개**를 받으세요. 정식 펌웨어를 설치할 때만 공통 펌웨어 ZIP도 받으세요. GitHub의 Source code 파일은 설치에 쓰지 않습니다.

| 용도 | 파일 |
|---|---|
| macOS 13 이상 · Apple Silicon | `b1fw-1.1.0-macos-arm64.zip` |
| macOS 13 이상 · Intel | `b1fw-1.1.0-macos-amd64.zip` |
| Windows 10·11 x64 | `b1fw-1.1.0-windows-amd64.zip` |
| 공통 펌웨어 · Launcher 미지원 | `b1pro-sebeolsik390-1.0.0.zip` |

1. 다운로드 폴더에서 Mac 터미널은 `shasum -a 256 b1*.zip`, Windows PowerShell은 `Get-FileHash -Algorithm SHA256 .\b1*.zip | Format-List Path,Hash`로 받은 ZIP의 SHA-256을 구하세요. `SHA256SUMS`에서 각 파일의 값과 대조하세요. 출처가 불확실하거나 해시가 다르면 중단하세요.
2. ZIP을 각각 한 번 풀고 고지를 보관하세요. 공통 펌웨어의 `b1pro-071a-standalone.b1fw`는 그대로 관리자 옆에 두세요. Mac은 `b1fw`, Windows는 `b1fw.exe`를 실행하세요.
3. Mac은 Developer ID 서명과 Apple 공증이 없어 첫 실행이 차단될 수 있습니다. Windows는 Authenticode 서명이 없어 SmartScreen 경고가 나올 수 있습니다. [첫 실행 안내](https://github.com/GuruJung/b1pro-sebeolsik-firmware/blob/v1.1.0/README.md#설치와-복원에-도움이-필요할-때)를 확인하세요. 보호 기능을 끄지 마세요. 손상·악성 코드 경고가 뜨거나 조직 정책으로 차단되면 중단하세요.

## 설치할 파일 선택

**처음 설치한다면** 관리자 **4번**에서 공통 펌웨어의 `.b1fw`를 검사하세요. `3434:071A`, **배포자 서명 확인**(Ed25519), **세벌식 390 배포판 · Launcher 미지원**, **파일 버전 1.0.0**이 표시되어야 합니다. 이 버전은 선택한 파일의 버전입니다. 키보드에 현재 설치된 버전은 알 수 없습니다. 서명 검사가 실패하면 중단하세요. 정식 파일은 **2번**으로 설치합니다.

이 배포판은 기본 키맵을 사용합니다. Launcher 키 배정과 매크로, 키를 이용한 포인터 이동·클릭·스크롤을 지원하지 않습니다. 공장 초기화 후에도 Launcher 설정은 남아 있어 기존판으로 돌아가면 다시 적용될 수 있습니다.

**직접 빌드했다면** [개발자 가이드](https://github.com/GuruJung/b1pro-sebeolsik-firmware/blob/v1.1.0/docs/developer-guide.md#개발용-펌웨어-설치)를 따라 **4번**에서 기종, Launcher 지원 여부와 **개발용 · 미서명** 표시를 확인하세요. **6번 → 8. 파일 경로 직접 입력**에서 직접 만든 `.b1fw`의 전체 경로를 입력하세요. 명령어로는 `install-dev`를 사용하세요. 미서명 파일은 출처를 인증할 수 없습니다. 신뢰하는 소스에서 직접 만든 파일만 사용하세요. 개발용 파일과 Launcher 지원 바이너리는 배포하지 않습니다.

## 설치와 복원

1. 키맵을 따로 보관하세요. 키보드 한 대만 **Win·Cable**로 맞추고 USB 데이터 케이블로 연결하세요. **5번**으로 `3434:071A`를 확인한 뒤 위에서 고른 설치 메뉴와 파일을 선택하세요. 기본 백업 폴더를 쓰려면 Enter를 누르세요.
2. 안내가 나오면 **Fn과 빼기(-)를 3초간** 누르세요. 첫 진입에서는 읽기만 합니다. 설치 전 자동 백업이 실패하면 기록하지 않습니다. 홈 폴더 `B1Pro-Backups` 또는 지정한 폴더의 백업을 보관하세요. 백업에는 코드만 담기므로 키맵과 페어링은 복원할 수 없습니다.
3. Mac은 마운트 해제 완료를 기다리고 Windows는 `NRF52BOOT`를 안전하게 꺼내세요. 케이블을 5초간 뺐다가 다시 연결하세요. 일반 모드에서 대상과 파일을 확인한 뒤 **1과 Enter**로 승인하세요. 두 번째 안내에서 **Fn과 빼기(-)를 다시 3초간** 누르면 재검사 후 한 번 기록합니다. **기록 중에는 케이블을 뽑지 마세요.**
4. **종료 코드 8은 기록 결과 미확인입니다. 다시 기록하지 마세요.** 연결을 유지하고 프로그램 종료 후 [복구 안내](https://github.com/GuruJung/b1pro-sebeolsik-firmware/blob/v1.1.0/docs/recovery.md)에 따라 USB 연결과 실제 입력을 확인하세요. 재연결만으로 성공 여부를 알 수 없습니다.
5. [iPad 설정과 첫 입력](https://github.com/GuruJung/b1pro-sebeolsik-firmware/blob/v1.1.0/README.md#ipad-설정과-첫-입력)에 따라 영어 U.S.와 한국어 두벌식을 설정하세요. 영어에서 Caps Lock으로 한글로 바꾼 뒤 `kf`를 쳐서 ‘가’가 나오는지 확인하세요.

**이전 상태로 복원할 때**는 [3. 백업한 펌웨어 복원](https://github.com/GuruJung/b1pro-sebeolsik-firmware/blob/v1.1.0/docs/firmware-manager.md#설치와-복원은-두-번-진입합니다)에서 해당 키보드로 직접 만든 백업을 선택하세요. 복원할 때도 두 번 진입하고 직접 승인합니다. 복원 전에는 자동 백업이 없으므로 현재 상태도 필요하면 먼저 **1번**으로 백업하세요.

## 검증 범위와 한계

- **관리자 1.1.0**의 대상 OS별 자동 검사에서는 ZIP 구성과 고지, 압축을 푼 실행 파일의 버전과 도움말을 확인합니다. 정식 설치, 두 종류의 개발용 설치와 복원은 모의 장치로 검사합니다.
- **펌웨어 1.0.0**은 [기존 빌드](https://github.com/GuruJung/b1pro-sebeolsik-firmware/commit/a594f1c00191325f3ea3a1e6a99129bbfaf257fd)의 서명된 파일과 고지를 담은 ZIP을 그대로 사용합니다. [이전 실물 시험](https://github.com/GuruJung/b1pro-sebeolsik-firmware/blob/v1.1.0/docs/release-checks.md#2026-12-19-배포판과-cli-070)에서는 Apple Silicon Mac과 Parallels Windows 11 ARM에서 071A 한 대에 시험 서명본을 설치하고 기존판을 복원했습니다. 두 환경 모두 설치와 복원에서 동기화 결과가 불확실해 코드 8이 나왔습니다. 다시 기록하지 않고 별도로 읽어 시험본 및 원본과 코드가 일치하는지 확인했습니다.
- **미검증** 범위는 관리자 1.1.0을 사용한 실물 기록, 정식 서명본과 개발용 파일의 실물 설치, 실제 Windows x64 PC, 별도 컴퓨터의 다운로드 후 첫 실행, 최소 지원 OS 일반 계정, 2.4GHz 동글과 2시간 자동 절전입니다.
- [재배포 검토](https://github.com/GuruJung/b1pro-sebeolsik-firmware/blob/v1.1.0/docs/firmware-redistribution.md)에서 사전 컴파일된 라이브러리를 포함한 `app/src/24G` 전체에 Nordic 5-Clause를 적용한 것은 프로젝트의 판단입니다. 제조사가 아카이브 전체의 재배포를 명시적으로 확인한 것은 아닙니다. 구성 요소별 고지는 펌웨어 ZIP의 `b1pro-071a-standalone.notices.txt`를 참고하세요.
