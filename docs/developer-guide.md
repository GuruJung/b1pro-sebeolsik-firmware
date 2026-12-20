# B1 Pro 세벌식 390 개발자 가이드

[사용자 가이드로 돌아가기](../README.md#사용자-가이드)

## 수정할 코드 찾기

먼저 [현재 제품 명세](dev-plans/current-spec.md)와 [구조 및 제약 사항](architecture.md)을 확인하세요.

| 작업 | 시작할 곳 |
|---|---|
| 세벌식 390 조합 및 두벌식 키 변환 | [변환 코어](../core/src/sebeol.c) |
| 키 입력 처리, 단축키, 연결별 상태, 설정 표시등 | [ZMK 어댑터](../firmware/zmk/adapter.c) · [표시등 제어](../firmware/zmk/feedback.inc) |
| 배포판 소스 생성과 전용 설정, 의존성 검사 | [배포판](../firmware/standalone) · [의존성 목록](../firmware/dependencies.json) · [감사 도구](../scripts/firmware_audit.py) |
| 펌웨어 관리자 CLI, 작업 순서, USB 장치 확인 | [명령어](../internal/cli) · [메뉴](../internal/menu) · [작업 제어](../internal/manager) · [장치 처리](../internal/device) |
| 펌웨어 파일, 기기 사양, 서명 검사 | [Go 검증기](../internal/packagefile) · [UF2 처리](../internal/firmware) · [Python 빌드 도구](../b1fw) · [패키지 형식과 서명 절차](firmware-package.md) |
| 빌드와 검증 | [스크립트](../scripts) · [자동 테스트](../tests) · [입력 실험 도구](../tools) |

## 소스 받기와 기본 검사

```bash
git clone https://github.com/GuruJung/b1pro-sebeolsik-firmware.git
cd b1pro-sebeolsik-firmware
```

아래 명령은 저장소 루트에서 실행합니다. 기본 검사에는 키보드나 펌웨어 파일이 필요 없습니다. Codex Cloud에서는 저장소가 연결된 환경에서 브랜치와 커밋을 먼저 확인하세요. 다른 환경에서 작업을 이어갈 때는 브랜치에 변경을 올리고 커밋이나 PR 주소를 공유하세요.

**Linux와 macOS**에서는 Git, Bash, Python 3.10 이상, C11 컴파일러와 ASan·UBSan 런타임이 필요합니다. macOS에서는 Xcode의 Clang을 사용합니다. 두 검사가 같은 실행 파일을 만들므로 순서대로 실행하세요.

```bash
bash scripts/smoke.sh
bash scripts/test-core.sh --sanitize
```

macOS에서는 입력 실험 도구 자체 검사도 실행합니다.

```bash
bash scripts/test-ipad-ime.sh --selftest
```

**Windows**에서는 PowerShell에서 다음 검사를 실행합니다.

```powershell
$env:PYTHONUTF8 = "1"
$env:PYTHONPATH = "scripts"
python scripts/uf2.py --selftest
if ($LASTEXITCODE -ne 0) { exit 1 }
python scripts/check-shortcuts.py --selftest
if ($LASTEXITCODE -ne 0) { exit 1 }
python tests/unit/hardware.py
if ($LASTEXITCODE -ne 0) { exit 1 }
```

## 펌웨어 빌드

Apple Silicon Mac에서 [개발 환경](setup.md)을 준비하세요. 별도 체크아웃을 사용한다면 해당 경로에 맞게 `.local` 의존성과 가상 머신의 공유 폴더를 준비하세요. `unset`을 실행한 뒤 원하는 판의 빌드 명령을 선택하세요.

```bash
unset B1FW_SIGNING_KEY
# Keychron Launcher 지원
bash scripts/build-firmware.sh sebeolsik390
# Keychron Launcher 미지원
bash scripts/build-firmware.sh standalone
```

기존판(`sebeolsik390`)은 Launcher에서 직접 지정한 키가 우선합니다. 특정 Fn 단축키만 작동하지 않으면 같은 조합에 다른 기능을 지정했는지 확인하세요. 배포판(`standalone`)은 기본 키맵만 사용하며 이전 Launcher 설정을 지우지 않습니다.

두 판은 세벌식 390 변환 코어와 [Esc 역할 및 연결 시 영어 요청 설정](../README.md#사용자-설정)을 공유합니다. 어느 쪽에서든 공장 초기화를 완료하면 두 설정이 꺼집니다.

| 파일 | 용도 |
|---|---|
| `build/b1pro-071a-sebeolsik390.b1fw` | Launcher 지원 · 개발용 `sebeolsik390` |
| `build/b1pro-071a-standalone.b1fw` | Launcher 미지원 · 개발용 `sebeolsik390-standalone` |
| 각 패키지와 같은 이름의 `.uf2`와 `.manifest.json` | 이미지와 빌드 정보(대상 기기, 주소 범위, 크기, SHA-256, 소스 커밋 등) |
| `build/standalone/review.json` | 빌드별 의존성 검사와 공개 보류 사유 |
| `build/b1pro-071a-baseline.uf2` | `bash scripts/build-firmware.sh baseline`으로 만드는 비교 전용 이미지 |
| `.local/recovery/stock-071a.uf2` | 환경 준비 단계에서 받은 제조사 복구 이미지 |

## 개발용 펌웨어 설치

**신뢰하는 소스에서 직접 만든 개발용 `.b1fw`만 사용하세요.** 미서명 파일의 SHA-256으로는 제작자나 안전성을 확인할 수 없습니다. [두 빌드](#펌웨어-빌드) 모두 아래 절차를 따릅니다. `baseline`과 단독 UF2는 설치할 수 없습니다. USB 드라이브에 직접 복사하지 마세요.

### 관리자 준비와 파일 검사

GitHub 릴리스 1.0.0의 관리자는 개발용 파일을 검사만 할 수 있습니다. Mac에 [Go 1.27.5](https://go.dev/dl/)를 설치하고 이 소스의 저장소 루트에서 관리자를 빌드하세요. 자체 검사가 통과하고 **`help`에 `install-dev`가 표시되는지** 확인하세요. 버전 번호만으로는 구별할 수 없습니다.

```bash
mkdir -p build/local
CGO_ENABLED=0 go build -mod=readonly -trimpath -o build/local/b1fw ./cmd/b1fw
./build/local/b1fw --selftest
./build/local/b1fw help
```

Windows에서는 [Windows x64 빌드 절차](desktop-build.md#windows-x64)를 마치고 PowerShell에서 `.\build\cli\b1fw.exe help`를 확인하세요. 아래 명령의 `./build/local/b1fw`를 `.\build\cli\b1fw.exe`로 바꾸고 Mac에서 만든 패키지의 실제 경로를 사용하세요.

키보드를 연결하기 전에 설치할 패키지를 검사합니다. 아래 예시는 Launcher 지원판입니다. 미지원판은 검사와 설치 명령 모두 파일 경로를 `build/b1pro-071a-standalone.b1fw`로 바꾸세요.

```bash
./build/local/b1fw verify build/b1pro-071a-sebeolsik390.b1fw
```

`3434:071A`, Launcher 지원 여부, **개발용 · 미서명**, 빌드 커밋과 사양 및 무결성 검사 결과를 확인하세요. 패키지 SHA-256은 빌드 마지막에 출력된 값과 대조할 수 있습니다. 개발용은 파일 버전이 없어도 됩니다. 정식 파일은 [Ed25519 서명](firmware-package.md)을 확인하는 2번(`install`) 전용입니다. 서명 검사에 실패하면 중단하세요.

### 설치와 취소

[복구 절차](recovery.md)를 먼저 확인하고 키맵을 따로 보관하세요. **B1 Pro ANSI 3434:071A 한 대**만 Win·Cable로 맞춰 USB 데이터 케이블로 연결하세요. 메뉴를 쓰려면 저장소 루트에서 `./build/local/b1fw`를 실행한 뒤 **6. 개발용 펌웨어 설치 → 8. 파일 경로 직접 입력**에서 검사한 파일의 경로를 입력하세요. 명령어로 시작하려면 다음과 같이 실행하세요.

```bash
./build/local/b1fw install-dev build/b1pro-071a-sebeolsik390.b1fw
```

1. 백업 기본 위치는 홈 폴더의 `B1Pro-Backups`입니다. 다른 위치는 명령 끝에 `--backup-dir "기존 로컬 폴더"`를 붙여 지정하세요. 메뉴에서는 Enter로 기본 위치를 선택합니다.
2. 첫 안내에서 **Fn과 빼기(-)를 3초간** 누르세요. 관리자가 현재 코드를 자동 백업하고 다시 읽어 확인합니다. 실패하면 기록하지 않습니다. Mac에서는 **마운트 해제 완료**를 기다리고 Windows에서는 `NRF52BOOT`를 안전하게 꺼내세요. 해제 확인 후 USB 케이블을 5초간 뺐다가 다시 연결하세요. 자동 해제 실패 시 [관리자 안내](firmware-manager.md#설치와-복원은-두-번-진입합니다)를 따르세요.
3. 일반 모드로 돌아오면 기기, 파일, Launcher 지원 여부, 미서명 표시와 백업 위치를 확인하세요. 승인하려면 최종 확인 화면에서 **`1`과 Enter**를 한 번 누르세요. 직접 빌드했는지 따로 묻거나 해시를 입력받지 않습니다. **`0` 또는 빈 입력**으로 취소하면 기록하지 않습니다.
4. 두 번째 안내에서 **Fn과 빼기(-)를 다시 3초간** 누르세요. 관리자가 같은 기기와 승인한 파일을 확인하고 백업과 현재 코드를 대조한 뒤 한 번만 기록합니다. **기록 중에는 케이블을 뽑지 마세요.**

**종료 코드 8이면 다시 기록하지 마세요.** 프로그램이 끝날 때까지 연결을 유지하고 파일과 백업을 보관한 뒤 [복구 안내](recovery.md)를 따르세요. USB 재연결만으로 기록 결과를 알 수 없습니다. [실제 입력](../README.md#ipad-설정과-첫-입력)도 확인하세요. 기록 결과를 확인한 뒤 이전 상태로 돌아가려면 **3. 백업한 펌웨어 복원**에서 본인의 설치 전 백업을 선택하세요. 복원 전에는 자동 백업이 없습니다.

## 펌웨어 관리자 실행과 패키징

직접 빌드하려면 [Mac에서 관리자만 빌드하는 방법](desktop-build.md#mac에서-관리자만-직접-빌드하기)을 참고하세요.

Go 1.27.5로 저장소 루트에서 실행합니다. `--selftest`는 합성 데이터와 모의 장치로 설치와 복원을 확인합니다.

```bash
go run ./cmd/b1fw help
go run ./cmd/b1fw --selftest
go vet ./...
go test -count=1 ./...
```

[CLI 빌드 및 배포 준비](desktop-build.md)에 따라 개발용 Python 환경을 준비한 뒤 기존 Python 도구와의 양방향 패키지 호환성을 검사하고 ZIP을 만듭니다.

**Mac 및 Linux**

```bash
go test -race -count=1 ./...
bash scripts/test-firmware-cli.sh --compat
bash scripts/build-firmware-cli.sh --selftest
```

**Windows PowerShell**

```powershell
.\scripts\test-firmware-cli.ps1 -Compat
if ($LASTEXITCODE -ne 0) { exit 1 }
.\scripts\build-firmware-cli.ps1 -SelfTest
if ($LASTEXITCODE -ne 0) { exit 1 }
```

배포 대상에서는 `build/cli/`에 단일 실행 파일과 라이선스 고지를 포함한 ZIP이 생성됩니다. Linux는 모의 검사용 실행 파일만 만듭니다.

Mac용 관리자는 [미공증 ZIP 배포 절차](desktop-build.md#mac용-미공증-zip-배포)에 따라 준비합니다. 펌웨어는 ZIP에 포함하지 않습니다. 릴리스에 빌드한 커밋, 아키텍처별 SHA-256, 서명·공증 상태와 첫 실행 안내를 함께 표시하세요.

## 펌웨어 변경 사항 검증

**펌웨어**를 수정했다면 준비된 Mac에서 [검사 절차와 실기 시험표](testing.md)를 읽고 입력 비교 도구, 가상 iPad 검사와 전체 평가를 실행합니다.

```bash
bash scripts/build-mac.sh --run
bash scripts/test-ipad-simulator.sh
bash scripts/eval.sh
```

- Mac 비교 도구에서 **새 기록 시작**을 누르고 `mfskgw`를 입력하면 참조와 결과가 모두 ‘한글’이어야 합니다. 이 창에서만 키 위치와 시각을 기록하고 포커스를 잃으면 중단합니다. JSON으로 저장해 다시 비교할 수 있습니다. 개인정보나 비밀번호를 입력하지 마세요.
- 전체 평가 결과는 `build/evaluation/results.json`과 `build/evaluation/summary.md`에서 확인합니다. 시스템 한영 전환은 [가상 iPad 입력기 실험](ime-experiments.md)을 참고하세요. 기본 검사는 자동으로 키를 보내지 않습니다.
- 자동 검사 결과와 실물 키보드의 무선 전송, 설치·복원, iPad 앱별 입력 결과를 구분해 기록하세요. 클라우드 검사에서 실제 USB 장치를 사용하지 마세요. 부트로더 진입, 펌웨어 기록, 초기화와 페어링 삭제는 별도 승인을 받은 뒤에만 진행하세요.

## GitHub Actions 검사와 배포 준비

[Checks](https://github.com/GuruJung/b1pro-sebeolsik-firmware/actions/workflows/checks.yml)는 `main`에 푸시하거나 PR을 열면 Linux, macOS 두 아키텍처, Windows에서 검사합니다. 일반 실행에서는 설치 파일을 보관하지 않습니다.

정식 `v1.0.0`에는 `keep_cli`를 사용하지 않습니다. [배포 절차](desktop-build.md#정식-배포-전에-확인할-사항)에서 검증한 커밋으로 관리자 ZIP만 비공개 초안에 올립니다. [펌웨어 재배포 검토](firmware-redistribution.md)와 실물 근거 대조를 통과한 경우에만 서명된 펌웨어 ZIP과 해시 목록을 별도로 추가합니다.

## 입력 처리 시 주의할 점

- 키보드는 표준 HID(사람이 사용하는 입력 장치의 통신 규격)로 키 입력을 보냅니다. 세벌식 모드의 Caps Lock과 Shift+Space는 모두 Shift 없이 Caps Lock을 한 번 눌렀다 뗀 것으로 전달합니다.
- 영어 동기화에 쓰는 `LANG2`는 iPad에 영어 입력을 요청하는 키 신호입니다. 수동 동기화 순서는 **대기 문자 확정 → LANG2 누름·해제 → 50ms → 왼쪽 Ctrl 누름 → 30ms → Ctrl 해제 → 50ms → Esc 누름·해제**입니다. 시간은 직전 전송이 끝난 시점부터의 최소 간격입니다. 연결 시 자동 요청은 대기 후 LANG2만 보냅니다.
- Cmd·Ctrl·Alt 조합, 기존 Fn 키 배정과 Launcher를 포함한 빌드의 사용자 설정을 우선합니다. 다른 키를 먼저 누른 상태의 Esc는 기존 조합으로 전달합니다. 전송 오류로 기본 모드에 복귀할 때는 펌웨어가 누른 키를 해제합니다. 연결 대상이 바뀌면 이전 대상의 대기 입력을 새 기기에 보내지 않습니다.

## 공개 범위와 라이선스

권리를 보유한 자체 작성 부분에는 [MIT License](../LICENSE)를 적용합니다. 범위는 `core/`, `firmware/`, `cmd/b1fw/`, `internal/`, `b1fw/`와 관련 빌드·패키지·검증 코드입니다. 외부 자료와 생성된 타사 코드, 결합한 이미지 전체에는 일괄 적용되지 않습니다. [참고 설정의 MIT 고지](../firmware/zmk/config/LICENSE.reference)는 해당 자료에 적용됩니다. 타사 코드와 바이너리의 배포 조건은 [펌웨어 재배포 검토](firmware-redistribution.md)와 [CLI 배포 문서](desktop-build.md) 및 ZIP의 `THIRD-PARTY-NOTICES.txt`를 확인하세요. 공개 커밋, 로그와 이슈에는 개인 키맵, 입력 기록, 장치 백업, 페어링 정보나 인증 정보를 남기지 마세요.
