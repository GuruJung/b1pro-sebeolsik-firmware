# iPad에서 쓰는 B1 Pro 세벌식 390

[![기본 검사](https://github.com/GuruJung/b1pro-sebeolsik-firmware/actions/workflows/checks.yml/badge.svg)](https://github.com/GuruJung/b1pro-sebeolsik-firmware/actions/workflows/checks.yml)

Keychron B1 Pro에 이 펌웨어를 설치하면 iPad에서 익숙한 **세벌식 390**으로 한글을 쓸 수 있습니다. iPad에는 별도 앱이 필요 없습니다. 평소처럼 **Caps Lock**이나 **Shift+Space**로 한영을 전환하세요.

**Keychron B1 Pro ANSI `3434:071A` 전용 비공식 프로젝트입니다.** [GitHub Releases](https://github.com/GuruJung/b1pro-sebeolsik-firmware/releases)에 정식 `v1.0.0`과 첨부 파일 다섯 개가 모두 있을 때만 [설치 파일을 받으세요](#설치-파일-받기). 소스의 버전만으로 공개 여부를 판단하지 마세요.

Mac용 관리자는 Developer ID 서명·공증이 없고 Windows용도 Authenticode 서명이 없습니다. 첫 실행이 차단될 수 있습니다. **설치·복원 중 코드 8이 나오면 다시 기록하지 마세요.** [확인한 범위와 한계](docs/release-checks.md) · [복구 안내](docs/recovery.md)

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

### 어떤 펌웨어를 선택하나요?

두 판 모두 세벌식 390 변환과 한영 전환 방법이 같습니다. **1.0.0 설치 파일은 배포판 한 종류**입니다. 기존판을 사용 중이라면 설치 전 백업을 보관해야 돌아갈 수 있습니다.

| 판 | 키맵과 기능 |
|---|---|
| 기존판 | Keychron Launcher와 저장한 키맵·매크로를 사용합니다. 직접 지정한 키가 우선합니다. |
| 배포판(standalone) | Launcher 연결 없이 기본 배열로 동작합니다. 키로 포인터를 움직이거나 클릭·스크롤할 수 없습니다. 연결한 기기에 마우스가 표시될 수 있습니다. |

**배포판에서 공장 초기화를 해도 Launcher 키맵과 매크로가 남습니다.** 기존판으로 돌아가면 이전 배정이 다시 작동할 수 있습니다. 배포판 초기화로 개인 설정을 지웠다고 판단하지 마세요. 두 판은 아래의 Esc 역할과 연결 시 영어 요청 설정을 공유합니다. 어느 판에서든 초기화를 완료하면 두 설정이 꺼집니다.

배포판의 **Fn+X+L**은 기능키 열을 바꿉니다. Fn을 누른 상태에서 X와 L을 0.5초 안에 누르고 세 키를 3초간 유지하세요. Mac과 Win에 따로 저장됩니다. Win 위치에서 **Fn+Win**을 3초간 눌러 바꾼 Win 키 잠금도 재부팅 뒤 유지됩니다. 변경 시 배터리 표시등이 초록 두 번(켜짐), 빨강 두 번(꺼짐), 파랑 세 번(저장 실패) 깜박입니다. 배포판 초기화 시 두 배열은 기본값으로 돌아가고 잠금이 풀립니다.

### 설치 파일 받기

[프로젝트 릴리스](https://github.com/GuruJung/b1pro-sebeolsik-firmware/releases)에서 `v1.0.0`의 **관리자 ZIP 한 개**, **공통 펌웨어 ZIP**, **SHA256SUMS**를 받으세요. GitHub의 Source code 압축 파일은 설치에 쓰지 않습니다.

| 컴퓨터 | 관리자 ZIP |
|---|---|
| macOS 13 이상 · Apple Silicon | `b1fw-1.0.0-macos-arm64.zip` |
| macOS 13 이상 · Intel | `b1fw-1.0.0-macos-amd64.zip` |
| Windows 10·11 x64 | `b1fw-1.0.0-windows-amd64.zip` |

공통 펌웨어는 `b1pro-sebeolsik390-1.0.0.zip`입니다. **압축을 풀기 전에** 두 ZIP의 SHA-256을 각각 `SHA256SUMS`에서 같은 이름의 줄과 대조하세요. 다운로드한 폴더에서 아래 명령을 실행합니다. 대소문자는 구분하지 않습니다.

- Mac 터미널에서 `shasum -a 256 b1*.zip`
- Windows PowerShell에서 `Get-FileHash -Algorithm SHA256 .\b1*.zip | Format-List Path,Hash`

출처가 의심스럽거나 해시가 다르면 중단하세요. 해시가 맞아도 배포자의 신원은 따로 확인해야 합니다. ZIP을 각각 한 번만 풀고 양쪽 고지를 보관하세요. `b1pro-071a-standalone.b1fw`는 **풀거나 수정하지 말고** 관리자 옆에 놓으세요.

### Mac에서 처음 실행하기

인터넷에서 받은 `b1fw`를 처음 열 때 macOS가 개발자나 악성 소프트웨어 여부를 확인할 수 없다는 경고를 표시할 수 있습니다. **ad hoc 서명**은 개발자의 신원을 증명하지 않습니다. 관리자가 펌웨어 파일(`.b1fw`)에 적용하는 Ed25519 서명 검사와 macOS의 실행 파일(`b1fw`) 검사는 별개입니다.

1. **다운로드 확인** — [두 ZIP의 해시](#설치-파일-받기)를 확인하세요. Apple Silicon과 Intel은 **이 Mac에 관하여**에서 구분할 수 있습니다.
2. **첫 실행** — 출처와 파일을 확인한 뒤 압축을 풀고 Finder에서 `b1fw`를 이중 클릭하세요. 터미널에서 한국어 메뉴가 열리면 별도 조치가 필요 없습니다.
3. **개발자 또는 공증 확인 문제로 차단된 경우** — 출처를 신뢰하고 실행하기로 결정했다면 **시스템 설정 → 개인정보 보호 및 보안 → 보안**에서 `b1fw`에 대한 **그래도 열기**를 선택하세요. [Apple 안내](https://support.apple.com/ko-kr/guide/mac-help/mh40616/mac)에 따르면 이 버튼은 실행을 시도한 뒤 약 1시간 동안 표시됩니다. 관리 대상 Mac에서는 조직의 정책을 따르세요.

**출처를 확인할 수 없거나 해시가 다르면 실행하지 마세요.** 파일 손상, 악성 소프트웨어 감지, 컴퓨터 손상 위험 경고가 나와도 중단하세요. Gatekeeper를 끄거나 격리 속성을 삭제하지 마세요. [Apple의 경고 유형별 설명](https://support.apple.com/ko-kr/102445)

직접 빌드하려면 [Mac에서 관리자만 빌드하는 방법](docs/desktop-build.md#mac에서-관리자만-직접-빌드하기)을 참고하세요.

### Windows에서 처음 실행하기

Authenticode 서명이 없어 [Microsoft Defender SmartScreen](https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation)이 경고하거나 실행을 제한할 수 있습니다. [공식 출처와 해시](#설치-파일-받기)를 확인한 뒤 압축을 푼 `b1fw.exe`를 실행하세요. 보호 기능을 끄지 마세요. 손상·악성 코드 경고가 뜨거나 조직 정책이 차단하면 중단하세요.

### 펌웨어 설치와 백업

[실물 시험](docs/release-checks.md)에서 Apple Silicon Mac과 Parallels의 Windows 11 ARM으로 시험 서명본을 설치하고 기존판을 복원했습니다. 두 환경 모두 설치·복원에서 동기화가 불확실해 **코드 8**이 나왔고 별도 읽기로 코드를 대조했습니다. 최종 서명 파일과 관리자 ZIP으로 실물 기록을 반복하지 않았습니다. 실제 Windows x64 PC, 별도 컴퓨터에서의 다운로드 후 첫 실행, 최소 지원 OS 일반 계정, 2.4GHz 동글과 2시간 자동 절전은 미검증입니다.

1. [제조사 복구 절차](https://www.keychron.com/blogs/archived/how-to-use-the-launcher-web-app-or-manually-flash-firmware-for-your-b-pro-series-keyboard)를 확인하고 키맵을 별도로 보관하세요. 키맵과 Bluetooth 페어링은 코드 백업에 포함되지 않으며 업데이트 중 사라질 수 있습니다.
2. 관리자 1.0.0의 **4. 펌웨어 파일 검사**에서 `3434:071A`, 배포자 서명 확인, 파일 버전 `1.0.0`, 세벌식 390 배포판과 Launcher 미지원을 확인하세요. 표시되는 버전은 선택한 파일의 버전입니다.
3. 키보드 한 대만 **Win·Cable**로 연결하고 **5. 키보드 정보 확인**에서 USB ID를 확인하세요. **2. 세벌식 펌웨어 설치**를 선택하세요. 안내에 따라 Fn과 빼기(-) 키를 3초씩 두 차례 누릅니다. 첫 진입은 읽기 전용이며 자동 백업에 실패하면 기록할 수 없습니다. 일반 모드에 돌아와 파일과 대상을 확인하고 직접 승인한 뒤 두 번째 진입에서만 기록합니다. **기록 중에는 케이블을 뽑지 마세요.**
4. 홈 폴더의 `B1Pro-Backups` 또는 지정한 폴더에서 설치 전 백업을 찾아 안전하게 보관하세요. **코드 8이면 다시 기록하지 말고 [복구 안내](docs/recovery.md)를 따르세요.** USB 재연결과 실제 입력을 각각 확인하세요.
5. 돌아갈 때는 **3. 백업한 펌웨어 복원**에서 본인이 만든 해당 기기의 백업을 선택하세요. 복원도 두 번 진입하고 직접 승인합니다. 복원 전에는 자동 백업이 없으므로 현재 상태가 필요하면 먼저 **1. 현재 펌웨어 백업**을 사용하세요.

[관리자 실행 및 사용 방법](docs/firmware-manager.md) · [연결 오류 및 복구 안내](docs/recovery.md)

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

**MacBook과 iPad 사이에서 Bluetooth 연결을 어떻게 바꾸나요?**

USB 케이블을 빼고 Bluetooth 모드에서 **Fn과 연결할 기기의 번호(1·2·3)를 짧게** 누르세요. [Keychron B1 Pro 단축키 안내](https://www.keychron.com/blogs/news/b1-pro-key-combinations)에 따르면 3초간 누르면 새 페어링을 시작합니다.

다른 기기로 전환하면 키보드는 세벌식 영어로 시작합니다. iPad의 언어 표시는 한국어로 남을 수 있습니다. 이때 `kf`가 ‘ㅏㄹ’로 나오면 **Fn+Caps Lock을 한 번** 누르세요. [두 프로필 왕복 시험](docs/release-checks.md#bluetooth-두-프로필-왕복-실물-검사)에서 이 방법으로 한글 입력을 확인했습니다.

**절전에서 깨어날 때마다 한영을 다시 맞춰야 하나요?**

같은 iPad에 연결된 채 45초 이상 쉬었다가 입력했을 때는 세벌식 한글이 유지됐습니다. 키보드가 재부팅되면 세벌식 영어로 시작합니다.

배터리 사용 중 Bluetooth 연결을 끊고 키를 눌러 재연결하면 iPad는 한국어인데 키보드는 영어로 동작할 수 있습니다. 세벌식 모드에서 `kf`가 ‘ㅏㄹ’로 나오면 **Fn+Caps Lock을 한 번** 누르고 다시 `kf`를 입력해 보세요. ‘가’가 나오면 맞춰진 것입니다. 이 단축키는 키보드의 내부 언어만 바꿉니다. 기본 모드(Native)에서는 먼저 Fn+H로 세벌식 모드로 돌아오세요. [실물 시험 결과](docs/release-checks.md#복원-후-유선-및-무선-입력-검사)에서 연결 조건별 차이를 확인할 수 있습니다.

**MacBook에 USB 케이블을 꽂은 상태에서 Bluetooth가 끊기나요?**

시험한 071A 한 대에서 MacBook과 USB 데이터 케이블로 연결한 채 iPad Bluetooth를 다시 연결할 때 가끔 연결과 끊김이 반복됐습니다. 잠시 기다린 뒤 다시 연결하면 정상 동작한 경우가 있습니다. 전원 전용 충전기에서는 시험하지 않았습니다. 일반 입력 중에는 Bluetooth 스위치를 유지하고 USB 케이블을 뺀 상태에서도 확인할 수 있습니다. 펌웨어 기록 중에는 케이블을 분리하지 마세요.

**세벌식 최종도 지원하나요?**

현재는 Mac의 세벌식 390 기본 타법을 기준으로 구현했습니다. 세벌식 최종, 역순 모아치기, 단독 자모 입력은 지원 범위에 포함되지 않습니다.

**한영 전환 직후 자음과 모음이 따로 나와요.**

시험한 iPad에서는 손쉬운 사용의 **전체 키보드 접근**을 끄자 증상이 사라졌습니다. 이 기능이 필요한 분은 사용에 지장이 없는 범위에서만 확인하세요.

**Fn 단축키가 작동하지 않아요.**

기존판에서는 Keychron Launcher에서 같은 키에 직접 지정한 기능이 우선합니다. 충돌하는 조합만 사용할 수 없으므로 해당 키 배정을 확인하세요.

**원래 펌웨어로 돌아갈 수 있나요?**

시험한 071A에서 `CURRENT.UF2`의 코드 영역을 백업하고 파일을 다시 읽어 검증했습니다. 백업은 그 시점에 설치된 펌웨어를 담습니다. 이미 세벌식을 쓰고 있다면 이때 만든 백업에는 세벌식 펌웨어가 들어 있습니다. 같은 Mac에서 복원 후 전체 코드 864,256바이트가 원본 백업과 일치했습니다. 키맵과 페어링은 복원 범위에 포함되지 않습니다.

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
| 배포판 소스 생성과 전용 설정, 의존성 검사 | [배포판](firmware/standalone) · [의존성 목록](firmware/dependencies.json) · [감사 도구](scripts/firmware_audit.py) |
| 펌웨어 관리자 CLI, 작업 순서, USB 장치 확인 | [명령어](internal/cli) · [메뉴](internal/menu) · [작업 제어](internal/manager) · [장치 처리](internal/device) |
| 펌웨어 파일, 기기 사양, 서명 검사 | [Go 검증기](internal/packagefile) · [UF2 처리](internal/firmware) · [Python 빌드 도구](b1fw) · [패키지 형식과 서명 절차](docs/firmware-package.md) |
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
unset B1FW_SIGNING_KEY
bash scripts/build-firmware.sh sebeolsik390
bash scripts/build-firmware.sh standalone
bash scripts/build-firmware.sh baseline
```

| 파일 | 용도 |
|---|---|
| `build/b1pro-071a-sebeolsik390.uf2` | 세벌식 펌웨어 이미지 |
| `build/b1pro-071a-sebeolsik390.manifest.json` | 대상 기기, 주소 범위, 크기, SHA-256, 소스 커밋 등 빌드 정보 |
| `build/b1pro-071a-sebeolsik390.b1fw` | 이미지와 명세를 묶은 관리자용 패키지 |
| `build/b1pro-071a-standalone` 뒤에 `.uf2`, `.manifest.json`, `.b1fw` | Launcher 없는 배포판의 이미지, 명세, 개발용 패키지 |
| `build/standalone/review.json` | 빌드별 의존성 검사와 공개 보류 사유 |
| `build/b1pro-071a-baseline.uf2` | 공개 소스를 다시 빌드한 비교용 이미지 |
| `.local/recovery/stock-071a.uf2` | 환경 준비 단계에서 받은 제조사 복구 이미지 |

서명 키 없이 만든 `.b1fw`는 개발용이며 관리자는 설치를 거부합니다. 배포용은 [Ed25519 서명 절차](docs/firmware-package.md)에 따라 준비합니다. 개인키는 저장소 밖에 보관하세요. 빌드 산출물을 USB 드라이브에 직접 복사하지 마세요.

### 펌웨어 관리자 실행과 패키징

Go 1.27.5로 저장소 루트에서 실행합니다. `--selftest`는 합성 데이터와 모의 장치로 설치와 복원을 확인합니다.

```bash
go run ./cmd/b1fw help
go run ./cmd/b1fw --selftest
go vet ./...
go test -count=1 ./...
```

[CLI 빌드 및 배포 준비](docs/desktop-build.md)에 따라 개발용 Python 환경을 준비한 뒤 기존 Python 도구와의 양방향 패키지 호환성을 검사하고 ZIP을 만듭니다.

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

Mac용 관리자는 [미공증 ZIP 배포 절차](docs/desktop-build.md#mac용-미공증-zip-배포)에 따라 준비합니다. 펌웨어는 ZIP에 포함하지 않습니다. 릴리스에 빌드한 커밋, 아키텍처별 SHA-256, 서명·공증 상태와 첫 실행 안내를 함께 표시하세요.

### 펌웨어 변경 사항 검증

**펌웨어**를 수정했다면 준비된 Mac에서 [검사 절차와 실기 시험표](docs/testing.md)를 읽고 입력 비교 도구, 가상 iPad 검사와 전체 평가를 실행합니다.

```bash
bash scripts/build-mac.sh --run
bash scripts/test-ipad-simulator.sh
bash scripts/eval.sh
```

- Mac 비교 도구에서 **새 기록 시작**을 누르고 `mfskgw`를 입력하면 참조와 결과가 모두 ‘한글’이어야 합니다. 이 창에서만 키 위치와 시각을 기록하고 포커스를 잃으면 중단합니다. JSON으로 저장해 다시 비교할 수 있습니다. 개인정보나 비밀번호를 입력하지 마세요.
- 전체 평가 결과는 `build/evaluation/results.json`과 `build/evaluation/summary.md`에서 확인합니다. 시스템 한영 전환은 [가상 iPad 입력기 실험](docs/ime-experiments.md)을 참고하세요. 기본 검사는 자동으로 키를 보내지 않습니다.
- 자동 검사 결과와 실물 키보드의 무선 전송, 설치·복원, iPad 앱별 입력 결과를 구분해 기록하세요. 클라우드 검사에서 실제 USB 장치를 사용하지 마세요. 부트로더 진입, 펌웨어 기록, 초기화와 페어링 삭제는 별도 승인을 받은 뒤에만 진행하세요.

### GitHub Actions 검사와 배포 준비

[Checks](https://github.com/GuruJung/b1pro-sebeolsik-firmware/actions/workflows/checks.yml)는 `main`에 푸시하거나 PR을 열면 Linux, macOS 두 아키텍처, Windows에서 검사합니다. 일반 실행에서는 설치 파일을 보관하지 않습니다.

정식 `v1.0.0`에는 `keep_cli`를 사용하지 않습니다. [배포 절차](docs/desktop-build.md#정식-배포-전에-확인할-사항)에서 검증한 커밋으로 관리자 ZIP만 비공개 초안에 올립니다. [펌웨어 재배포 검토](docs/firmware-redistribution.md)와 실물 근거 대조를 통과한 경우에만 서명된 펌웨어 ZIP과 해시 목록을 별도로 추가합니다.

### 입력 처리 시 주의할 점

- 키보드는 표준 HID(사람이 사용하는 입력 장치의 통신 규격)로 키 입력을 보냅니다. 세벌식 모드의 Caps Lock과 Shift+Space는 모두 Shift 없이 Caps Lock을 한 번 눌렀다 뗀 것으로 전달합니다.
- 영어 동기화에 쓰는 `LANG2`는 iPad에 영어 입력을 요청하는 키 신호입니다. 수동 동기화 순서는 **대기 문자 확정 → LANG2 누름·해제 → 50ms → 왼쪽 Ctrl 누름 → 30ms → Ctrl 해제 → 50ms → Esc 누름·해제**입니다. 시간은 직전 전송이 끝난 시점부터의 최소 간격입니다. 연결 시 자동 요청은 대기 후 LANG2만 보냅니다.
- Cmd·Ctrl·Alt 조합, 기존 Fn 키 배정과 기존판의 Launcher 사용자 설정을 우선합니다. 다른 키를 먼저 누른 상태의 Esc는 기존 조합으로 전달합니다. 전송 오류로 기본 모드에 복귀할 때는 펌웨어가 누른 키를 해제합니다. 연결 대상이 바뀌면 이전 대상의 대기 입력을 새 기기에 보내지 않습니다.

### 공개 범위와 라이선스

권리를 보유한 자체 작성 부분에는 [MIT License](LICENSE)를 적용합니다. 범위는 `core/`, `firmware/`, `cmd/b1fw/`, `internal/`, `b1fw/`와 관련 빌드·패키지·검증 코드입니다. 외부 자료와 생성된 타사 코드, 결합한 이미지 전체에는 일괄 적용되지 않습니다. [참고 설정의 MIT 고지](firmware/zmk/config/LICENSE.reference)는 해당 자료에 적용됩니다. 타사 코드와 바이너리의 배포 조건은 [펌웨어 재배포 검토](docs/firmware-redistribution.md)와 [CLI 배포 문서](docs/desktop-build.md) 및 ZIP의 `THIRD-PARTY-NOTICES.txt`를 확인하세요. 공개 커밋, 로그와 이슈에는 개인 키맵, 입력 기록, 장치 백업, 페어링 정보나 인증 정보를 남기지 마세요.
