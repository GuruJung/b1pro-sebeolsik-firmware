# iPad에서 쓰는 B1 Pro 세벌식 390

[![기본 검사](https://github.com/GuruJung/b1pro-sebeolsik-firmware/actions/workflows/checks.yml/badge.svg)](https://github.com/GuruJung/b1pro-sebeolsik-firmware/actions/workflows/checks.yml)

Keychron B1 Pro에서 세벌식 390으로 입력하면 키보드가 iPad의 한국어 두벌식 입력기에 맞게 키를 변환합니다. 예를 들어 세벌식으로 `kf`를 치면 키보드가 `rk`를 보내고 iPad가 **가**를 조합합니다. iPad에 별도 앱을 설치할 필요가 없습니다.

**현재는 소스 코드만 공개합니다.** 이 프로젝트는 Keychron과 별개로 개발한 비공식 펌웨어입니다. macOS·Windows용 **B1 Pro 펌웨어 관리자**의 시험판 소스를 포함합니다. 이 앱을 통한 실물 설치·복원은 미검증이며 실행 파일과 펌웨어 바이너리는 배포하지 않습니다.

[관리자 사용 방법](docs/firmware-manager.md) · [복구 안내](docs/recovery.md) · [앱 빌드](docs/desktop-build.md) · [펌웨어 패키지 및 서명](docs/firmware-package.md)

## 내 키보드도 사용할 수 있나요?

실물로 확인한 모델은 **B1 Pro ANSI · USB VID 3434 · PID 071A** 한 가지입니다. B1 Pro ANSI라는 이름만으로는 구분할 수 없습니다. 먼저 키보드를 Cable 모드로 놓고 데이터 통신이 가능한 USB 케이블로 연결하세요.

- **Mac**에서 시스템 정보 → USB → Keychron B1 Pro를 열어 제품 ID가 `0x071a`, 공급업체 ID가 `0x3434`인지 확인하세요.
- **Windows**에서 장치 관리자 → 해당 USB 장치의 속성 → 자세히 → 하드웨어 ID에서 `VID_3434&PID_071A`를 확인하세요.

ID가 다르거나 확인되지 않으면 이 펌웨어를 사용하지 마세요. 업데이트 과정에서 키맵이나 Bluetooth 페어링이 사라질 수 있습니다. [제조사 모델별 펌웨어와 복구 절차](https://www.keychron.com/blogs/archived/how-to-use-the-launcher-web-app-or-manually-flash-firmware-for-your-b-pro-series-keyboard)를 먼저 확인하세요. 백업으로 원래 설정까지 복원되는지는 검증하지 않았습니다.

## 펌웨어 적용 후 처음 입력하기

1. iPad와 Bluetooth로 연결하고 하드웨어 키보드의 영어는 U.S., 한국어는 두벌식으로 설정하세요. Caps Lock으로 입력 언어를 전환할 수 있어야 합니다.
2. 전원을 켜면 변환 영어로 시작합니다. iPad에서 영어를 선택한 뒤 **Fn+H 없이** Caps Lock으로 한글로 바꾸세요.
3. 메모의 빈 줄에 `kf`를 입력해 **가**가 나오는지 확인하세요. iPad 표시와 키보드 내부 언어가 어긋나면 변환 모드에서 **Fn+Caps Lock**으로 내부 언어만 바꿀 수 있습니다.

## 실물 확인 결과

11번째 설치본 [`ea6c362`](https://github.com/GuruJung/b1pro-sebeolsik-firmware/commit/ea6c362f39e94113e0f5bc06ab2c25bf4630365c)을 iPadOS 26.7.3에서 시험했습니다. 메모에서 한글 입력 후 Fn+Esc를 약 10회 반복했을 때 `UIKeyInputEscape`가 삽입되지 않았습니다. Pages와 자연스러운 속도의 연속 입력도 정상으로 관찰했습니다. RootShell에서는 간헐적으로 커서가 앞줄로 이동하고 영어 전환이 되지 않았습니다. [시험 조건과 관찰 기록](docs/testing.md#install-11)을 참고하세요.

## 사용 동작

| 입력 | 동작 |
|---|---|
| 전원 인가, 재부팅, 연결 대상 변경 | 변환 영어. 기본값에서는 LANG2를 보내지 않는다. |
| Fn+H | Native와 변환을 오간다. 같은 연결에서는 마지막 한영 상태를 유지하며 언어 전환 키를 보내지 않는다. |
| 변환 중 Caps Lock 또는 Shift+Space | Shift 없는 Caps Lock 탭 1회, 내부 한영 상태 전환 |
| Esc | 기본값은 순정 Esc. 언어를 유지하고 연타와 길게 누르기를 그대로 전달한다. |
| Fn+Esc | 기본값은 영어 동기화. 대기 문자 확정 → LANG2 → 50ms → 왼쪽 Ctrl 누름 → 30ms → Ctrl 해제 → 50ms → Esc 한 번. |
| Fn+E+Esc | Esc와 Fn+Esc의 역할을 맞바꾼다. 초록이면 Esc가 영어 동기화, 빨강이면 Fn+Esc가 영어 동기화다. |
| Fn+E+L | 연결 준비 1초 뒤 LANG2만 보내는 기능을 켜거나 끈다. 기본값은 꺼짐이다. |
| 변환 중 Fn+Caps Lock | 호스트 이벤트 없이 내부 한영 상태만 전환 |
| Cmd, Ctrl, Alt 조합과 Fn 레이어의 기존 키 | 기존 동작 우선 |
| 같은 연결의 절전 복귀 | 단순 재연결도 모드와 언어 유지. 재부팅됐다면 변환 영어 |

**설정 방법**은 변환 모드에서 Fn을 먼저 누르고 E를 더한 다음 Esc 또는 L을 추가해 세 키를 1초간 유지하는 것이다. 짧게 누르거나 다른 키를 누르면 취소된다. Fn+E만으로는 문자가 나오지 않는다. 한 번 바꾼 뒤에는 E와 마지막 키를 둘 다 놓아야 한다. 두 설정은 각각 저장되고 전원을 꺼도 USB, BT 1~3과 2.4GHz에 공통 적용된다. 배터리 LED가 초록 두 번이면 켜짐, 빨강 두 번이면 꺼짐, 파랑 세 번이면 저장 실패로 이전 값 유지다. 연결 요청을 켠 효과는 다음 부팅이나 대상 변경부터 나타난다.

**수동 동기화는 약 130ms가 걸린다.** 펌웨어가 왼쪽 Ctrl을 완전히 뗀 다음 Esc를 보낸다. 앱에서 Ctrl 단독 탭에 동작을 지정했다면 그 동작도 실행될 수 있다. 앱과 입력 상태에 따라 결과가 달라질 수 있다.

수동 동기화 중이거나 연결 시 자동 요청의 1초 대기 중 새로 누른 키는 버린다. 이때 누른 키는 완전히 놓았다가 다시 눌러야 한다. 수동 동기화는 Esc를 한 번 전송한 직후 입력을 재개한다. 앱의 창 닫기나 취소 동작도 실행될 수 있다. 연결 준비 전에 입력을 시작하면 그 연결의 자동 요청은 생략한다. Native에서는 설정과 동기화를 사용하지 않는다. 보조 키 등 다른 키를 먼저 누른 Esc는 기존 조합으로 전달한다.

Caps Lock으로 언어를 바꾸는 iPad 설정을 전제로 한다. iPad가 LANG2를 무시하거나 전환에 1초 넘게 걸릴 수 있다. 입력란을 선택한 뒤 동기화를 시도하거나 Fn+Caps Lock으로 내부 언어만 바꾼다. 전송 오류로 Native에 복귀한 경우에는 Fn+H로 다시 켠다. Native에서 B1 Pro의 단독 Caps Lock을 누르면 기존 입력을 그대로 전달하고 다음 변환에 사용할 언어도 반전한다. Native의 Shift+Space는 원래 동작을 유지한다. 화면에서 언어를 바꾸거나 단축키가 가로채지면 Fn+Caps Lock으로 맞춘다. Fn 조합은 기본 H, Caps, Esc, E, L 위치 및 Fn 레이어의 투명 바인딩을 검사한다. Launcher에서 재지정했다면 해당 신규 조합은 동작하지 않는다. Fn+H가 충돌해도 변환 모드로 시작하므로 기존 배정으로는 Native에 진입할 수 없을 수 있다.

## iPad에서 확인한 주의점

- 이 iPad에서는 전체 키보드 접근을 끄자 Caps Lock 전환 뒤 자모가 분리되던 문제가 사라졌다.
- 이전 Native 시작 버전에서는 iPad Bluetooth를 약 60초 껐다 켜고 Shift를 누르자 재페어링 없이 연결됐고 Native로 돌아왔다. 재부팅 여부는 확인되지 않았다.
- 메모에서 한글 조합 중 Tab을 누른 뒤 다음 글자를 쓰면 탭이 사라지고 앞 글자가 중복될 수 있다. Native 두벌식에서도 재현됐다. 메모에서는 Space로 조합을 끝내고 공백을 확인한 뒤 Backspace로 공백만 지우고 Tab을 누르면 됐다. Pages에서는 바로 Tab을 눌러도 정상이다.

## 가상 iPad에서 IME 전환 실험

[Esc와 언어 전환 순서 비교](docs/ime-experiments.md)에서 자동 실행 방법과 측정 한계를 확인한다. 전용 UIKit 앱으로 사이드바 즉시 복귀, 1초 뒤 다시 선택, 일반 편집기 동작을 비교한다. Globe 대체 입력의 결과는 LANG2 전달 여부와 구분한다. 기본 검사에서는 자동 키 전송을 실행하지 않는다.

## 클라우드에서 개발하기

저장소를 복제한 뒤 루트에서 실행합니다. Linux에서는 Git, Bash, Python 3.10 이상, C11 컴파일러와 ASan·UBSan 런타임이 필요합니다. macOS에서는 Xcode의 Clang을 사용합니다. 아래 검사는 USB 장치나 펌웨어 파일 없이 실행할 수 있습니다.

```bash
bash scripts/smoke.sh
bash scripts/test-core.sh --sanitize
```

Codex Cloud에서는 이 저장소를 연결한 환경을 선택합니다. iPad에서 작업을 시작할 때는 새 작업에서 먼저 브랜치와 커밋을 확인하고 위 두 검사를 요청하세요. 작업을 다른 환경에서 이어가려면 변경을 브랜치에 올리고 커밋이나 PR 주소를 공유하세요. 클라우드 작업마다 작업 폴더가 다릅니다.

[GitHub Actions](https://github.com/GuruJung/b1pro-sebeolsik-firmware/actions)에서 main 변경 및 Pull Request마다 Linux·macOS의 기본 검사와 Windows의 Python 검사를 실행합니다. macOS에서는 입력 실험 도구의 자체 검사도 실행합니다. 이 결과만으로 펌웨어 빌드, USB 설치나 실제 iPad 입력 성공을 판단할 수는 없습니다.

## Mac에서 펌웨어 빌드 및 전체 검사

[설치·복구](docs/setup.md) 절차 후 저장소 루트에서 실행한다. 준비된 체크아웃과 다른 경로에서는 .local 의존성을 따로 준비한다. 전체 평가 전에 [가상 iPad 검사](docs/testing.md)를 읽는다.

```bash
bash scripts/smoke.sh
bash scripts/build-mac.sh --run
bash scripts/test-ipad-simulator.sh
bash scripts/eval.sh
```

Mac 창에서 **새 기록 시작**을 누른 다음 `mfskgw`를 치면 참조와 결과가 모두 ‘한글’이다. 기록을 끝내고 JSON으로 저장하거나 열어서 다시 비교한다. 이 창에서만 위치와 시각을 기록하며 창이 포커스를 잃으면 중지한다. 개인 정보나 비밀번호를 넣지 않는다. 일반 자판 입력 비교 도구다. 시스템 한영 단축키나 무선 전송은 별도로 시험한다.

전체 평가 결과는 `build/evaluation/results.json`과 `summary.md`에 기록한다. 두 로컬 UF2는 `build/b1pro-071a-baseline.uf2`, `build/b1pro-071a-sebeolsik390.uf2`다. 기준 빌드는 공개 소스로 재빌드한 비교용이다. 공식 복구 이미지는 `.local/recovery/stock-071a.uf2`로 구분한다. USB 드라이브에 복사하지 않는다.

## 공개 범위와 라이선스

자체 코드의 라이선스는 아직 정하지 않았습니다. [참고 설정의 MIT 고지](firmware/zmk/config/LICENSE.reference)는 해당 자료에 적용됩니다. 타사 라이브러리와 펌웨어의 배포 조건은 [의존성 설명](docs/setup.md)에서 확인하세요. 이슈에는 개인 키맵, 장치 백업과 인증 정보를 첨부하지 마세요.

[제품 의도](docs/dev-plans/current-spec.md) · [검증과 실기 시험표](docs/testing.md) · [구조와 한계](docs/architecture.md)
