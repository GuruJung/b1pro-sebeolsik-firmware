# iPad에서 쓰는 B1 Pro 세벌식 390

Keychron B1 Pro에 이 펌웨어를 설치하면 iPad에서 익숙한 **세벌식 390**으로 한글을 쓸 수 있습니다. iPad에 별도 앱을 설치할 필요가 없습니다.

평소처럼 **Caps Lock**이나 **Shift+Space**로 한영을 바꾸세요.

[내 키보드 확인](#내-키보드도-사용할-수-있나요) · [설치 파일과 설치 방법](https://github.com/GuruJung/b1pro-sebeolsik-firmware/releases/latest) · [처음 입력하기](#ipad-설정과-첫-입력) · [단축키](#자주-사용하는-단축키) · [개발자 가이드](#개발자-가이드)

## 사용자 가이드

### 어떻게 작동하나요?

세벌식 390으로 **한글**을 칠 때는 영문 자판에서 `mfskgw` 자리를 누릅니다. B1 Pro가 이 입력을 두벌식 키 순서로 바꿔 보내면 iPad가 글자를 조합합니다.

그래서 손은 세벌식으로 움직여도 **iPad의 한국어 자판은 두벌식**으로 설정합니다.

### 내 키보드도 사용할 수 있나요?

저는 2026년 12월에 한국 온라인 쇼핑몰에서 Keychron B1 Pro를 구입했습니다. 제가 이 펌웨어를 설치해 사용한 모델은 **B1 Pro ANSI n-version**입니다.

같은 B1 Pro라도 사양이 다를 수 있습니다. 키보드를 **Cable**로 맞추고 데이터 전송이 가능한 USB 케이블로 컴퓨터에 연결하세요.

- **Mac**에서는 시스템 정보 → USB → Keychron B1 Pro에서 공급업체 ID `0x3434`와 제품 ID `0x071a`를 확인하세요.
- **Windows**에서는 장치 관리자 → 해당 USB 장치의 속성 → 자세히 → 하드웨어 ID에서 `VID_3434&PID_071A`를 확인하세요.

**공개된 펌웨어는 USB ID가 `3434:071A`인 Keychron B1 Pro ANSI n-version에만 설치하세요.** ID가 다르거나 확인되지 않으면 설치하지 마세요.

다른 프로그래머블 키보드를 쓰시나요? [Zephyr 기반의 ZMK](https://zmk.dev/docs)를 지원하는 키보드라면 이 프로젝트의 세벌식 변환 코드를 활용해 보세요. 키보드에 맞게 소스와 설정을 수정하면 직접 펌웨어를 빌드해 볼 수 있습니다. 이 페이지에서 제공하는 설치 파일은 위에서 확인한 B1 Pro 전용입니다. 다른 기종에서의 동작은 보장하지 않습니다.

### 설치 전에 알아둘 점

Keychron과 별개로 개발한 비공식 펌웨어입니다. iPadOS 26을 대상으로 Bluetooth, USB, 2.4GHz 연결을 지원하도록 설계했습니다.

공개된 세벌식 펌웨어는 키보드의 기본 배열을 사용합니다. Keychron Launcher에서 지정한 키와 매크로는 작동하지 않고, 키로 마우스를 움직이거나 클릭·스크롤하는 기능도 지원하지 않습니다. 연결한 기기에 마우스가 표시될 수 있습니다.

이 펌웨어에서 공장 초기화를 해도 Launcher에 저장한 설정은 남습니다. 나중에 Launcher를 지원하는 펌웨어로 돌아가면 예전 키 배정이 다시 적용될 수 있습니다.

세벌식과 Launcher를 함께 쓰려면 [개발자 가이드의 펌웨어 빌드](#펌웨어-빌드)를 참고하세요.

### 설치 파일 받기

[**설치 파일과 설치 방법 보기**](https://github.com/GuruJung/b1pro-sebeolsik-firmware/releases/latest)

위 페이지에서 Mac이나 Windows 컴퓨터에 맞는 **펌웨어 관리자**와 **세벌식 펌웨어**를 받으세요. 안내에 따라 두 ZIP의 SHA-256을 `SHA256SUMS`와 대조한 뒤 설치하세요. 출처가 불확실하거나 해시가 다르면 중단하세요.

설치 전에 관리자가 현재 펌웨어를 자동으로 백업합니다. 나중에 설치 직전의 펌웨어로 돌아갈 때 필요하니 백업 파일을 잘 보관하세요.

[첫 실행 경고와 설치·복원 도움말](#설치와-복원에-도움이-필요할-때)

### iPad 설정과 첫 입력

1. B1 Pro를 iPad에 연결하고 **설정 → 일반 → 키보드 → 하드웨어 키보드**를 여세요.
2. 영어는 **U.S.**, 한국어는 **두벌식**으로 설정하고 Caps Lock으로 언어를 바꾸는 옵션을 켜세요.
3. 키보드 전원을 새로 켜고 iPad의 입력 언어를 영어로 맞추세요.
4. 메모 앱에서 **Caps Lock**을 한 번 누르고 `kf`를 입력해 보세요. **가**가 나오면 준비가 끝났습니다.

조금 더 쳐 볼까요?

| 누르는 키 | 화면에 나오는 글자 |
|---|---|
| `kf` | 가 |
| `kfxkf` | 각가 |
| `kfkkf` | 가까 |
| `mfskgw` | 한글 |
| `mfxk4` | 학교 |

### 자주 사용하는 단축키

세벌식 모드의 기본 설정입니다. 한영을 바꿀 때는 첫 두 가지 중 손에 익은 것을 쓰세요.

| 단축키 | 하는 일 |
|---|---|
| **Caps Lock** | 영어와 한글을 오갑니다. |
| **Shift+Space** | 왼쪽이나 오른쪽 Shift를 누른 채 Space를 눌러 한영을 바꿉니다. |
| **Fn+Caps Lock** | iPad의 입력 언어는 그대로 두고 키보드가 기억하는 언어만 바꿉니다. |
| **Fn+H** | 세벌식 변환을 잠시 끄거나 다시 켭니다. |
| **Fn+Esc** | 키보드를 영어로 바꾸고 iPad에도 영어 전환을 요청한 뒤 Esc를 한 번 보냅니다. |
| **Esc** | 입력 언어를 바꾸지 않고 Esc를 그대로 보냅니다. |

**한국어로 되어 있는데 `kf`가 ‘ㅏㄹ’로 나오나요?**

세벌식 모드에서 **Fn+Caps Lock**을 한 번 누르고 다시 `kf`를 쳐 보세요. **가**가 나오면 iPad와 키보드의 한영 상태가 맞춰진 겁니다.

**Fn+Esc로 영어를 요청할 때** 약 0.13초 동안 새로 누른 키는 입력되지 않습니다. 이때 누른 키는 완전히 놓았다가 다시 누르세요. iPad가 요청을 무시하거나 전환에 1초 넘게 걸릴 수도 있습니다. 앱에 따라 Ctrl 단독 동작이나 Esc에 연결된 창 닫기·취소도 실행될 수 있습니다.

#### 기능키와 Windows 키

**Fn+X+L로 기능키 바꾸기**

맨 윗줄 키를 그냥 눌렀을 때 F1~F12와 밝기·음량 조절 중 어느 쪽이 작동할지 바꿀 수 있습니다. 예를 들어 Mac에서 평소 **Fn+F2**로 쓰던 F2를 전환 후에는 **F2**만 눌러 쓸 수 있습니다.

Fn을 먼저 누른 채 X와 L을 0.5초 안에 함께 누르고, 세 키를 **3초간** 유지하세요. 같은 방법으로 원래대로 돌릴 수 있습니다. Mac과 Win 스위치 위치별로 따로 저장됩니다.

**Fn+Win으로 Windows 키 잠그기**

스위치를 **Win**에 놓고 **Fn+Win**을 **3초간** 누르면 Windows 키가 잠깁니다. 다시 3초간 누르면 잠금이 풀립니다.

두 설정은 전원을 꺼도 유지됩니다. 배터리 표시등이 **초록색으로 두 번** 깜박이면 켜짐, **빨간색으로 두 번** 깜박이면 꺼짐입니다. **파란색으로 세 번** 깜박이면 저장에 실패해 이전 설정이 유지됩니다. 공장 초기화하면 기능키는 기본 동작으로 돌아가고 Windows 키 잠금은 풀립니다.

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

각 설정은 전원을 꺼도 저장되며 USB, Bluetooth 1~3, 2.4GHz에 공통으로 적용됩니다. 공장 초기화하면 두 설정 모두 꺼집니다. 자동 영어 전환을 켜면 연결 준비 후 1초 동안 새로 누른 키는 입력되지 않으므로 놓았다가 다시 누르세요. 연결 준비가 끝나기 전에 입력을 시작하면 이번에는 전환 요청을 건너뜁니다.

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

### 필요할 때만 세벌식 변환 끄기

**Fn+H**를 누르면 세벌식 모드와 기본 모드를 오갑니다. H는 Hangul로 기억하면 쉽습니다. 두벌식 사용자에게 키보드를 빌려주거나 컴퓨터에 이미 세벌식 390 자판이 설정돼 있을 때 유용합니다.

- 같은 연결에서 모드를 바꿔도 한영 상태는 유지됩니다. iPad에 한영 전환 키를 보내지 않습니다.
- 기본 모드에서는 Caps Lock과 Shift+Space가 원래대로 동작합니다. Caps Lock을 단독으로 누르면 키보드도 한영 상태를 갱신합니다. 언어 교정, 영어 전환 요청과 Fn+E 설정 변경은 세벌식 모드에서만 쓸 수 있습니다.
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

### 알려진 문제와 호환성

세벌식 펌웨어 시험본으로 iPadOS 26.7.3의 메모와 Pages에서 한영 전환 후 이어 쓰기를 확인했습니다. 메모에서 한글 입력 후 Fn+Esc를 약 10회 반복했을 때 `UIKeyInputEscape`가 삽입되지 않았습니다.

- **RootShell**에서는 간헐적으로 커서가 앞줄로 이동하고 영어로 전환되지 않았습니다.
- **메모**에서는 한글을 쓰자마자 Tab을 누르고 다음 글자를 치면 탭이 사라지고 앞 글자가 중복될 수 있습니다. 기본 모드의 두벌식에서도 재현됐습니다. Space로 글자를 확정하고 공백이 생긴 것을 확인한 뒤 Backspace로 공백만 지우고 Tab을 누르면 피할 수 있었습니다. Pages에서는 바로 Tab을 눌러도 정상이었습니다.

자세한 내용은 [시험 조건과 관찰 기록](docs/testing.md#install-11)을 참고하세요.

---

## 설치와 복원에 도움이 필요할 때

### Mac에서 처음 실행하기

Mac용 관리자는 Developer ID 서명과 Apple 공증을 받지 않아 처음 실행할 때 차단될 수 있습니다. 먼저 [다운로드 페이지](https://github.com/GuruJung/b1pro-sebeolsik-firmware/releases/latest)에서 파일의 출처와 해시를 확인하세요. 개발자 확인 문제로 차단됐다면 [Mac에서 앱을 여는 방법](https://support.apple.com/ko-kr/guide/mac-help/mh40616/mac)을 참고하세요.

출처가 불확실하거나 해시가 다르거나 손상·악성 소프트웨어 경고가 뜨면 실행하지 마세요. Gatekeeper를 끄거나 격리 속성을 삭제하지 마세요. 관리 대상 Mac에서는 조직의 정책을 따르세요. [Apple의 경고 유형별 설명](https://support.apple.com/ko-kr/102445)

직접 빌드하려면 [Mac에서 관리자만 빌드하는 방법](docs/desktop-build.md#mac에서-관리자만-직접-빌드하기)을 참고하세요.

### Windows에서 처음 실행하기

Windows용 관리자는 Authenticode 서명이 없어 [Microsoft Defender SmartScreen](https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation) 경고가 나올 수 있습니다. [파일의 출처와 해시](#설치-파일-받기)를 먼저 확인하세요. 보호 기능을 끄지 마세요. 손상이나 악성 코드 경고가 나오거나 조직 정책으로 차단되면 실행을 중단하세요.

### 펌웨어 설치와 백업

1. [제조사 복구 절차](https://www.keychron.com/blogs/archived/how-to-use-the-launcher-web-app-or-manually-flash-firmware-for-your-b-pro-series-keyboard)를 확인하고 키맵을 별도로 보관하세요.
2. 관리자 1.0.0의 **4. 펌웨어 파일 검사**에서 `3434:071A`, 배포자 서명 확인, 파일 버전 `1.0.0`, 세벌식 390 배포판과 Launcher 미지원을 확인하세요. 표시되는 버전은 선택한 파일의 버전입니다.
3. 키보드 한 대만 **Win·Cable**로 연결하고 **5. 키보드 정보 확인**에서 USB ID를 확인하세요. **2. 세벌식 펌웨어 설치**를 선택하세요. 안내에 따라 Fn과 빼기(-) 키를 3초씩 두 차례 누릅니다. 첫 진입은 읽기 전용이며 자동 백업에 실패하면 기록할 수 없습니다. 일반 모드에 돌아와 파일과 대상을 확인하고 직접 승인한 뒤 두 번째 진입에서만 기록합니다. **기록 중에는 케이블을 뽑지 마세요.**
4. 홈 폴더의 `B1Pro-Backups` 또는 지정한 폴더에서 설치 전 백업을 찾아 안전하게 보관하세요. **[코드 8이 나오면 다시 기록하지 마세요.](#기록-결과를-확인할-수-없다고-나와요)** USB 재연결과 실제 입력을 각각 확인하세요.

### 원래 펌웨어로 돌아갈 수 있나요?

해당 키보드에서 본인이 만든 백업이 있다면 관리자에서 **3. 백업한 펌웨어 복원**을 선택하세요. 백업에는 파일을 만든 시점의 펌웨어가 들어 있습니다. 구입 당시 펌웨어로 돌아가려면 그 펌웨어를 쓰던 때의 백업이 필요합니다.

복원 전에는 자동 백업이 없습니다. 현재 펌웨어도 보관하려면 먼저 **1. 현재 펌웨어 백업**을 선택하세요. 복원할 때도 설치와 마찬가지로 펌웨어 변경 모드에 두 번 진입하고 직접 승인합니다. 자세한 순서는 [펌웨어 관리자 사용 방법](docs/firmware-manager.md)을 참고하세요.

### 기록 결과를 확인할 수 없다고 나와요

종료 코드 8은 펌웨어가 제대로 기록됐는지 관리자가 확인하지 못했다는 뜻입니다. **다시 기록하지 마세요.** 케이블을 연결한 채 프로그램이 끝날 때까지 기다린 다음 [복구 안내](docs/recovery.md)에 따라 연결과 입력을 확인하세요. USB 재연결만으로 기록 성공을 판단할 수 없습니다.

[실물 시험](docs/release-checks.md)에서 Apple Silicon Mac과 Parallels의 Windows 11 ARM으로 시험 서명본을 설치하고 시험 전 백업을 복원했습니다. 두 환경 모두 설치·복원에서 동기화가 불확실해 **코드 8**이 나왔고 별도 읽기로 코드를 대조했습니다. 최종 서명 파일과 관리자 ZIP으로 실물 기록을 반복하지 않았습니다. 실제 Windows x64 PC, 별도 컴퓨터에서의 다운로드 후 첫 실행, 최소 지원 OS 일반 계정, 2.4GHz 동글과 2시간 자동 절전은 미검증입니다.

---

## 개발자 가이드

[![기본 검사](https://github.com/GuruJung/b1pro-sebeolsik-firmware/actions/workflows/checks.yml/badge.svg)](https://github.com/GuruJung/b1pro-sebeolsik-firmware/actions/workflows/checks.yml)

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

**Keychron Launcher와 세벌식 390을 함께 쓰려면** Apple Silicon Mac에서 [개발 환경](docs/setup.md)을 준비한 뒤 다음 명령으로 직접 빌드하세요.

```bash
unset B1FW_SIGNING_KEY
bash scripts/build-firmware.sh sebeolsik390
```

이 빌드에서는 Launcher에서 직접 지정한 키가 우선합니다. 특정 Fn 단축키만 작동하지 않으면 같은 조합에 다른 기능을 지정했는지 확인하세요.

Launcher를 포함한 빌드와 공개판은 세벌식 390 변환 코어를 공유합니다. [Esc 역할과 연결 시 영어 요청 설정](#사용자-설정)도 공유하며 어느 쪽에서든 공장 초기화를 완료하면 두 설정이 꺼집니다.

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

서명 없이 만든 `.b1fw`는 개발용이며 펌웨어 관리자로 설치할 수 없습니다. 배포용은 [Ed25519 서명 절차](docs/firmware-package.md)에 따라 준비합니다. 개인키는 저장소 밖에 보관하세요. 빌드 산출물을 USB 드라이브에 직접 복사하지 마세요.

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
- Cmd·Ctrl·Alt 조합, 기존 Fn 키 배정과 Launcher를 포함한 빌드의 사용자 설정을 우선합니다. 다른 키를 먼저 누른 상태의 Esc는 기존 조합으로 전달합니다. 전송 오류로 기본 모드에 복귀할 때는 펌웨어가 누른 키를 해제합니다. 연결 대상이 바뀌면 이전 대상의 대기 입력을 새 기기에 보내지 않습니다.

### 공개 범위와 라이선스

권리를 보유한 자체 작성 부분에는 [MIT License](LICENSE)를 적용합니다. 범위는 `core/`, `firmware/`, `cmd/b1fw/`, `internal/`, `b1fw/`와 관련 빌드·패키지·검증 코드입니다. 외부 자료와 생성된 타사 코드, 결합한 이미지 전체에는 일괄 적용되지 않습니다. [참고 설정의 MIT 고지](firmware/zmk/config/LICENSE.reference)는 해당 자료에 적용됩니다. 타사 코드와 바이너리의 배포 조건은 [펌웨어 재배포 검토](docs/firmware-redistribution.md)와 [CLI 배포 문서](docs/desktop-build.md) 및 ZIP의 `THIRD-PARTY-NOTICES.txt`를 확인하세요. 공개 커밋, 로그와 이슈에는 개인 키맵, 입력 기록, 장치 백업, 페어링 정보나 인증 정보를 남기지 마세요.
