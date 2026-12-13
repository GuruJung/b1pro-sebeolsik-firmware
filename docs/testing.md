# 검사 절차와 실기 대조표

## 빠른 반복

- `bash scripts/smoke.sh`는 외부 의존성 없이 C 단위 검사와 대표 문자열, 타깃 설정, 잘못된 UF2 샘플을 검사한다. Mac에 Clang과 Python 3이 필요하다.
- `bash scripts/test-core.sh --sanitize`는 ASan·UBSan, Native 키와 modifier 전수 조합, 무작위 10만 이벤트를 실행한다. `bash scripts/test-reference.sh --all`은 94개 위치, 11,172자, 음절 경계 등 540건과 대표 9개를 libhangul로 검증한다.
- `bash scripts/test-hid.sh --all`은 Zephyr native_posix_64에서 제조사 hid.c, hid_listener.c, 이벤트 관리자를 직접 사용한다. 변환 모듈 유무에 따른 Native의 6키 및 7키 보고서를 바이트 단위로 비교한다. Shift, 한영 탭, 키 해제, 사용자 지정 Fn, 대상 변경, 포화와 전송 오류도 검사한다. 엔드포인트, 프로필, 키맵은 시험 대역이다. 실제 무선 큐 소비와 타이밍은 검증하지 않는다.
- `bash scripts/eval.sh`는 위의 핵심 검사, 환경, Mac 도구 빌드, 가상 iPad 대조, 펌웨어 두 종류와 UF2 전 블록을 확인한다. 호스트와 컨테이너 계열 작업만 병렬로 실행한다. 같은 디렉터리를 사용하는 별도 명령은 동시에 실행하지 않는다. 빌드를 개별 실행하려면 `bash scripts/build-firmware.sh baseline`, `bash scripts/build-firmware.sh sebeolsik390`, `bash scripts/verify-uf2.sh --all` 순이다.

## 가상 iPad

Xcode 27.2 Device Hub에서 B1Pro-IME-iPadOS26을 사용한다. 한국어 두벌식과 영어가 필요하다. 검사 창에 포커스를 둔 뒤 외장 키보드 시뮬레이션과 Capture Keyboard를 켠다. Mac 입력 소스를 ABC로 두고 언어 동기화가 있으면 분리한다. 검사 후 캡처를 끈다. Karabiner에서 Shift+Space를 Control+Space로 바꾸면 Mac에서 손으로 누른 결과와 펌웨어의 실제 출력은 다를 수 있다.

1. `bash scripts/test-ipad-simulator.sh`로 UIKit 앱을 시작한다. 앱에서 한국어 입력기를 요청한다. 아래 첫 9행의 두벌식 키를 한 키씩 입력한다. 대문자는 Shift와 함께 누른다. 각 행마다 **결과 저장 · 다음**을 누른다. 잘못 쳤으면 **다시 입력**으로 해당 행만 다시 시도한다.
2. `bash scripts/test-ipad-simulator.sh --diagnostic`에서 마지막 두 행을 같은 방법으로 저장한다. 세 번째 Caps 검사는 별도 관찰용이다. `--language`로 실행하면 한국어를 강제하지 않는다. 한영 전환을 따로 관찰한다. 새 세션의 첫 저장은 해당 파일을 덮어쓴다. 기록 내보내기로 이전 자료를 보관할 수 있다.
3. `bash scripts/test-ipad-simulator.sh --verify`는 앱을 새로 실행하고 새 프로세스와 언어를 확인한 뒤 C가 내는 키와 저장된 측정값을 비교한다. tests/ipad에는 2026-12-13 iPadOS 26.5(23F77)에서 Device Hub에 키별로 전달한 UIKit HID, Shift, 중간 문자열 관측값이 있다. 가상 기기에 측정본이 있으면 함께 검사한다. 두 파일 중 하나만 작성된 상태이면 나머지도 완료해야 한다. 이 명령 자체는 새 키 입력을 생성하지 않는다. 키열 또는 런타임 변경 시 다시 측정한다.

붙여넣기나 직접 텍스트 삽입은 검사로 인정하지 않는다. 한국어 조합 중 UIKit markedTextRange가 비어 있을 수 있어 text 변경 이력도 확인한다. Caps Lock 자동 입력은 언어 고정을 해제한 실험에서 앱에 HID 57이 도달하지 않았고 영문이 유지됐다. Mac 입력기 동기화 설정 및 순정 B1 Pro의 물리 키 경로는 독립적으로 검증하지 못했다.

## 별도 승인 후 실물에서 대조할 목록

순정 상태에서는 iPad 메모에 두벌식 열만 입력한다. 추후 변환 빌드 사용 승인과 복구 검증을 마친 뒤에는 390 열을 입력해 같은 결과인지 본다. iPad용 앱 설치는 필요 없다.

| 390 | 두벌식 | 기대 결과 |
|---|---|---|
| kf | rk | 가 |
| kfxkf | rkrrk | 각가 |
| kfkkf | rkRk | 가까 |
| kfX | rkqt | 값 |
| mfskgw | gksrmf | 한글 |
| jd2uf | dlTek | 있다 |
| jtXuf | djqtek | 없다 |
| mfxk4 | gkrry | 학교 |
| <N<L | 2026 | 2026 |
| kkf | Rk | 까 |
| kfX 뒤 ⌫ | rkqt 뒤 ⌫ | 갑 |

추가로 Caps Lock 한 번, Shift+Space 길게, Ctrl+Space, Fn+Caps 교정, 빠른 연타와 느린 쌍자음, 재연결과 절전, 다른 BLE 프로필로 전환 시 입력 유출 여부를 확인한다. USB, 세 BLE 프로필, 2.4GHz, Mac/Win, Fn, Launcher 키맵 보존, 배터리·LED, NKRO, 부트로더 복귀는 각자 별도 실기 확인 항목이다. 문제가 생기면 변경을 멈추고 복구 버전과 기존 설정 기록을 먼저 대조한다.
