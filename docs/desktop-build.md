# B1 Pro 펌웨어 관리자 CLI 빌드와 배포

관리자 1.1.0 빌드와 배포 절차입니다. [최신 관리자](https://github.com/GuruJung/b1pro-sebeolsik-firmware/releases/latest)를 받아 쓰는 경우에는 직접 빌드할 필요가 없습니다. 사용자에게는 실행 파일 한 개와 라이선스 고지를 담은 ZIP을 제공합니다. 사용자는 Go나 Python을 설치할 필요가 없습니다. 사용 순서는 [펌웨어 관리자 사용 방법](firmware-manager.md)을 참고하세요.

## Mac에서 관리자만 직접 빌드하기

Apple Developer ID 인증서 없이도 신뢰하는 버전의 소스에서 `b1fw`를 직접 빌드할 수 있습니다. [Go](https://go.dev/dl/) 1.27.5를 설치하고 저장소 루트에서 실행하세요. 최초 실행에는 Go 모듈을 내려받을 인터넷 연결이 필요할 수 있습니다.

```bash
mkdir -p build/local
CGO_ENABLED=0 go build -mod=readonly -trimpath -o build/local/b1fw ./cmd/b1fw
./build/local/b1fw version
./build/local/b1fw --selftest
./build/local/b1fw help
```

자체 검사가 통과하면 `./build/local/b1fw`로 메뉴를 엽니다. 관리자만 빌드할 때는 Python, 펌웨어 빌드 환경이나 서명용 비밀키가 필요 없습니다. 정식 설치(`install`)에는 [배포자 공개키](firmware-package.md)가 필요합니다.

[개발용 펌웨어 설치](developer-guide.md#개발용-펌웨어-설치)는 공개키 없이도 가능합니다. 빌드한 관리자의 `help`에서 `install-dev`를 확인하세요.

## 개발 환경

저장소 루트에서 [Go 1.27.5](https://go.dev/dl/)와 Python 3.12를 사용합니다. Go 모듈과 Python 의존성을 처음 내려받을 때 인터넷 연결이 필요합니다. 개발 도구 중 Python은 ZIP 생성, 기존 펌웨어 패키지와의 호환성 확인, 펌웨어 빌드·서명에 사용합니다.

패키지 호환성 검사에 과거 Go 판독기의 기준 커밋 `1673a8a32b780d5acfcf7984f788254e4fe81872`이 필요합니다. 이력이 없으면 검사가 실패합니다. 전체 이력을 받은 체크아웃에서 진행하세요.

### Mac과 Linux

```bash
unset B1FW_SIGNING_KEY
python3.12 -m venv .local/cli
source .local/cli/bin/activate
python3 -m pip install --only-binary=:all: -r scripts/requirements-firmware.txt
go mod download
go mod verify
python3 tests/unit/release_test.py
python3 tests/unit/draft_upload_test.py
go vet ./...
go test -count=1 ./...
go test -race -count=1 ./...
bash scripts/test-firmware-cli.sh --compat
bash scripts/build-firmware-cli.sh --selftest
```

경쟁 상태 검사에는 C 컴파일러가 필요합니다. Mac은 Apple Silicon과 Intel에서 각각 해당 아키텍처의 Go로 빌드합니다. Linux에서는 장치 없는 검사 용도로 `build/cli/b1fw`만 생성합니다.

### Windows x64

PowerShell에서 실행합니다.

```powershell
$ErrorActionPreference = "Stop"
Remove-Item Env:B1FW_SIGNING_KEY -ErrorAction SilentlyContinue
$env:PYTHONUTF8 = "1"
py -3.12 -m venv .local\cli
if ($LASTEXITCODE -ne 0) { exit 1 }
$env:Path = "$PWD\.local\cli\Scripts;$env:Path"
python -m pip install --only-binary=:all: -r scripts/requirements-firmware.txt
if ($LASTEXITCODE -ne 0) { exit 1 }
go mod download
if ($LASTEXITCODE -ne 0) { exit 1 }
go mod verify
if ($LASTEXITCODE -ne 0) { exit 1 }
python tests/unit/release_test.py
if ($LASTEXITCODE -ne 0) { exit 1 }
python tests/unit/draft_upload_test.py
if ($LASTEXITCODE -ne 0) { exit 1 }
go vet ./...
if ($LASTEXITCODE -ne 0) { exit 1 }
go test -count=1 ./...
if ($LASTEXITCODE -ne 0) { exit 1 }
.\scripts\test-firmware-cli.ps1 -Compat
if ($LASTEXITCODE -ne 0) { exit 1 }
.\scripts\build-firmware-cli.ps1 -SelfTest
if ($LASTEXITCODE -ne 0) { exit 1 }
```

## 산출물과 자체 검사

빌드 스크립트는 `CGO_ENABLED=0`과 `-trimpath`로 컴파일합니다. `build/cli/`에 생성되는 ZIP에는 아래 실행 파일, 자체 코드의 MIT 고지 `LICENSE`와 Go 및 실제 링크된 모듈의 라이선스 고지 `THIRD-PARTY-NOTICES.txt`만 들어갑니다. 펌웨어, 서명용 개인키, 백업은 포함하지 않습니다.

| 대상 | ZIP | 실행 파일 |
|---|---|---|
| macOS 13 이상 Apple Silicon | `b1fw-1.1.0-macos-arm64.zip` | `b1fw` |
| macOS 13 이상 Intel | `b1fw-1.1.0-macos-amd64.zip` | `b1fw` |
| Windows 10·11 x64 | `b1fw-1.1.0-windows-amd64.zip` | `b1fw.exe` |

자체 검사 옵션은 ZIP에서 실행 파일을 임시 폴더로 풀고 Mac 실행 권한을 복원합니다. 외부 런타임을 검색하지 않도록 PATH를 비운 뒤 `version`, `help`, `--selftest`를 실행합니다. 버전과 도움말의 관리자 버전은 1.1.0이어야 하고 도움말에 `install-dev`가 있어야 합니다. 자체 검사는 모의 장치로 정식 설치, 두 종류의 개발용 설치와 복원을 확인하며 실제 USB 기기를 조회하거나 기록하지 않습니다.

## Mac용 미공증 ZIP 배포

Mac용 관리자는 **Developer ID 서명과 Apple 공증 없이** Apple Silicon과 Intel용 ZIP을 따로 배포합니다. 이 방침은 정식 버전에도 적용합니다. ZIP에는 펌웨어를 넣지 않습니다. [ad hoc 서명](https://developer.apple.com/documentation/security/seccodesignatureflags/adhoc)은 개발자 신원을 담지 않습니다. ad hoc 서명만으로 [Apple 공증](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution/)을 받을 수 없습니다.

1. Mac 아키텍처별로 위의 자체 검사까지 마친 뒤 실행 파일의 실제 서명과 최종 ZIP의 SHA-256을 확인하세요. 아래 파일명은 Apple Silicon 예시입니다.

   ```bash
   codesign -dv --verbose=4 build/cli/b1fw
   codesign --verify --strict --verbose=2 build/cli/b1fw
   shasum -a 256 build/cli/b1fw-1.1.0-macos-arm64.zip
   ```

2. `Signature=adhoc`이면 ad hoc 서명, `code object is not signed at all`이면 코드 서명이 없는 빌드입니다. 서명이 없으면 위 검증도 실패합니다. 서명이 있는데 검증에 실패한 파일은 배포하지 마세요. 검증을 통과해도 Gatekeeper 허용 여부는 별개입니다.
3. 릴리스 설명에 커밋과 아키텍처, 해당 ZIP의 해시, 서명·공증 상태 및 [첫 실행 안내](../README.md#mac에서-처음-실행하기)를 함께 적으세요. SHA-256으로 파일 일치 여부를 확인할 수 있습니다. 배포자의 신원을 확인하려면 신뢰할 수 있는 경로에서 기준값을 받아야 합니다.
4. 1.1.0은 별도 Mac의 다운로드 후 첫 실행과 최소 지원 OS 일반 계정 수동 시험을 로컬 검사와 대상별 자동 검사로 대체합니다. 이 환경에서 실제 경고와 실행 가능 여부는 미검증으로 안내하세요.

## GitHub Actions에서 시험판 보관

[Checks](https://github.com/GuruJung/b1pro-sebeolsik-firmware/actions/workflows/checks.yml)는 Linux, Mac 두 아키텍처, Windows에서 검사합니다. 일반 push와 PR에서는 파일을 보관하지 않습니다. 공개 보관 승인을 받은 경우 **Run workflow**에서 `main`을 선택하고 CLI 시험판 보관 옵션(`keep_cli`)을 켜세요.

각 빌드가 검사를 통과하면 실행 요약에 해당 ZIP의 다운로드 링크, 커밋과 SHA-256이 표시됩니다. ZIP은 추가 압축 없이 **Artifacts**에 30일간 남습니다. 공개 저장소에 접근할 수 있는 GitHub 로그인 사용자가 내려받을 수 있습니다. GitHub Release는 자동으로 게시되지 않습니다.

## 정식 배포 전에 확인할 사항

`v1.1.0`은 새 관리자 1.1.0과 Launcher 없는 기존 펌웨어 1.0.0을 함께 제공합니다. [배포 조건](release-checks.md#관리자-110-배포-조건)을 먼저 확인하세요. 원래 [1.0.0 배포 절차](https://github.com/GuruJung/b1pro-sebeolsik-firmware/blob/v1.0.0/docs/desktop-build.md#정식-배포-전에-확인할-사항)는 당시 소스에 한해 적용합니다.

### 기존 펌웨어 검증

[펌웨어 원본](https://github.com/GuruJung/b1pro-sebeolsik-firmware/releases/tag/v1.0.0)의 `b1pro-sebeolsik390-1.0.0.zip`을 다시 받아 보관본과 바이트 단위로 대조하세요. SHA-256은 `aa257257064fbe0d9755a41542981f36a3a6babf4858e2631b6081301fca05f4`입니다. 펌웨어를 다시 빌드하거나 서명하지 마세요. 펌웨어와 서명 키를 CI에 보내지 마세요.

보관한 `v1.0.0` 체크아웃의 루트에서 당시 도구로 감사 기록, 서명, 고지와 시험 이미지를 재검증합니다. `tested_uf2`는 별도 보관한 실물 시험본, `original_checksums`는 당시 세 관리자 빌드 작업의 해시 목록, `original_assets`는 당시 다섯 첨부 파일이 든 폴더입니다. 모두 절대 경로로 지정하세요.

```bash
set -e
unset B1FW_SIGNING_KEY
python3 scripts/release.py verify --commit a594f1c00191325f3ea3a1e6a99129bbfaf257fd \
  --tested-uf2 "$tested_uf2" --checksums "$original_checksums" --output "$original_assets"
```

### 새 관리자 빌드와 초안 준비

1. 새 관리자 소스의 깨끗한 최종 `main`에서 위의 로컬 검사를 마치고 전체 커밋 SHA를 확인하세요. 원본과 비교해 펌웨어 소스와 빌드 입력에 변경이 없는지 점검하세요. [재배포 검토](firmware-redistribution.md)나 원본 검증에 필요한 자료가 없거나 일치하지 않으면 중단하세요. 같은 버전의 태그나 초안이 있다면 기존 작업부터 확인하세요.
2. 같은 SHA에서 [Checks](../.github/workflows/checks.yml)의 Linux, Mac 두 종류와 Windows 네 작업이 모두 성공해야 합니다. 취소, 시간 초과와 생략은 통과로 보지 않습니다. `keep_cli`는 끕니다.
3. 검증한 전체 SHA를 `target_commitish`로 지정하고 태그명 `v1.1.0`, `draft=true`, `prerelease=false`로 GitHub Release 초안을 준비하세요. 소유자와 초안 ID를 확인하세요. 이 단계에서는 태그를 만들지 않습니다.
4. [Stage CLI ZIPs](../.github/workflows/release-cli.yml)를 `main`에서 수동 실행합니다. `approved_sha`에는 검증한 40자리 소문자 SHA, `draft_id`에는 초안의 숫자 ID, `target`에는 `all`을 지정하세요. Mac 두 종류는 `bash scripts/build-firmware-cli.sh --release`, Windows x64는 `.\scripts\build-firmware-cli.ps1 -Release`로 직접 빌드합니다. ZIP에서 꺼낸 관리자의 버전·도움말·모의 설치와 복원, 아키텍처, 고지와 소스 커밋을 확인합니다. Mac에서 ad hoc 서명이 있으면 검증하며 Intel 빌드는 무서명도 허용합니다. Windows는 Authenticode 서명이 없습니다.
5. 각 작업이 원격 `main`, 초안과 검사한 ZIP의 해시를 확인하고 해당 관리자 ZIP 한 개만 올립니다. 같은 이름은 덮어쓰지 않습니다. 오류가 나면 원격 상태를 다시 확인하고 같은 작업의 **누락분**만 `target`에서 선택하세요. SHA나 파일이 다르면 중단하세요. 세 작업의 성공, 실행 ID, 초안 ID와 각 해시를 보관하세요.

### 로컬 조립과 재검증

검증한 Mac의 깨끗한 저장소에서 실행하세요. 빌드와 검토 자료를 그대로 보관합니다. 초안에서 받은 관리자 ZIP 세 개만 `build/managers`에 둡니다. 세 작업 요약의 해시 줄만 `build/managers.sha256`에 모으세요. 각 줄은 소문자 SHA-256, 공백 두 칸, ZIP 파일명 순서입니다. 경로에 링크가 없어야 합니다. `approved_sha`는 새 관리자의 검증한 전체 SHA, `firmware_zip`은 앞에서 검증한 보관본 ZIP의 절대 경로입니다. `tested_uf2`는 앞서 사용한 시험본 경로를 유지하세요. `assemble`은 새 폴더에 쓰고 `verify`는 이미 있는 다섯 파일을 읽어 확인합니다.

```bash
set -e
unset B1FW_SIGNING_KEY
python3 scripts/release.py assemble --commit "$approved_sha" --tested-uf2 "$tested_uf2" \
  --firmware-zip "$firmware_zip" --managers build/managers \
  --checksums build/managers.sha256 --output build/release-1.1.0
python3 scripts/release.py verify --commit "$approved_sha" --tested-uf2 "$tested_uf2" \
  --firmware-zip "$firmware_zip" --checksums build/managers.sha256 --output build/release-1.1.0
```

- 새 조립 도구는 관리자 세 ZIP의 구성·커밋·고지·해시, 원본 펌웨어 ZIP과 내부 파일의 해시, 서명 및 시험본과 UF2의 일치를 검사합니다. 현재 Mac용 관리자에서도 `verify`로 모델, 판, 서명, 파일 버전과 펌웨어 원본 커밋을 대조합니다. 원래 펌웨어 ZIP을 그대로 복사하고 네 ZIP용 `SHA256SUMS`만 새로 생성합니다.
- 초안에 `b1pro-sebeolsik390-1.0.0.zip`과 `SHA256SUMS`만 추가하세요. [릴리스 안내](release-notes-1.1.0.md)와 실제 첨부 파일명, 버전 및 서명 상태를 대조하세요. 초안의 첨부 다섯 개를 새 폴더로 내려받고 `verify`의 `--output`을 그 폴더로 바꿔 검사한 뒤 다섯 파일을 조립 원본과 각각 바이트 단위로 대조하세요.
- 공개 직전 소유자, 초안 ID, 원격 `main`과 초안이 가리키는 SHA, 태그 충돌 여부를 다시 확인하세요. 승인한 관리자 SHA에 `v1.1.0` 태그로 정식 공개하고 최신 릴리스로 설정하세요. 태그 대상, 사전 릴리스 표시 해제, [최신 릴리스 링크](https://github.com/GuruJung/b1pro-sebeolsik-firmware/releases/latest)와 다섯 파일의 다운로드 및 대조를 새 폴더에서 다시 확인하세요. 불일치가 있으면 추가 배포를 멈추고 알리세요. 기존 태그를 강제 이동하거나 릴리스를 자동 수정·삭제하지 마세요.
