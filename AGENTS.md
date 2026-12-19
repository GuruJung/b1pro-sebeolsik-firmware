# B1 Pro 세벌식 390 개발 지침

- 먼저 [현재 제품 명세](docs/dev-plans/current-spec.md)를 읽는다. 실물 확인 대상은 Keychron B1 Pro ANSI USB `3434:071A`다. 모델명만으로 다른 PID에 적용하지 않는다.
- 명시적인 별도 승인 없이 부트로더 진입, 펌웨어 기록, 설정 변경, 초기화, 페어링 삭제를 하지 않는다. 클라우드 검사에 실제 키보드나 USB 드라이브를 사용하지 않는다.
- 사용자가 한 번 명시적으로 자동 승인을 선택하면 해당 세션이 끝나거나 사용자가 철회할 때까지 승인한 기기와 작업 범위에 계속 적용한다. 이 범위의 추가 진입과 후속 검증에는 채팅에서 다시 승인을 요청하지 않는다. 새 세션으로 승인을 넘기지 않는다.
- 세션 자동 승인 중에도 사용자가 직접 부트로더에 진입하고 CLI에서 각 기록을 일회성으로 확인한다. 장치·파일 검증을 생략하거나 불확실한 기록을 자동 재시도하지 않는다.
- 공개 커밋, 로그와 이슈에 키맵 원본, 개인 입력 기록, 백업, 페어링 정보, 인증 정보, 로컬 사용자 경로를 남기지 않는다. 합성 테스트 데이터를 사용한다. 개인 자료, 비밀키, 시험 키, 펌웨어 바이너리와 외부 소스 묶음을 Git, 로그, 이슈, 클라우드 검사에 올리지 않는다. 타사 고지를 유지한다.
- 유일한 펌웨어 게시 예외는 별도 승인된 [071A 정식 릴리스](docs/dev-plans/specs/20261219-b1-pro-071a-release/spec.md)의 검증된 `b1pro-sebeolsik390-1.0.0.zip`이다. [공개 조건](docs/release-checks.md#배포-조건)을 충족한 서명 배포판과 고지 두 파일만 담아 해당 GitHub Release에 직접 첨부한다. 감사 자료와 원시 UF2는 로컬에만 둔다. 이 예외로 게시나 기기 작업이 자동 승인되지는 않는다.
- 공통 세벌식 변환, 순정 입력, 기존판 Launcher 사용자 배정, 연결별 상태와 실패 시 키 해제를 보존한다. 관련 동작을 바꿀 때 정상 입력과 취소·오류 경로의 회귀 검사를 추가한다.
- 배포판은 Launcher를 실행하거나 저장값을 바꾸지 않는다. 초기화 후에도 해당 데이터가 남는다. 두 판의 공통 설정과 배포판 전용 설정을 구분한다.
- 전체 평가 시 서명 키 환경을 제거한다. 외부 의존성과 고지의 검토가 끝나지 않으면 공개 후보 생성을 중단한다. 두 판의 빌드 결과, 실물 복원과 공개 승인을 구분한다.

## 장치 없는 기본 검사

Linux와 macOS에서는 저장소 루트에서 아래 두 명령을 순서대로 실행한다. 두 검사에서 같은 실행 파일을 만든다.

```bash
bash scripts/smoke.sh
bash scripts/test-core.sh --sanitize
```

macOS에서는 `bash scripts/test-ipad-ime.sh --selftest`도 실행한다. Windows에서는 PowerShell로 다음을 실행한다.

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

펌웨어나 생성 조건을 변경하면 [개발 환경](docs/setup.md)과 [검사 절차](docs/testing.md)에 따라 준비된 Mac에서 `bash scripts/eval.sh`로 관련 빌드와 모의 HID 검사를 확인한다. 결과 보고에는 실행 커밋과 환경, 실제 수행한 검사, 재사용한 증거, 보류한 실기 항목을 구분한다. 기본 검사 통과만으로 실제 iPad 호환성이나 설치 성공을 선언하지 않는다.
