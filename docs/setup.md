# B1 Pro 개발 환경

Apple Silicon Mac에서 실행한다. 변환 대상은 ANSI n-version USB 3434:071A이다. 회복용 파일과 빌드 산출물은 .local 및 build에만 둔다. 모든 스크립트는 일반 개발 폴더에서 실행한다. 장치에 기록하거나 자동으로 부트로더를 열지 않는다.

## 설치 순서

1. App Store의 Xcode 27.2 정식판에서 최초 실행 준비를 마치고 `xcodebuild -checkFirstLaunchStatus`가 0으로 끝나는지 확인한다. 컴파일러와 SDK는 같은 Xcode를 선택한다.
2. Xcode의 Components에서 iOS 26.5 ARM64를 설치하거나 아래 명령을 실행한다. 가상 iPad는 이 런타임을 사용한다.
3. Homebrew로 Docker CLI, Colima, Ninja, CMake를 설치한다. 기존 Docker 기본 컨텍스트는 바꾸지 않는다.

```bash
xcodebuild -downloadPlatform iOS -buildVersion 26.5 -architectureVariant arm64
brew install colima docker cmake ninja
colima start --profile b1pro --cpu 4 --memory 8 --disk 40 --vm-type vz --vz-rosetta --activate=false --mount "$PWD:w"
bash scripts/prepare.sh
bash scripts/prepare-ipad.sh
bash scripts/check-environment.sh
python3 tests/reference/oracle.py
bash scripts/build-firmware.sh baseline
```

프로필이 이미 실행 중이면 현재 체크아웃 경로가 VM에 공유되는지 먼저 확인한다. 준비한 작업 트리 외부의 체크아웃은 해당 경로도 공유한 별도 프로필에서 `B1_DOCKER_CONTEXT`로 선택할 수 있다. 프로젝트 디렉터리만 VM에 공유한다. 인터넷 연결은 의존성 준비에 필요하다. 이후 펌웨어 빌드는 격리된 컨테이너에서 실행한다.

## 대상별 빌드

서명 키 없이 아래 명령을 순서대로 실행한다. 각 명령은 별도 `build/<대상>/`과 VM 내부 `build/b1-<대상>/`을 사용한다. 배포판은 `build/standalone/app/`에서 생성한 앱을 읽기 전용으로 마운트한다. 원본 트리나 생성 결과를 직접 수정하지 않는다.

```bash
unset B1FW_SIGNING_KEY
bash scripts/build-firmware.sh sebeolsik390
bash scripts/build-firmware.sh standalone
bash scripts/build-firmware.sh sebeolsik390
bash scripts/build-firmware.sh lang-probe
bash scripts/verify-uf2.sh --all
```

마지막 검사는 설치 순서에서 만든 `baseline`과 복구 이미지도 읽는다. `lang-probe`는 언어키 실험용이다. 두 세벌식 빌드의 UF2와 개발용 패키지는 [빌드 산출물](developer-guide.md#펌웨어-빌드)을 참조한다. [검사 절차](testing.md)에 따라 기존판 이미지가 분리 전 기준과 같은지 비교한다.

## 복구와 안전

공식 [Keychron B Pro 안내](https://www.keychron.com/blogs/archived/how-to-use-the-launcher-web-app-or-manually-flash-firmware-for-your-b-pro-series-keyboard)의 3434:071A ANSI 항목을 기준으로 한다. `.local/recovery/stock-071a.uf2`는 2025-08-22 v1.0.0이다. 출처 URL은 scripts/prepare.sh에 고정했다. 전체 크기는 435200바이트이며 주소는 [0x1000, 0x36200)이다.

```text
SHA-256 f60e1bbca6b1992bbae97f48dcfdddcf7bd6b44aaee483696a72aba1b4d093c1
```

실물 USB bcdDevice 0x0101과 공개 소스 버전 1.0.2가 서로 다르다. 첫 실기 변경 전 Launcher Device Info에서 실제 버전과 키맵을 기록하고 동일 버전의 이미지 유무와 다운그레이드 영향을 확인한다. 순정 UF2로 키맵과 페어링까지 복원된다고 가정하지 않는다.

제조사 절차는 Win·Cable에서 Fn과 빼기 키를 3초간 눌러 NRF52BOOT에 진입하는 방식이다. 물리 리셋 스위치로 071A에서 복구할 수 있는지는 미확인이다. 별도 승인 후 우선 진입과 기록 없는 복귀를 시험하고 부트로더 정보를 확인한다. 실제 UF2 복사는 다시 명시적 승인을 받아 처리한다. 개발 스크립트는 실제 기기에 기록하지 않는다. [펌웨어 관리자](firmware-manager.md)는 일반 모드에서 사용자가 직접 승인한 뒤 두 번째 부트로더 진입에서만 기록한다.

## 출처

[Keychron ZMK](https://github.com/Keychron/zmk/tree/c284513085c005edf5f9a52b28c8090cc6ed01d2)의 보드, shield 및 2.4GHz 사전 빌드 라이브러리를 사용한다. 제조사 ESB 패치와 [참고 프로젝트](https://github.com/goyamamoto/zmk-kb1-usjis/tree/3a0f2b03aa994ddd42a6655fcf776b718dc58d1f)의 고정 manifest와 빌드 준비 절차를 이용한다. 참조 manifest의 라이선스는 firmware/zmk/config/LICENSE.reference에 보관했다. libhangul은 LGPL-2.1 계열의 로컬 검증용 동적 라이브러리다. 실제로 링크한 구성 요소와 공개 보류 사유는 [071A 펌웨어 재배포 검토](firmware-redistribution.md)를 참고한다.
