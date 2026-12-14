# B1 Pro 세벌식 390

Keychron B1 Pro **ANSI 3434:071A**에서 세벌식 390 키를 iPad의 한국어 두벌식 입력기가 처리하는 표준 HID 키로 변환한다. 대상은 iPadOS 26, Bluetooth 우선이다. Mac에서는 USB로 개발한다. iPadOS 26.7.3에서 일곱 번째 설치본을 Bluetooth로 검증했다. [여덟 번째 설치본](docs/testing.md#install-08)은 USB 재인식과 키맵 보존까지 확인했고 실물 입력 재검증은 남아 있다. 사용자 승인 없는 장치 변경은 금지한다.

## 사용 동작

| 입력 | 동작 |
|---|---|
| 전원 인가, 재부팅, 연결 대상 변경 | Native. 변환 상태는 RAM에서만 유지 |
| Fn+H | Native와 변환을 오간다. 같은 연결에서는 마지막 한영 상태를 유지하며 언어 전환 키를 보내지 않는다. |
| 변환 중 Caps Lock 또는 Shift+Space | Shift 없는 Caps Lock 탭 1회, 내부 한영 상태 전환 |
| 변환 중 단독 Esc | 대기 입력과 원래 Esc를 차례로 보낸다. Esc를 떼면 LANG2로 영어를 요청하고 내부 언어도 영어로 맞춘다. |
| 변환 중 Fn+Caps Lock | 호스트 이벤트 없이 내부 한영 상태만 전환 |
| Cmd, Ctrl, Alt 조합과 Fn 레이어의 기존 키 | 기존 동작 우선 |
| 같은 연결의 절전 복귀 | 재부팅이나 대상 변경이 없으면 기존 상태 유지가 목표 |

변환 한글에서 단독 Esc를 떼면 첫 1.5초 동안 이어지는 단독 Esc를 무시한다. 연달아 두 번 취소하려면 첫 Esc를 뗀 뒤 1.5초를 기다려야 한다. 다른 키를 누르면 즉시 제한이 풀린다. 처음부터 변환 영어라면 연타도 매번 전달하고 영어를 요청한다. 화면에서 입력 언어를 바꿔 어긋난 경우에도 사용할 수 있다. 앱에서 Esc가 수행하는 취소나 닫기 동작도 실행된다. Esc를 떼기 전에 다른 키를 누르면 조합키로 간주해 영어 전환을 취소한다. Native, Fn과 보조 키 조합, 다른 키를 누른 상태, 재지정한 Esc에는 언어 요청을 추가하지 않는다. 영어·한국어 두 입력 소스를 쓰는 iPad 메모에서 Esc로 영어 전환을 확인했다. Blink Shell과 원격 vi는 미검증이다.

Caps Lock으로 언어를 바꾸는 iPad 설정을 전제로 한다. 재부팅과 연결 대상 변경 직후 내부 언어는 영어로 시작한다. iPad 입력 언어는 바꾸지 않는다. 이때 iPad가 이미 한글이면 변환을 켠 뒤 Fn+Caps Lock으로 한 번 맞춘다. Native에서 B1 Pro의 단독 Caps Lock을 누르면 기존 입력을 그대로 전달하고 다음 변환에 사용할 언어도 반전한다. Native의 Shift+Space는 원래 동작을 유지한다. 화면에서 언어를 바꾸거나 단축키가 가로채지면 Fn+Caps Lock으로 맞춘다. Fn 조합은 기본 H와 Caps 위치 및 Fn 레이어의 투명 바인딩을 검사한다. Launcher에서 재지정했다면 해당 신규 조합은 동작하지 않는다. 기존 LED는 재사용하지 않는다.

## iPad에서 확인한 주의점

- 이 iPad에서는 전체 키보드 접근을 끄자 Caps Lock 전환 뒤 자모가 분리되던 문제가 사라졌다.
- 배터리로 사용 중 iPad Bluetooth를 약 60초 껐다 켜고 Shift를 누르자 재페어링 없이 연결됐고 Native로 돌아왔다. 이때 iPad가 한글이면 Fn+H로 변환을 켜고 Fn+Caps Lock으로 내부 언어를 맞춘다.
- 메모에서 한글 조합 중 Tab을 누른 뒤 다음 글자를 쓰면 탭이 사라지고 앞 글자가 중복될 수 있다. Native 두벌식에서도 재현됐다. 메모에서는 Space로 조합을 끝내고 공백을 확인한 뒤 Backspace로 공백만 지우고 Tab을 누르면 됐다. Pages에서는 바로 Tab을 눌러도 정상이다.

## 가상 iPad에서 IME 전환 실험

[Esc와 언어 전환 순서 비교](docs/ime-experiments.md)에서 자동 실행 방법과 측정 한계를 확인한다. 전용 UIKit 앱으로 사이드바 즉시 복귀, 1초 뒤 다시 선택, 일반 편집기 동작을 비교한다. Globe 대체 입력의 결과는 LANG2 전달 여부와 구분한다. 기본 검사에서는 자동 키 전송을 실행하지 않는다.

## 개발과 반복 검사

[설치·복구](docs/setup.md) 절차 후 저장소 루트에서 실행한다. 준비된 체크아웃과 다른 경로에서는 .local 의존성을 따로 준비한다. 전체 평가 전에 [가상 iPad 검사](docs/testing.md)를 읽는다.

```bash
bash scripts/smoke.sh
bash scripts/build-mac.sh --run
bash scripts/test-ipad-simulator.sh
bash scripts/eval.sh
```

Mac 창에서 **새 기록 시작**을 누른 다음 `mfskgw`를 치면 참조와 결과가 모두 ‘한글’이다. 기록을 끝내고 JSON으로 저장하거나 열어서 다시 비교한다. 이 창에서만 위치와 시각을 기록하며 창이 포커스를 잃으면 중지한다. 개인 정보나 비밀번호를 넣지 않는다. 일반 자판 입력 비교 도구다. 시스템 한영 단축키나 무선 전송은 별도로 시험한다.

전체 평가 결과는 `build/evaluation/results.json`과 `summary.md`에 기록한다. 두 로컬 UF2는 `build/b1pro-071a-baseline.uf2`, `build/b1pro-071a-sebeolsik390.uf2`다. 기준 빌드는 공개 소스로 재빌드한 비교용이다. 공식 복구 이미지는 `.local/recovery/stock-071a.uf2`로 구분한다. USB 드라이브에 복사하지 않는다.

[제품 의도](docs/dev-plans/current-spec.md) · [검증과 실기 시험표](docs/testing.md) · [구조와 한계](docs/architecture.md)
