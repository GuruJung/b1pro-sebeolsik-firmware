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

**Keychron Launcher와 세벌식 390을 함께 쓰려면** Apple Silicon Mac에서 [개발 환경](setup.md)을 준비한 뒤 다음 명령으로 직접 빌드하세요.

```bash
unset B1FW_SIGNING_KEY
bash scripts/build-firmware.sh sebeolsik390
```

이 빌드에서는 Launcher에서 직접 지정한 키가 우선합니다. 특정 Fn 단축키만 작동하지 않으면 같은 조합에 다른 기능을 지정했는지 확인하세요.

Launcher를 포함한 빌드와 공개판은 세벌식 390 변환 코어를 공유합니다. [Esc 역할과 연결 시 영어 요청 설정](../README.md#사용자-설정)도 공유하며 어느 쪽에서든 공장 초기화를 완료하면 두 설정이 꺼집니다.

공개한 세벌식 펌웨어를 소스에서 빌드하려면 `standalone`을 사용하세요. `baseline`은 공개 소스와 비교하기 위한 빌드입니다. 별도 체크아웃을 사용한다면 해당 경로에 맞게 `.local` 의존성과 가상 머신의 공유 폴더를 준비하세요.

```bash
unset B1FW_SIGNING_KEY
bash scripts/build-firmware.sh standalone
bash scripts/build-firmware.sh baseline
```

| 파일 | 용도 |
|---|---|
| `build/b1pro-071a-sebeolsik390.uf2` | Launcher를 포함한 세벌식 펌웨어 이미지 |
| `build/b1pro-071a-sebeolsik390.manifest.json` | 대상 기기, 주소 범위, 크기, SHA-256, 소스 커밋 등 빌드 정보 |
| `build/b1pro-071a-sebeolsik390.b1fw` | 이미지와 명세를 묶은 관리자용 패키지 |
| `build/b1pro-071a-standalone` 뒤에 `.uf2`, `.manifest.json`, `.b1fw` | Launcher 없는 배포판의 이미지, 명세, 개발용 패키지 |
| `build/standalone/review.json` | 빌드별 의존성 검사와 공개 보류 사유 |
| `build/b1pro-071a-baseline.uf2` | 공개 소스를 다시 빌드한 비교용 이미지 |
| `.local/recovery/stock-071a.uf2` | 환경 준비 단계에서 받은 제조사 복구 이미지 |

서명 없이 만든 `.b1fw`는 개발용이며 펌웨어 관리자로 설치할 수 없습니다. 배포용은 [Ed25519 서명 절차](firmware-package.md)에 따라 준비합니다. 개인키는 저장소 밖에 보관하세요. 빌드 산출물을 USB 드라이브에 직접 복사하지 마세요.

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
