# 펌웨어 관리자 빌드 및 배포 준비

현재 앱 버전은 시험용 0.5.0이다. 앱은 직접 펌웨어를 포함하지 않는다. 빌드는 저장소 루트에서 각 플랫폼의 Python 3.12로 실행한다. 의존성 설치 후에는 키보드나 인터넷 없이도 자체 검사가 가능하다. 실물 장치 검증, 라이선스 확인 및 공개 승인이 끝날 때까지 산출물을 공개하지 않는다.

## macOS

Apple Silicon과 Intel에서 각각 해당 아키텍처의 Python으로 빌드한다. 설치 대상은 macOS 13 이상이다. 배포 전에는 두 아키텍처 모두 최소 지원 버전에서 직접 실행을 확인한다.

```bash
python3.12 -m venv .local/gui
source .local/gui/bin/activate
python3 -m pip install --only-binary=:all: -r desktop/requirements.txt
python3 -m unittest discover -s tests/firmware_gui -v
bash scripts/build-firmware-gui.sh --selftest
```

`build/desktop/darwin-<아키텍처>/`에 DMG를 만들고 `dist/`에 앱 번들을 남긴다. Finder에서 DMG를 열어 앱을 응용 프로그램 폴더로 옮긴다. 이동식 볼륨 접근 요청은 펌웨어 읽기 및 기록에 필요하다.

## Windows

Windows 10·11 x64에서 x64 Python을 사용한다. 아래 명령은 PowerShell에서 실행한다.

```powershell
$env:PYTHONUTF8 = "1"
py -3.12 -m venv .local\gui
$env:Path = "$PWD\.local\gui\Scripts;$env:Path"
python -m pip install --only-binary=:all: -r desktop/requirements.txt
python -m unittest discover -s tests/firmware_gui -v
.\scripts\build-firmware-gui.ps1 -SelfTest
```

`build\desktop\win32-amd64\`에서 ZIP을 찾는다. 폴더 전체를 풀고 `B1Pro-Firmware-Manager.exe`를 실행한다. 같은 폴더의 `_internal`과 라이선스 자료를 유지한다.

## GitHub Actions에서 시험판 보관

[Checks](https://github.com/GuruJung/b1pro-sebeolsik-firmware/actions/workflows/checks.yml)에서 **Run workflow**를 열고 `main`을 선택한다. 공개 보관 승인을 받은 경우에만 시험판 보관 옵션을 체크한다. 일반 push와 PR, 옵션을 끈 수동 실행은 파일을 업로드하지 않는다.

각 운영체제에서 검사와 패키징을 통과한 파일은 실행 화면의 **Artifacts**에서 30일간 내려받을 수 있다. 공개 저장소이므로 GitHub에 로그인해 저장소를 읽을 수 있는 사람도 다운로드할 수 있다.

| 실행 환경 | 보관하는 파일 |
|---|---|
| Mac Apple Silicon | `B1Pro-Firmware-Manager-<버전>-macOS-arm64.dmg` |
| Mac Intel | `B1Pro-Firmware-Manager-<버전>-macOS-x64.dmg` |
| Windows x64 | `B1Pro-Firmware-Manager-<버전>-Windows-x64.zip` |

파일은 추가 압축 없이 보관한다. 실행 요약에서 커밋과 SHA-256을 확인한다. 펌웨어와 개인 백업은 포함하지 않는다. 아티팩트는 자동으로 Release에 게시되지 않는다. 정식 배포 시 아래 서명·공증과 실기 검사를 마치고 최종 파일의 SHA-256을 다시 계산한다.

## 검사 범위

- 자체 검사는 PyInstaller로 생성한 프로그램에 `--selftest`를 전달한다. 저장소 외부의 모듈 검색 경로와 분리된 임시 작업 디렉터리에서 Qt의 offscreen 플러그인을 사용한다. 실제 장치 작업은 수행하지 않는다.
- Linux에서는 같은 가상 환경에서 `bash scripts/build-firmware-gui.sh --selftest`로 묶음 실행만 검사할 수 있다. Linux용 설치 파일은 만들지 않는다.
- GitHub Actions는 플랫폼별 단위 검사, macOS 두 아키텍처의 DMG 생성 및 Windows ZIP 생성을 검사한다. 실제 키보드 호환성은 별도로 확인한다.
- 별도 컴퓨터에서 Python 없이 일반 계정으로 앱을 실행한다. 관리자 권한을 요구하지 않는지 확인하고, 승인된 실물에서 백업·설치·복원과 다른 플랫폼에서 만든 백업 호환성을 확인한다.

## 배포 준비

1. 펌웨어 배포자가 관리하는 Ed25519 공개키의 지문을 별도 경로로 확인하고 원본 32바이트 공개키만 `b1fw/profiles/release.pub`에 넣은 뒤 앱을 다시 빌드한다. 비공개키는 빌드 디렉터리와 저장소 밖에 둔다. 공개키가 없는 시험판은 배포용 패키지를 설치할 수 없다.
2. 프로그램과 펌웨어의 재배포 권한을 각각 검토한다. 배포물의 `THIRD-PARTY-NOTICES.txt` 및 `licenses`에는 Python, Qt, Shiboken, PyInstaller와 암호 라이브러리 관련 고지 및 라이선스를 포함한다. 공개 전에 실제 포함한 Qt 플러그인과 중첩된 타사 의존성의 고지를 대조하고, LGPL 적용 라이브러리의 정확한 대응 소스 제공 경로와 교체 방법을 준비한다. 라이브러리는 교체 가능한 별도 파일로 유지한다.
3. macOS에서는 개발자 키체인에 Developer ID Application 인증서를 준비한다. `B1_MAC_SIGN_IDENTITY`에 서명 ID를 지정하고 빌드하면 PyInstaller가 해당 인증서로 서명한다. `codesign --verify --deep --strict`로 앱을 확인하고 DMG도 `codesign --timestamp --sign`으로 서명한다. 승인된 배포 단계에서 `xcrun notarytool submit`으로 DMG를 공증한 후 `xcrun stapler staple` 및 `xcrun stapler validate`로 결과를 확인한다. 인증서를 지정하지 않은 기본 빌드는 배포용 서명이 없다.
4. Windows에서는 인증서 저장소와 Windows SDK의 SignTool을 사용한다. `signtool sign /fd SHA256 /tr <타임스탬프 URL> /td SHA256 /sha1 <인증서 지문> <실행 파일>`로 생성된 실행 파일을 서명한다. `signtool verify /pa`로 확인한 후 서명된 배포 폴더 전체를 다시 ZIP으로 묶는다.
5. 최종 서명된 DMG와 ZIP에서 앱 자체 검사를 반복하고 설치 검증을 마친다. 완성된 파일만 대상으로 SHA-256 목록을 만든다. 예시 명령은 macOS의 `shasum -a 256`과 PowerShell의 `Get-FileHash -Algorithm SHA256`이다.
