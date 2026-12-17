# iPad에서 쓰는 B1 Pro 세벌식 390

[![기본 검사](https://github.com/GuruJung/b1pro-sebeolsik-firmware/actions/workflows/checks.yml/badge.svg)](https://github.com/GuruJung/b1pro-sebeolsik-firmware/actions/workflows/checks.yml)

Keychron B1 Pro에 이 펌웨어를 설치하면 iPad에서 익숙한 **세벌식 390**으로 한글을 쓸 수 있습니다. iPad에는 별도 앱이 필요 없습니다. 평소처럼 **Caps Lock**이나 **Shift+Space**로 한영을 전환하세요.

**현재 배포 상태** — Keychron과 별개로 개발한 비공식 프로젝트입니다. Mac·Windows용 **B1 Pro 펌웨어 관리자 0.5.0**은 시험판이며 세벌식 펌웨어는 아직 배포하지 않습니다. 시험판에는 배포자 서명을 확인할 공개키가 없어 세벌식 펌웨어를 설치할 수 없습니다.

[사용자 가이드](#사용자-가이드) · [처음 입력하기](#ipad-설정과-첫-입력) · [단축키](#자주-사용하는-단축키) · [개발자 가이드](#개발자-가이드)

## 사용자 가이드

### 어떻게 작동하나요?

세벌식 390에서 **한글**을 치려면 영문 자판의 `mfskgw` 자리를 누릅니다. 키보드가 이 입력을 두벌식 순서로 바꿔 보내고, iPad가 글자를 조합합니다. 그래서 손은 세벌식으로 움직여도 **iPad의 한국어 자판은 두벌식**으로 설정합니다.

```text
세벌식 390으로 입력    B1 Pro가 두벌식으로 변환    iPad에 표시
      mfskgw        →          gksrmf          →     한글
```

| 눌러 볼 키 | 키보드가 보내는 키 | 화면에 나오는 글자 |
|---|---|---|
| `kf` | `rk` | 가 |
| `kfxkf` | `rkrrk` | 각가 |
| `kfkkf` | `rkRk` | 가까 |
| `mfskgw` | `gksrmf` | 한글 |
| `mfxk4` | `gkrry` | 학교 |

### 내 키보드도 사용할 수 있나요?

실물로 확인한 모델은 **Keychron B1 Pro ANSI n-version (USB ID `3434:071A`)** 한 가지입니다. 같은 이름의 제품도 사양이 다를 수 있습니다. 키보드를 **Cable**로 맞추고 데이터 전송이 가능한 USB 케이블로 컴퓨터에 연결하세요.

- **Mac**에서 시스템 정보 → USB → Keychron B1 Pro를 열고 공급업체 ID `0x3434`와 제품 ID `0x071a`를 확인하세요.
- **Windows**에서 장치 관리자 → 해당 USB 장치의 속성 → 자세히 → 하드웨어 ID를 열고 `VID_3434&PID_071A`를 확인하세요.

**ID가 다르거나 확인되지 않으면 설치하지 마세요.** 사용 대상은 iPadOS 26이며, 키보드는 Bluetooth, USB, 2.4GHz 연결을 지원하도록 설계했습니다.

### 펌웨어 설치와 백업

펌웨어 관리자는 macOS 13 이상(Apple Silicon·Intel)과 Windows 10·11 x64용입니다. 앱과 키보드에 넣을 펌웨어 파일은 별개입니다. **관리자를 통한 실물 설치와 복원은 아직 검증하지 않았습니다.** 아래는 서명된 펌웨어와 이를 지원하는 관리자가 배포된 뒤의 사용 순서입니다.

1. [제조사 복구 절차](https://www.keychron.com/blogs/archived/how-to-use-the-launcher-web-app-or-manually-flash-firmware-for-your-b-pro-series-keyboard)를 확인하고 필요한 키맵을 별도로 저장하세요. 펌웨어를 바꾸면 키맵과 Bluetooth 페어링이 사라질 수 있으며, 관리자 백업에는 이 설정이 포함되지 않습니다.
2. 관리자에서 키보드 ID를 확인하고 **기존 펌웨어 백업**으로 원본을 컴퓨터에 보관하세요.
3. **세벌식 펌웨어 설치**에서 배포용 `.b1fw` 파일을 선택하세요. 앱이 파일에 기록된 기종과 실제 내용을 검사하고 현재 펌웨어를 한 번 더 백업합니다. 대상과 백업 위치를 확인한 뒤 설치를 시작하세요.
4. 키보드가 다시 연결되면 iPad에서 직접 입력해 보세요. 이전 펌웨어로 돌아갈 때는 **백업한 펌웨어 복원**에서 직접 만든 `.b1fw`를 선택하세요. 복원 전에는 자동 백업이 없으므로 필요한 상태를 먼저 저장하세요.

앱이 같은 키보드인지 확인할 수 없으면 설치와 복원을 중단합니다. [관리자 사용 방법](docs/firmware-manager.md)과 [연결 오류 및 복구 안내](docs/recovery.md)를 참고하세요.

### iPad 설정과 첫 입력

이미 세벌식 펌웨어를 설치했다면 다음 순서로 확인하세요.

1. 키보드를 연결하고 iPad의 **설정 → 일반 → 키보드 → 하드웨어 키보드**에서 영어는 **U.S.**, 한국어는 **두벌식**으로 설정하세요. Caps Lock으로 언어를 전환하는 옵션을 켜세요.
2. 키보드 전원을 새로 켠 뒤 iPad에서 **영어**를 선택하세요. 키보드도 영어로 시작합니다.
3. 메모 앱에서 빈 줄을 열고 B1 Pro의 **Caps Lock**을 한 번 눌러 한글로 바꾸세요.
4. `kf`를 누르면 **가**, `mfskgw`를 누르면 **한글**이 나오는지 확인하세요.

### 입력 방식 이해하기

**입력 언어**는 지금 영어와 한글 중 무엇을 쓰는지, **입력 모드**는 키보드가 세벌식 입력을 변환할지 정합니다.

| 입력 모드 | 영어를 쓸 때 | 한글을 쓸 때 |
|---|---|---|
| **세벌식 모드(변환 모드)** · 전원을 켰을 때 | 영문 키를 그대로 보냅니다. | 세벌식 390으로 친 키를 두벌식으로 바꿔 보냅니다. |
| **기본 모드(Native 모드)** | 영문 키를 그대로 보냅니다. | 누른 키를 그대로 보냅니다. iPad가 두벌식이면 두벌식으로 입력됩니다. |

세벌식을 계속 쓴다면 모드를 바꿀 필요가 없습니다. 세벌식 모드 안에서 한영을 전환하면 됩니다.

```text
영어 (전원을 켰을 때)  ←── Caps Lock 또는 Shift+Space ──→  한글 (세벌식 390)
```

키보드는 자신이 보낸 한영 전환 키를 기억합니다. iPad 화면이나 다른 키보드에서 언어를 바꾸면 B1 Pro가 그 변화를 알 수 없어 양쪽의 언어가 어긋날 수 있습니다.

### 자주 사용하는 단축키

세벌식 모드의 기본 설정입니다. 평소에는 첫 두 가지 중 손에 익은 것을 쓰세요.

| 단축키 | 하는 일 | 이 키를 쓰는 이유 |
|---|---|---|
| **Caps Lock** | 영어와 한글을 오갑니다. | iPad에서 한영 전환에 쓰는 키를 그대로 쓸 수 있습니다. |
| **Shift+Space** | 왼쪽 또는 오른쪽 Shift를 누른 채 Space를 누르면 한영이 한 번 바뀝니다. | 기존에 이 조합으로 한영을 전환하던 세벌식 사용자가 손에 익은 방식을 유지할 수 있습니다. |
| **Fn+Caps Lock** | iPad는 그대로 두고 키보드가 기억하는 언어만 바꿉니다. | 평소 한영 키에 Fn을 더해 키보드 쪽만 맞춘다고 기억하세요. |
| **Fn+Esc** | 키보드를 영어로 바꾸고 iPad에도 영어 전환을 요청한 뒤 Esc를 한 번 보냅니다. | vi나 Vim에서 Esc로 글쓰기를 끝내고 바로 영문 명령을 입력할 때 편리합니다. |
| **Esc** | 언어를 유지하고 Esc를 그대로 보냅니다. 연타와 길게 누르기도 됩니다. | 창을 닫거나 작업을 취소한 뒤 같은 언어로 계속 쓸 수 있습니다. |

**iPad에 한국어가 표시되는데 `kf`가 ‘ㅏㄹ’로 나오나요?** 키보드만 영어로 인식하고 있을 수 있습니다. **Fn+Caps Lock**을 한 번 누르고 다시 `kf`를 쳐 보세요. iPad의 언어 표시가 그대로이고 **가**가 나오면 맞춰진 것입니다.

**Fn+Esc로 영어를 요청할 때** 약 0.13초 동안 새로 누른 키는 입력되지 않습니다. 이때 누른 키는 완전히 놓았다가 다시 누르세요. iPad가 요청을 무시하거나 전환에 1초 넘게 걸릴 수도 있습니다. 앱에 따라 Ctrl 단독 동작이나 Esc에 연결된 창 닫기·취소도 실행될 수 있습니다.

### 사용자 설정

**Fn+E의 E는 Edit(설정 편집)의 약자입니다.** Fn+E를 누른 상태에서 변경하려는 설정에 해당하는 키를 추가로 누릅니다.

| 단축키 | 바뀌는 설정 | 켰을 때 |
|---|---|---|
| **Fn+E+Esc** | 마지막 키인 Esc의 동작을 변경합니다. | Esc와 Fn+Esc의 역할을 맞바꿉니다. 영어 명령을 자주 쓰면 Esc만 눌러 영어 전환을 요청할 수 있습니다. 일반 Esc는 Fn+Esc로 보냅니다. |
| **Fn+E+L** | 연결 시 입력 언어 설정을 변경합니다. L은 Language로 기억하면 쉽습니다. | 다음 부팅이나 연결 대상 변경부터 연결 준비가 끝난 뒤 1초를 기다렸다가 영어 전환만 요청합니다. |

두 설정 모두 처음에는 꺼져 있습니다. 아래 방법으로 설정을 켜고, 같은 과정을 반복하면 다시 끌 수 있습니다.

1. 세벌식 모드에서 **Fn**을 먼저 누르고 **E**를 더한 다음 **Esc** 또는 **L**을 누르세요.
2. 세 키를 함께 **1초간** 유지하세요. 짧게 누르거나 다른 키를 추가하면 취소됩니다. Fn+E만 누르면 아무 글자도 입력되지 않습니다.
3. 배터리 표시등을 확인하세요. **초록 두 번**은 켜짐, **빨강 두 번**은 꺼짐, **파랑 세 번**은 저장 실패로 이전 설정을 유지한다는 뜻입니다. 다음 변경 전에는 E와 마지막 키를 모두 놓으세요.

각 설정은 전원을 꺼도 저장되며 USB, Bluetooth 1~3, 2.4GHz에 공통으로 적용됩니다. 자동 영어 전환을 켜면 연결 준비 후 1초 동안 새로 누른 키는 입력되지 않으므로 놓았다가 다시 누르세요. 연결 준비가 끝나기 전에 입력을 시작하면 이번에는 전환 요청을 건너뜁니다.

### 필요할 때만 세벌식 변환 끄기

**Fn+H**를 누르면 세벌식 모드와 기본 모드를 오갑니다. H는 Hangul로 기억하면 쉽습니다. 두벌식 사용자에게 키보드를 빌려주거나 컴퓨터에 이미 세벌식 390 자판이 설정돼 있을 때 유용합니다.

- 같은 연결에서 모드를 바꿔도 한영 상태는 유지됩니다. iPad에 한영 전환 키를 보내지 않습니다.
- 기본 모드에서는 Caps Lock과 Shift+Space가 원래대로 동작합니다. Caps Lock을 단독으로 누르면 키보드도 한영 상태를 갱신합니다. 언어 교정, 영어 전환 요청과 설정 변경은 세벌식 모드에서만 쓸 수 있습니다.
- 다시 Fn+H를 누르면 세벌식 변환이 켜집니다. 전원을 새로 켜거나 연결 대상을 바꾸면 세벌식 모드의 영어로 시작합니다.

### 자주 묻는 질문

**절전에서 깨어날 때마다 한영을 다시 맞춰야 하나요?**

재부팅 없이 같은 기기에 다시 연결되거나 절전에서 깨어나면 이전 모드와 언어를 유지합니다. 연결 시 영어 전환 요청도 반복하지 않습니다.

**세벌식 최종도 지원하나요?**

현재는 Mac의 세벌식 390 기본 타법을 기준으로 구현했습니다. 세벌식 최종, 역순 모아치기, 단독 자모 입력은 지원 범위에 포함되지 않습니다.

**한영 전환 직후 자음과 모음이 따로 나와요.**

시험한 iPad에서는 손쉬운 사용의 **전체 키보드 접근**을 끄자 증상이 사라졌습니다. 이 기능이 필요한 분은 사용에 지장이 없는 범위에서만 확인하세요.

**Fn 단축키가 작동하지 않아요.**

Keychron Launcher에서 같은 키에 직접 지정한 기능이 우선합니다. 충돌하는 조합만 사용할 수 없으므로 해당 키 배정을 확인하세요.

**원래 펌웨어로 돌아갈 수 있나요?**

실물에서 펌웨어 변경용 드라이브 `NRF52BOOT`의 `CURRENT.UF2` 파일을 수동으로 백업할 수 있었습니다. 관리자에서 만든 백업으로 실물 복원을 마칠 수 있는지는 아직 확인하지 못했습니다.

### 알려진 문제와 호환성

iPadOS 26.7.3에서 [11번째 설치본 `ea6c362`](https://github.com/GuruJung/b1pro-sebeolsik-firmware/commit/ea6c362f39e94113e0f5bc06ab2c25bf4630365c)을 시험했습니다. 메모와 Pages에서 한영 전환 후 이어 쓰기가 가능했고, 메모에서 한글 입력 후 Fn+Esc를 약 10회 반복했을 때 `UIKeyInputEscape`가 삽입되지 않았습니다.

- **RootShell**에서는 간헐적으로 커서가 앞줄로 이동하고 영어로 전환되지 않았습니다.
- **메모**에서는 한글을 쓰자마자 Tab을 누르고 다음 글자를 치면 탭이 사라지고 앞 글자가 중복될 수 있습니다. 기본 모드의 두벌식에서도 재현됐습니다. Space로 글자를 확정하고 공백이 생긴 것을 확인한 뒤 Backspace로 공백만 지우고 Tab을 누르면 피할 수 있었습니다. Pages에서는 바로 Tab을 눌러도 정상이었습니다.

자세한 내용은 [시험 조건과 관찰 기록](docs/testing.md#install-11)을 참고하세요.

## 개발자 가이드

### 수정할 코드 찾기

먼저 [현재 제품 명세](docs/dev-plans/current-spec.md)와 [구조 및 제약 사항](docs/architecture.md)을 확인하세요.

| 작업 | 시작할 곳 |
|---|---|
| 세벌식 390 조합 및 두벌식 키 변환 | [변환 코어](core/src/sebeol.c) |
| 키 입력 처리, 단축키, 연결별 상태, 설정 표시등 | [ZMK 어댑터](firmware/zmk/adapter.c) · [표시등 제어](firmware/zmk/feedback.inc) |
| 펌웨어 관리자 화면, 작업 순서, USB 장치 확인 | [화면](desktop/ui) · [작업 제어](desktop/app/controller.py) · [장치 처리](desktop/devices) |
| 펌웨어 파일, 기기 사양, 서명 검사 | [패키지 처리](b1fw) · [패키지 형식과 서명 절차](docs/firmware-package.md) |
| 빌드와 검증 | [스크립트](scripts) · [자동 테스트](tests) · [입력 실험 도구](tools) |

### 소스 받기와 기본 검사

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

### 펌웨어 빌드

Apple Silicon Mac에서 [개발 환경 준비](docs/setup.md)를 마친 뒤 실행합니다. 별도 체크아웃을 사용한다면 해당 경로에 맞게 `.local` 의존성과 가상 머신의 공유 폴더를 준비하세요.

```bash
bash scripts/build-firmware.sh sebeolsik390
bash scripts/build-firmware.sh baseline
```

| 파일 | 용도 |
|---|---|
| `build/b1pro-071a-sebeolsik390.uf2` | 세벌식 펌웨어 이미지 |
| `build/b1pro-071a-sebeolsik390.manifest.json` | 대상 기기, 주소 범위, 크기, SHA-256, 소스 커밋 등 빌드 정보 |
| `build/b1pro-071a-sebeolsik390.b1fw` | 이미지와 명세를 묶은 관리자용 패키지 |
| `build/b1pro-071a-baseline.uf2` | 공개 소스를 다시 빌드한 비교용 이미지 |
| `.local/recovery/stock-071a.uf2` | 환경 준비 단계에서 받은 제조사 복구 이미지 |

서명 키 없이 만든 `.b1fw`는 개발용이며 관리자는 설치를 거부합니다. 배포용은 [Ed25519 서명 절차](docs/firmware-package.md)에 따라 준비합니다. 개인키는 저장소 밖에 보관하세요. 빌드 산출물을 USB 드라이브에 직접 복사하지 마세요.

### 펌웨어 관리자 실행과 패키징

Python 3.12와 PySide6를 사용합니다. 아래 명령에서 `desktop/main.py`로 화면을 확인한 뒤 창을 닫으면 패키징을 진행할 수 있습니다.

**macOS**에서는 Apple Silicon과 Intel 각각에 맞는 Python을 사용합니다.

```bash
python3.12 -m venv .local/gui
source .local/gui/bin/activate
python3 -m pip install --only-binary=:all: -r desktop/requirements.txt
python3 desktop/main.py
bash scripts/build-firmware-gui.sh --selftest
```

**Windows x64**에서는 PowerShell에서 실행합니다.

```powershell
$env:PYTHONUTF8 = "1"
py -3.12 -m venv .local\gui
$env:Path = "$PWD\.local\gui\Scripts;$env:Path"
python -m pip install --only-binary=:all: -r desktop/requirements.txt
python desktop/main.py
.\scripts\build-firmware-gui.ps1 -SelfTest
```

Mac용 DMG는 `build/desktop/darwin-arm64/` 또는 `build/desktop/darwin-x86_64/`에, Windows용 ZIP은 `build/desktop/win32-amd64/`에 생성됩니다. [앱 빌드 및 배포 준비](docs/desktop-build.md)에서 서명, 공증과 실기 검사 항목을 확인하세요.

### 변경 사항 검증

**관리자**를 수정했다면 위 가상 환경에서 단위 검사와 모의 백업·설치·복원 검사를 실행합니다. Windows에서는 `python3` 대신 `python`을 사용합니다.

```bash
python3 -m unittest discover -s tests/firmware_gui -v
python3 scripts/test-firmware-gui.py --smoke
```

**펌웨어**를 수정했다면 준비된 Mac에서 [검사 절차와 실기 시험표](docs/testing.md)를 읽고 입력 비교 도구, 가상 iPad 검사와 전체 평가를 실행합니다.

```bash
bash scripts/build-mac.sh --run
bash scripts/test-ipad-simulator.sh
bash scripts/eval.sh
```

- Mac 비교 도구에서 **새 기록 시작**을 누르고 `mfskgw`를 입력하면 참조와 결과가 모두 ‘한글’이어야 합니다. 이 창에서만 키 위치와 시각을 기록하고 포커스를 잃으면 중단합니다. JSON으로 저장해 다시 비교할 수 있습니다. 개인정보나 비밀번호를 입력하지 마세요.
- 전체 평가 결과는 `build/evaluation/results.json`과 `build/evaluation/summary.md`에서 확인합니다. 시스템 한영 전환은 [가상 iPad 입력기 실험](docs/ime-experiments.md)을 참고하세요. 기본 검사는 자동으로 키를 보내지 않습니다.
- 자동 검사 결과와 실물 키보드의 무선 전송, 설치·복원, iPad 앱별 입력 결과를 구분해 기록하세요. 클라우드 검사에서 실제 USB 장치를 사용하지 마세요. 부트로더 진입, 펌웨어 기록, 초기화와 페어링 삭제는 별도 승인을 받은 뒤에만 진행하세요.

### GitHub Actions에서 시험판 보관하기

[Checks](https://github.com/GuruJung/b1pro-sebeolsik-firmware/actions/workflows/checks.yml)는 `main`에 푸시하거나 PR을 열면 Linux, macOS 두 아키텍처, Windows에서 검사합니다. 일반 실행에서는 설치 파일을 보관하지 않습니다.

공개 보관 승인을 받은 경우 **Run workflow**에서 `main`을 선택하고 시험판 보관 옵션(`keep_desktop`)을 켜세요. 성공한 빌드의 **Artifacts**에서 Mac용 DMG 두 종류와 Windows x64용 ZIP을 30일간 받을 수 있습니다. 실행 요약에서 커밋과 SHA-256을 확인하세요. 펌웨어와 개인 백업은 포함되지 않으며 GitHub Release는 자동으로 생성되지 않습니다.

### 입력 처리 시 주의할 점

- 키보드는 표준 HID(사람이 사용하는 입력 장치의 통신 규격)로 키 입력을 보냅니다. 세벌식 모드의 Caps Lock과 Shift+Space는 모두 Shift 없이 Caps Lock을 한 번 눌렀다 뗀 것으로 전달합니다.
- 영어 동기화에 쓰는 `LANG2`는 iPad에 영어 입력을 요청하는 키 신호입니다. 수동 동기화 순서는 **대기 문자 확정 → LANG2 누름·해제 → 50ms → 왼쪽 Ctrl 누름 → 30ms → Ctrl 해제 → 50ms → Esc 누름·해제**입니다. 시간은 직전 전송이 끝난 시점부터의 최소 간격입니다. 연결 시 자동 요청은 대기 후 LANG2만 보냅니다.
- Cmd·Ctrl·Alt 조합, 기존 Fn 키 배정과 Launcher 사용자 설정을 우선합니다. 다른 키를 먼저 누른 상태의 Esc는 기존 조합으로 전달합니다. 전송 오류로 기본 모드에 복귀할 때는 펌웨어가 누른 키를 해제합니다. 연결 대상이 바뀌면 이전 대상의 대기 입력을 새 기기에 보내지 않습니다.

### 공개 범위와 라이선스

자체 코드의 라이선스는 아직 정하지 않았습니다. [참고 설정의 MIT 고지](firmware/zmk/config/LICENSE.reference)는 해당 자료에 적용됩니다. 타사 코드와 바이너리의 배포 조건은 [펌웨어 의존성 설명](docs/setup.md)과 [관리자 타사 고지](desktop/packaging/THIRD-PARTY-NOTICES.txt)를 확인하세요. 공개 커밋, 로그와 이슈에는 개인 키맵, 입력 기록, 장치 백업, 페어링 정보나 인증 정보를 남기지 마세요.
