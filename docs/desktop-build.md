# B1 Pro 펌웨어 관리자 CLI 빌드와 배포

`b1fw` 0.7.0은 시험판입니다. 사용자에게는 실행 파일 한 개와 라이선스 고지를 담은 ZIP을 제공합니다. 사용자는 Go나 Python을 설치할 필요가 없습니다. 사용 순서는 [펌웨어 관리자 사용 방법](firmware-manager.md)을 참고하세요.

## Mac에서 관리자만 직접 빌드하기

Apple Developer ID 인증서 없이도 신뢰하는 버전의 소스에서 `b1fw`를 직접 빌드할 수 있습니다. [Go](https://go.dev/dl/) 1.27.5를 설치하고 저장소 루트에서 실행하세요. 최초 실행에는 Go 모듈을 내려받을 인터넷 연결이 필요할 수 있습니다.

```bash
mkdir -p build/local
CGO_ENABLED=0 go build -mod=readonly -trimpath -o build/local/b1fw ./cmd/b1fw
./build/local/b1fw version
./build/local/b1fw --selftest
```

자체 검사가 통과하면 `./build/local/b1fw`로 메뉴를 엽니다. 관리자만 빌드할 때는 Python, 펌웨어 빌드 환경이나 서명용 비밀키가 필요 없습니다. 펌웨어를 설치하려면 빌드한 소스에 [배포자 공개키](firmware-package.md)가 포함되어 있어야 합니다.

## 개발 환경

저장소 루트에서 [Go 1.27.5](https://go.dev/dl/)와 Python 3.12를 사용합니다. Go 모듈과 Python 의존성을 처음 내려받을 때 인터넷 연결이 필요합니다. 개발 도구 중 Python은 ZIP 생성, 기존 펌웨어 패키지와의 호환성 확인, 펌웨어 빌드·서명에 사용합니다.

### Mac과 Linux

```bash
python3.12 -m venv .local/cli
source .local/cli/bin/activate
python3 -m pip install --only-binary=:all: -r scripts/requirements-firmware.txt
go mod download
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
$env:PYTHONUTF8 = "1"
py -3.12 -m venv .local\cli
if ($LASTEXITCODE -ne 0) { exit 1 }
$env:Path = "$PWD\.local\cli\Scripts;$env:Path"
python -m pip install --only-binary=:all: -r scripts/requirements-firmware.txt
if ($LASTEXITCODE -ne 0) { exit 1 }
go mod download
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
| macOS 13 이상 Apple Silicon | `b1fw-0.7.0-macos-arm64.zip` | `b1fw` |
| macOS 13 이상 Intel | `b1fw-0.7.0-macos-amd64.zip` | `b1fw` |
| Windows 10·11 x64 | `b1fw-0.7.0-windows-amd64.zip` | `b1fw.exe` |

자체 검사 옵션은 ZIP에서 실행 파일을 임시 폴더로 풀고 Mac 실행 권한을 복원합니다. 외부 런타임을 검색하지 않도록 PATH를 비운 뒤 `version`, `help`, `--selftest`를 실행합니다. 자체 검사는 모의 장치로 설치와 복원을 확인하며 실제 USB 기기를 조회하거나 기록하지 않습니다.

## Mac용 미공증 ZIP 배포

Mac용 관리자는 **Developer ID 서명과 Apple 공증 없이** Apple Silicon과 Intel용 ZIP을 따로 배포합니다. 이 방침은 정식 버전에도 적용합니다. ZIP에는 펌웨어를 넣지 않습니다. [ad hoc 서명](https://developer.apple.com/documentation/security/seccodesignatureflags/adhoc)은 개발자 신원을 담지 않습니다. ad hoc 서명만으로 [Apple 공증](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution/)을 받을 수 없습니다.

1. Mac 아키텍처별로 위의 자체 검사까지 마친 뒤 실행 파일의 실제 서명과 최종 ZIP의 SHA-256을 확인하세요. 아래 파일명은 Apple Silicon 예시입니다.

   ```bash
   codesign -dv --verbose=4 build/cli/b1fw
   codesign --verify --strict --verbose=2 build/cli/b1fw
   shasum -a 256 build/cli/b1fw-0.7.0-macos-arm64.zip
   ```

2. `Signature=adhoc`이면 ad hoc 서명, `code object is not signed at all`이면 코드 서명이 없는 빌드입니다. 서명이 없으면 위 검증도 실패합니다. 서명이 있는데 검증에 실패한 파일은 배포하지 마세요. 검증을 통과해도 Gatekeeper 허용 여부는 별개입니다.
3. 릴리스 설명에 커밋과 아키텍처, 해당 ZIP의 해시, 서명·공증 상태 및 [첫 실행 안내](../README.md#mac에서-처음-실행하기)를 함께 적으세요. SHA-256으로 파일 일치 여부를 확인할 수 있습니다. 배포자의 신원을 확인하려면 신뢰할 수 있는 경로에서 기준값을 받아야 합니다.
4. 공개 전에는 별도 Mac에서 브라우저로 받은 ZIP을 풀어 첫 실행 경고와 실행 가능 여부를 기록하세요. 로컬 빌드나 모의 검사만으로 다운로드 후 동작을 판정하지 마세요.

## GitHub Actions에서 시험판 보관

[Checks](https://github.com/GuruJung/b1pro-sebeolsik-firmware/actions/workflows/checks.yml)는 Linux, Mac 두 아키텍처, Windows에서 검사합니다. 일반 push와 PR에서는 파일을 보관하지 않습니다. 공개 보관 승인을 받은 경우 **Run workflow**에서 `main`을 선택하고 CLI 시험판 보관 옵션(`keep_cli`)을 켜세요.

각 빌드가 검사를 통과하면 실행 요약에 해당 ZIP의 다운로드 링크, 커밋과 SHA-256이 표시됩니다. ZIP은 추가 압축 없이 **Artifacts**에 30일간 남습니다. 공개 저장소에 접근할 수 있는 GitHub 로그인 사용자가 내려받을 수 있습니다. GitHub Release는 자동으로 게시되지 않습니다.

## 정식 배포 전에 확인할 사항

[071A 배포 전 확인 기록](release-checks.md)에서 실제로 확인한 환경과 남은 검사를 구분합니다.

1. [배포자 서명 절차](firmware-package.md)에 따라 등록된 32바이트 Ed25519 공개키 `b1fw/profiles/release.pub`의 지문을 확인하고, 새 키를 등록한 경우 CLI를 다시 빌드합니다. 개인키를 저장소와 CI에 넣지 마세요. 공개키 없는 시험판은 배포용 펌웨어 설치를 차단합니다.
2. 관리자 자체 코드와 의존성의 배포 권한 및 고지를 확인합니다. 펌웨어는 [별도로 검토](firmware-redistribution.md)합니다.
3. Mac은 위의 미공증 ZIP 절차를 따릅니다. Windows 배포용 실행 파일에는 Authenticode 서명을 적용한 뒤 ZIP을 다시 만듭니다. 각 운영체제에서 최종 ZIP의 자체 검사와 SHA-256 확인을 마칩니다. 기본 빌드 스크립트는 배포용 서명과 공증을 수행하지 않습니다.
4. 최소 지원 버전의 일반 사용자 계정에서 압축 해제와 실행을 확인합니다. 실물 작업은 별도 승인 후에만 진행합니다. 백업, 기록 없는 일반 모드 복귀, 두 차례의 장치 식별, 설치, 다른 운영체제에서 만든 백업 복원, iPad 입력을 각각 검증합니다. 자동 검사 통과만으로 실물 호환성을 확정할 수 없습니다.
