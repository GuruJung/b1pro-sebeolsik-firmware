# B1 Pro 세벌식 390

Keychron B1 Pro **ANSI 3434:071A**에서 세벌식 390 키를 iPad의 한국어 두벌식 입력기가 처리하는 표준 HID 키로 변환한다. 대상은 iPadOS 26, Bluetooth 우선이다. Mac에서는 USB로 개발한다. 실물에 적용하기 전의 실험 빌드다. 사용자 승인 없는 장치 변경은 금지한다.

## 사용 동작

| 입력 | 동작 |
|---|---|
| 전원 인가, 재부팅, 연결 대상 변경 | Native. 변환 상태는 RAM에서만 유지 |
| iPad에서 한국어 두벌식 선택 후 Fn+H | 변환 시작. 다시 누르면 Native |
| 변환 중 Caps Lock 또는 Shift+Space | Shift 없는 Caps Lock 탭 1회, 내부 한영 상태 전환 |
| 변환 중 Fn+Caps Lock | 호스트 이벤트 없이 내부 한영 상태만 전환 |
| Cmd, Ctrl, Alt 조합과 Fn 레이어의 기존 키 | 기존 동작 우선 |
| 같은 연결의 절전 복귀 | 재부팅이나 대상 변경이 없으면 기존 상태 유지가 목표 |

Caps Lock으로 언어를 바꾸는 iPad 설정을 전제로 한다. 화면에서 언어를 바꾸거나 단축키가 가로채지면 Fn+Caps Lock으로 맞춘다. Fn 조합은 기본 H와 Caps 위치 및 Fn 레이어의 투명 바인딩을 검사한다. Launcher에서 재지정했다면 해당 신규 조합은 동작하지 않는다. 기존 LED는 재사용하지 않는다.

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
