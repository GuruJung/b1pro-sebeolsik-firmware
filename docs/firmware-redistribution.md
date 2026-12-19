# B1 Pro 071A 펌웨어 재배포 검토

## 배포판 공개 후보 검사 · 2026-12-19

**Keychron B1 Pro ANSI USB `3434:071A` 전용 배포판 1.0.0**에 한해 아래 전제와 고지를 적용해 재배포하기로 했다. [기존판](#기존판의-검토-기록)은 Launcher가 포함되어 공개 보류를 유지한다. 이 문서는 프로젝트의 검토 기록이다. 제조사의 별도 보증이나 법률 의견으로 사용할 수 없다.

펌웨어 ZIP에는 서명한 `b1pro-071a-standalone.b1fw`와 `b1pro-071a-standalone.notices.txt`를 함께 넣는다. [MIT License](../LICENSE)는 권리를 보유한 자체 코드에 적용한다. 펌웨어 안의 외부 코드에는 아래 조건이 각각 적용된다. 관리자 ZIP의 `LICENSE`와 `THIRD-PARTY-NOTICES.txt`는 관리자용이다.

### 검토 범위와 비교 결과

[실물 시험본](release-checks.md#시험에-사용한-빌드) `18b8e7e`와 같은 트리의 통합본은 `0c2111d`다. 시험본과 1.0.0 준비 중 다시 빌드한 배포판에서 입력 **918개**의 경로와 SHA-256이 모두 일치했다. 맵, ELF, 설정, 패치 적용 트리, 컴파일 명령, 장치 트리와 도구 버전도 같았다. Ninja 의존성 기록은 빌드별 수정 시각과 항목 순서를 제외하고 일치했다. 이 대조는 최종 커밋에서의 재빌드·서명과 구분한다.

| 검토 대상 | SHA-256 |
|---|---|
| 시험본과 같은 UF2 | `50b2535457606dba28b58e2279fbe266ce51492121afd8f8b4d8c4b018244ec1` |
| 이전 검사 방식의 272개 식별자 | `c95a1af771f674033b55e55635d2499c7488ce2d6e93024386d62f66996710c0` |
| 플래시에 포함된 227개 식별자 | `476fe36c586d247b68138d691a0cd7f924054d6495f120ce5a2807b042867ebd` |
| 아래 검토를 반영한 빌드 범위 | `3fa1850a655dc2095894ef897bd46c20d2c0ba9709e3ab0c988911cb2157f96c` |

이전 검사는 [주소 열만 읽어](https://github.com/GuruJung/b1pro-sebeolsik-firmware/blob/b5aa8a92d662f9164a5488ce3579091212e67c50/scripts/firmware_audit.py#L185-L197) 일부 디버그·ARM 속성 오프셋을 플래시 주소로 집계했다. 섹션명과 주소가 같은 줄에 있는 항목도 놓칠 수 있었다. 과거 집합 272개를 전수 대조하고, GNU ld 맵의 출력 섹션별 적재 주소와 0보다 큰 입력 크기로 다시 계산했다. ELF의 파일 데이터가 있는 두 `PT_LOAD` 구간은 `[0x1000, 0x331b8)`와 `[0x331b8, 0x3634c)`다. 뒤 구간에는 RAM으로 복사할 초깃값이 들어 있다. 두 빌드에서 모두 272개 중 45개를 제외한 227개가 해당했다.

집계 단위는 고유한 `아카이브(멤버 이름)`이다. 최종 맵에서 디버그 정보 등을 포함해 발견한 전체 식별자는 292개다. 24G 4개와 libgcc 16개를 제외한 272개를 컴파일 명령과 대조했다. Bluetooth 컨트롤러의 `mayfly.c.obj`와 `ticker.c.obj`는 이름마다 원본 경로가 두 개씩 있어 네 파일 모두 검토했다. 아카이브 밖의 직접 입력과 링크에서 빠진 컴파일 입력도 고지 검토에 포함했다.

### 2.4GHz와 LED

[Keychron 빌드 파일](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/app/src/24G/CMakeLists.txt)은 Nordic Semiconductor ASA 2019 저작권과 `LicenseRef-Nordic-5-Clause`를 표시하고 같은 디렉터리의 라이브러리를 링크한다. 반면 [README](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/README.md)는 2.4GHz 통신을 독점 기술로 설명한다. [이번 배포 결정](dev-plans/specs/20261219-b1-pro-071a-release/spec.md)에 따라 **사전 컴파일된 라이브러리를 포함한 `app/src/24G` 전체에 Nordic 5-Clause를 적용한다.** 이 범위는 프로젝트 전제다. 아카이브 내부의 원출처 전부나 제조사의 명시적인 재배포 허락을 확인한 것은 아니다.

- 원본 `lib_nrf_esb_24G.a`의 SHA-256은 `618309d96ca333f4ad6c190e300261513bc7e8bb6d41e979d54f9884d9b315d7`이다. 빌드 사본과 같으며 `esb_ptx`, `jetstr`, `nrf_esb`, `zmk_24g` 네 멤버가 모두 플래시에 포함됐다. 역공학이나 바이너리 수정은 하지 않았다.
- 맵의 `via_worker`는 `zmk_24g.c.obj`의 `0x255e0`에 있다. `via_set_path`와 `raw_hid_receive`는 각각 `0x86d4`, `0x86f4`에서 [거부 횟수만 세는 자체 구현](../firmware/standalone/reject.c)에 연결된다. 컴파일 경로, 소스 해시, 링크 소유자와 ELF 심볼을 대조했다. Launcher 설정은 꺼졌고 USB HID 인터페이스는 하나다. 기존판의 GPL Launcher 구현·헤더나 전용 USB 인터페이스는 발견되지 않았다.
- [leds.c](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/app/src/leds.c)와 [led_effect.h](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/app/src/led_effect.h)는 파일 자체에 Nordic 5-Clause를 명시한다. [LED 변경](../firmware/zmk/vendor_hooks.py)은 소스 사본에 적용했다. 원저작권 표시를 유지했다.

[Nordic 조건 원문](https://github.com/nrfconnect/sdk-nrf/blob/v2.3.0/LICENSE) 제1·2항에 따라 소스 고지를 보존하고, 칩 탑재 제품 업데이트의 예외에 의존하지 않고 저작권·조건·면책을 동봉한다. 제3항에 따라 Nordic과 기여자의 명칭을 추천·홍보에 사용하지 않는다. 제4항에 따라 `CONFIG_SOC_NRF52840=y`인 이 Nordic IC 전용 업데이트로 한정한다. 제5항에 따라 해당 조건으로 제공된 바이너리의 역공학·디컴파일·수정·디스어셈블을 금지한다. 다른 조건이나 출처가 확인되면 배포를 중단하고 다시 검토한다.

### 소스와 생성물별 고지

[검토 목록](../firmware/dependencies.json)에 고정 리비전과 [배포 고지](../firmware/notices/)별 SHA-256을 기록했다. 원문에서 주석 기호와 공백을 정리하고 동일한 조건과 면책은 한 번씩 실었다. Zephyr와 CMSIS의 Apache 원문은 마지막 빈 줄만 달라 CMSIS 사본을 공통으로 사용한다. 해당 고정 저장소의 검토 범위에 별도 `NOTICE` 파일은 없었다.

| 입력 | 판단과 근거 |
|---|---|
| [Keychron ZMK](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/LICENSE) 129개 | MIT 124개에 ZMK 기여자와 Nick Winans 고지를 적용한다. HID Usage Tables 출처와 Nathan Myers의 퍼블릭 도메인 표기도 보존했다. 별도 표기 없는 `behaviors.dtsi`와 `leds.h`, `workqueue.h`, `version.h`는 포함 목록·선언·버전 정의로 상위 MIT를 적용했다. 나머지 `led_effect.h`는 위 Nordic 조건이다. |
| [Zephyr](https://github.com/zmkfirmware/zephyr/blob/1ae0eb5ce8adafcec993e6fb8f4eeb6f818a7772/LICENSE) 622개 | Apache-2.0 612개, BSD-3-Clause 5개, BSD-3-Clause-UC 1개, MIT 1개, CC0-1.0 1개다. 식별자 없는 `usb_device.c`는 자체 LPCUSB 3조항을 따르고 `empty_file.c`는 빈 파일이다. [파일별 고지](../firmware/notices/Zephyr-File-Notices.txt)에 USB 헤더와 구현, Regents의 정수 변환·문자열 처리, Rich Felker의 `atoi.c`, CSIRO의 난수 생성기와 원저자 표기를 실었다. `errno.h`의 Berkeley 고지도 유지했다. 오류 문자열 표는 생성되지만 `CONFIG_MINIMAL_LIBC_STRING_ERROR_TABLE`이 꺼져 있고 맵에 그 표가 배치되지 않았다. |
| [Keychron 패치](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/0001-esb-nrf-fix.patch) 1개 | MIT 저장소의 별도 조건 없는 추가분과 Zephyr 원본의 Apache-2.0을 함께 적용했다. 적용 트리 `85434b2dae462f04b7946d9b78a984e761a65bda`에서 `usb_dc_nrfx.c`의 SOF 처리, `lll.c`의 인터럽트 등록, `bas.c`의 연결별 배터리 알림 변경을 확인했다. 세 파일의 원고지가 유지되고 세 오브젝트가 모두 배치됐다. [Apache 제4조](https://www.apache.org/licenses/LICENSE-2.0#redistribution)에 맞춰 배포 바이너리에 [변경 내역](../firmware/notices/Zephyr-Changes.txt)과 라이선스를 동봉한다. 수정 소스는 배포하지 않는다. |
| [Nordic HAL](https://github.com/zephyrproject-rtos/hal_nordic/tree/249199ec5a5c31d170659921048764e96d05cc0e/nrfx) 59개 | BSD 3조항 55개는 nrfx의 저작권자 일반 표기와 MDK의 Nordic 명시 문구 및 면책을 구분했다. Apache-2.0인 시스템 파일 네 개는 ARM 고지와 Nordic 변경 문구를 보존했다. |
| [CMSIS](https://github.com/zephyrproject-rtos/cmsis/blob/093de61c2a7d12dc9253daf8692f61f793a9254a/LICENSE.txt) 5개 | 수정하지 않은 Arm 헤더 모두 Apache-2.0이다. 파일별 연도와 권리자를 보존했다. |
| [TinyCrypt](https://github.com/zephyrproject-rtos/tinycrypt/tree/3e9a49d2672ec01435ffbf0d788db6d95ef28de0/lib) 14개 | 전부 Intel BSD 3조항을 적용한다. ECC 관련 다섯 파일은 Kenneth MacKay BSD 2조항도 요구한다. [두 고지](../firmware/notices/TinyCrypt.txt)를 함께 제공한다. |
| 생성물 75개와 자체 입력 9개 | 아카이브 32개와 직접 입력 오브젝트 4개에는 원천별 조건이 유지된다. C 파일 5개, 헤더 26개와 링커 조각 8개는 Zephyr 생성기, [ZMK 변환](../firmware/standalone/generate.py)과 [훅](../firmware/zmk/vendor_hooks.py)을 대조했다. `b1_kscan.c`는 ZMK MIT, `b1_leds.c`는 Nordic 조건이다. 자체 변환 코어·제어·콜백·어댑터와 자체 변경분에만 프로젝트 MIT를 적용한다. |

### 컴파일러와 런타임

고정 빌드 이미지, West 0.14.0, CMake 3.24.1, Ninja 1.10.0, Python 3.8.10 및 [참고 설정](../firmware/zmk/config/LICENSE.reference)은 빌드·참고용이다. 이들 도구 자체는 첨부하지 않는다. Zephyr SDK 0.15.2에서 가져온 두 헤더와 런타임 한 개는 918개에 포함한다. 세 파일의 해시와 SDK에 들어 있는 GPLv3 및 GCC 예외 원문을 대조했다.

- GCC 12.1.0의 [stdarg.h](https://github.com/gcc-mirror/gcc/blob/releases/gcc-12.1.0/gcc/ginclude/stdarg.h)와 [stddef.h](https://github.com/gcc-mirror/gcc/blob/releases/gcc-12.1.0/gcc/ginclude/stddef.h)는 GPL v3 이상 및 런타임 예외 3.1을 명시한다.
- `thumb/v7e-m/nofp/libgcc.a`에서 선택한 16개를 [libgcc2.c](https://github.com/gcc-mirror/gcc/blob/releases/gcc-12.1.0/libgcc/libgcc2.c)의 정수 연산·변환 3개와 [ARM 구현](https://github.com/gcc-mirror/gcc/tree/releases/gcc-12.1.0/libgcc/config/arm)의 `lib1funcs.S` 1개, `bpabi.S` 2개, `ieee754-df.S` 6개, `ieee754-sf.S` 4개로 추적했다. 모두 같은 예외를 명시한다. 실제 플래시에는 `_aeabi_uldivmod.o`, `_dvmd_tls.o`, `_udivmoddi4.o` 세 개의 코드가 남았다.
- [예외 3.1 제0·1항](https://spdx.org/licenses/GCC-exception-3.1.html)과 [FSF 해설](https://www.gnu.org/licenses/gcc-exception-3.1-faq.html)은 별도 컴파일한 코드까지 각 컴파일 과정의 적격성을 요구한다. 런타임과 독립적으로 작성되어 인터페이스를 사용하는 모듈들의 결합 이미지에 한정해 검토했다. 런타임 자체를 별도로 배포하지 않는다. 빌드의 컴파일 명령 289건은 모두 SDK의 `arm-zephyr-eabi-gcc`를 사용했고 비호환 플러그인이나 중간 표현의 외부 처리를 나타내는 옵션은 없었다.
- 24G 조건과 별개로, 네 오브젝트가 각각 제공하는 컴파일러 표기 `DW_AT_producer`를 확인했다. 모두 GNU C99 12.2.0, Cortex-M4 Thumb, 소프트웨어 부동소수점, `-Os`와 `-std=c99`를 기록하고 있다. [GCC 12.2 문서](https://gcc.gnu.org/onlinedocs/gcc-12.2.0/gcc/Debugging-Options.html), [옵션 기록 코드](https://github.com/gcc-mirror/gcc/blob/releases/gcc-12.2.0/gcc/opts.cc)와 [옵션 정의](https://github.com/gcc-mirror/gcc/blob/releases/gcc-12.2.0/gcc/common.opt)를 대조했다. 기본 기록 대상인 `-fplugin`이나 `-flto`는 나타나지 않았다.

이 자료를 근거로 통상적인 GCC 컴파일 후 독립 모듈을 링크한 경우로 판단해 런타임 예외를 적용했다. **컴파일러 표기는 제조사의 전체 빌드 기록을 대신할 수 없다.** 공개되지 않은 도구 개입 여부까지 보증하지 않는다. GCC 중간 표현에 GPL 비호환 도구가 개입했다는 증거나 다른 빌드 조건이 발견되면 해당 아카이브의 빌드 자료 또는 별도 허락을 확인하기 전까지 이 판단을 재사용하지 않는다.

### 실제 빌드와 검토 목록

[의존성 목록](../firmware/dependencies.json)의 `west`는 원출처, 경로, 프로젝트 이름과 고정 리비전을 담는다. manifest에만 있는 저장소와 실제 컴파일·링크 입력을 구분한다. 빌드 중 [감사 도구](../scripts/firmware_audit.py)가 아래 자료를 `build/standalone/`에 남긴다.

| 자료 | 확인하는 내용 |
|---|---|
| `inventory.json` | 컴파일 명령, Ninja·장치 트리·링커 의존성, 링크 맵의 입력 파일별 SHA-256과 도구 버전. 컨테이너 경로를 사용하며 로컬에만 보관한다. |
| `zephyr.dts.d`, `linker.cmd.dep` | 보드·실드의 키맵, 오버레이, 장치 트리, 헤더와 링커 스크립트 등 전처리 입력. 각 경로를 정규화하고 실제 파일의 해시를 inventory와 대조한다. |
| `build-record.sha256` | 커밋·작업 트리 상태, UF2와 해시 기록, 설정과 inventory의 일치 여부. inventory는 ELF, 맵, DTS, 설정, 명령, 헤더 의존성, manifest, UF2와 연결된다. |
| `review.json` | 검토 범위와 판정 사유. 입력을 구성 요소별로 나누고 경로와 내용 해시를 함께 대조한다. 플래시 범위에 배치된 아카이브 멤버 집합의 개수와 해시도 기록한다. |

검토 범위에는 입력별 경로와 내용, 사용한 도구·고정 리비전, 배치된 멤버 집합, UF2와 설정 외에 맵·ELF·컴파일 명령 등 재현 가능한 증거의 해시도 포함한다. Ninja 원본 로그는 실행마다 시각이 바뀌므로 실행별 inventory와 대조하고, 추출된 의존성 집합과 파일 해시를 검토 범위에 반영한다. 전체 검토 목록 자체의 해시와 각 실행의 증거 해시는 별도로 기록한다.

### 개발 빌드와 공개 후보

```bash
unset B1FW_SIGNING_KEY
bash scripts/build-firmware.sh standalone
python3 scripts/firmware_audit.py check
# 정식 서명 전에만 실행한다. 기존 감사 출력과 고지를 무효화한다.
python3 scripts/firmware_audit.py release
```

기술 검사에 필요한 증거가 없거나 다른 빌드와 섞였거나 금지된 Launcher 구현이 발견되면 개발 빌드도 중단한다. 미검토 권리와 고지 누락은 개발용 결과에 표시한다. 공개 후보에는 모든 사용 구성 요소의 라이선스·검토 근거·원문 고지와 해시를 검토해 등록해야 한다. 검토자가 확정한 범위의 `scope_sha256`만 `reviewed_scope_sha256`에 기록한다. 범위 변경 시 다시 검토한다. 목록 자체를 바꾸는 경우도 독립적으로 검토한다.

배포판 패키지를 만들 때 서명 여부와 관계없이 기술 검사를 다시 실행한다. 감사 출력 경로에 심볼릭 링크나 하드 링크가 있으면 기록을 중단한다. 공개 후보에는 권리와 고지 검사도 적용한다. 실패하면 이전 후보의 고지와 감사 보고서를 재사용하지 않는다. 통과한 후보는 `build/b1pro-071a-standalone.b1fw`와 같은 위치에 자체 MIT 고지와 사용한 구성 요소의 고지를 담은 `.notices.txt`, 소스 커밋·검토 목록·증거·UF2·패키지·고지 해시를 연결한 `.audit.json`을 둔다. 배포용 패키지 내부는 기존 세 파일을 유지한다.

Mac과 Parallels Windows에서는 별도 시험 키로 서명한 로컬 시험본을 설치하고 기존판을 복원했다. 일반 관리자는 시험 서명을 거부했다. [두 환경의 사후 코드 대조](release-checks.md)는 이 시험본의 기록 결과만 확인한다.

1.0.0은 [배포 조건](release-checks.md#배포-조건)에 따라 위 시험본의 UF2 일치와 기록 안전 절차 보존을 요구한다. 정식 서명본을 실물에 다시 기록하지 않는다. 서명 후에는 읽기 전용으로 감사 자료와 동봉 고지를 대조한다. `check`와 `release`는 모두 이전 감사 출력과 고지를 지우므로 이 단계에서 다시 실행하지 않는다. 감사 보고서와 원시 UF2는 공개 파일에 넣지 않는다.

## 기존판의 검토 기록

2026-12-17에 검토한 대상은 Keychron B1 Pro ANSI n-version USB `3434:071A`의 11번째 설치본이다. 아래의 Launcher 링크와 GPL·Nordic 양립 여부에 관한 검토는 이 기존판에 한정한다. 공개 보류는 프로젝트의 배포 판단이며 권리자가 금지했다는 결론이나 법률 의견은 아니다.

| 배포하려는 파일 | 현재 판단 |
| --- | --- |
| Mac용 관리자 `b1fw` ZIP | [Developer ID 서명·Apple 공증 없이 배포](desktop-build.md#mac용-미공증-zip-배포)하기로 했다. 당시 0.6.0 arm64 ZIP에는 실행 파일과 Go 관련 고지만 들어 있었다. 0.7.0 ZIP에는 자체 MIT 고지 `LICENSE`도 포함한다. 펌웨어는 동봉하지 않는다. |
| 펌웨어 `.b1fw` 또는 UF2 | 둘 다 같은 실행 코드를 전달한다. 무료 공개, 전자서명, 관리자와 별도 다운로드 중 어느 방식으로도 아래 권리 문제가 해소되지 않는다. |
| 직접 빌드할 코드와 설명서 | 자체 변경분의 라이선스와 포함된 타사 자료의 조건을 확인한 범위에서 제공한다. 의존성은 사용자가 원출처에서 받도록 한다. 이 프로젝트에서 타사 소스 묶음, 정적 라이브러리, 생성한 타사 수정본, 개인 백업은 게시하지 않는다. 빌드 결과의 재배포까지 허용한다고 안내하지 않는다. |

## 기존판에 실제 포함된 코드

[Keychron ZMK 고정 버전](https://github.com/Keychron/zmk/tree/c284513085c005edf5f9a52b28c8090cc6ed01d2)의 [최상위 MIT 고지](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/LICENSE)와 파일별 헤더를 대조했다. 설정에서 `CONFIG_ZMK_LAUNCHER=y`, `CONFIG_ZMK_NRF_24G_ECB=y`를 확인했다. 아래 주소는 최종 링크 맵에서 각 오브젝트의 크기가 0보다 큰 `.text` 입력 섹션 하나씩을 뽑은 예다.

| 구성 요소 | 플래시 주소 | 배포 판단에 필요한 사실 |
| --- | --- | --- |
| [dynamic_keymap.c](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/app/src/launcher/dynamic_keymap.c), [send_string.c](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/app/src/launcher/send_string.c), [mousekey.c](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/app/src/launcher/mousekey.c) | `0x90b4`, `0x9f5c`, `0xa13c` | 세 파일 모두 GPL v2 또는 그 이후 버전을 명시한다. [Launcher 디렉터리](https://github.com/Keychron/zmk/tree/c284513085c005edf5f9a52b28c8090cc6ed01d2/app/src/launcher)의 헤더에도 GPL 표기가 있다. |
| [leds.c](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/app/src/leds.c), [led_effect.h](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/app/src/led_effect.h) | `0x8130` | 두 파일에 `LicenseRef-Nordic-5-Clause`가 있다. [생성 스크립트](../firmware/zmk/vendor_hooks.py)가 LED 피드백을 추가하며 [빌드 설정](../firmware/zmk/CMakeLists.txt)이 이 수정본을 `b1_leds.c`로 컴파일한다. |
| [lib_nrf_esb_24G.a](https://github.com/Keychron/zmk/tree/c284513085c005edf5f9a52b28c8090cc6ed01d2/app/src/24G) | `0x278ac`, `0x282f4`, `0x28420`, `0x287ec` | 순서대로 `zmk_24g`, `esb_ptx`, `jetstr`, `nrf_esb`가 링크됐다. 사용자가 동글을 보유했는지와 무관하다. |

### 1. Launcher와 결합된 프로그램의 조건

**2026-12-18 추가 확인** — [Keychron이 설명하는 Launcher 웹앱](https://www.keychron.com/blogs/news/qmk-vs-via-vs-launcher)은 브라우저에서 동작한다. 키보드에서 USB HID 요청을 처리하는 `launcher.c`는 펌웨어에 들어간다. 두 프로그램이 명령을 주고받는다는 사실만으로 웹앱에 GPL이 적용된다고 판단할 수 없다. 검토한 공개 자료에서 웹앱 자체의 소스 라이선스는 확인하지 못했다.

펌웨어 쪽은 GPL을 명시한 세 파일 외에 `launcher.c` 자체도 검토해야 한다.

- [Keychron의 매크로 처리 부분](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/app/src/launcher/launcher.c#L945-L966)과 [QMK 0.22.14의 via.c](https://github.com/qmk/qmk_firmware/blob/0.22.14/quantum/via.c#L397-L418)는 공백 문자를 제외하면 22줄이 연속으로 일치한다. [QMK의 파일 헤더](https://github.com/qmk/qmk_firmware/blob/0.22.14/quantum/via.c#L1-L15)는 GPL v2 이상을 명시한다. 비교한 QMK 버전이 실제 원본인지, 별도 이용 허락이 있는지는 확인되지 않았다.
- 보관한 ELF의 디버그 정보에서 `launcher.c` 958·964행이 각각 `0x8f6c`, `0x8f7e`에 대응한다. 이를 포함하는 `raw_hid_receive` 함수의 672바이트가 배포 후보 UF2와 일치했다. 이 함수는 GPL 코드인 키맵·매크로 함수를 직접 호출한다.
- 세 파일만 교체하면 GPL 관련 검토가 끝난다고 가정하지 않는다. `launcher.c`, 관련 헤더와 다른 구현의 출처, 적용되는 라이선스 및 예외도 확인한다.

[GNU FAQ의 링크 해석](https://www.gnu.org/licenses/gpl-faq.html#GPLStaticVsDynamic)에 따라 하나의 펌웨어로 정적 링크된 전체가 GPL 적용을 받는 경우를 기준으로 검토했다. [GPL v2 제2·3·6·7조](https://www.gnu.org/licenses/old-licenses/gpl-2.0.html)와 [GPL v3 제1·5·6·10·12조](https://opensource.org/license/gpl-3-0)는 전체에 적용할 조건, 바이너리에 대응하는 소스 제공 방식, 추가 제한과 의무 충돌을 다룬다.

- 이 경우 자체 코드와 패치 공개만으로는 부족하다. 예외가 적용되지 않는 모듈의 수정 가능한 소스, 필요한 인터페이스와 빌드·설치 스크립트까지 제공할 권리와 실제 제공 방법이 필요하다. 공개 저장소 주소나 `.a`만으로 이 요건을 충족한다고 가정할 수 없다.
- [Apache 재단의 호환성 설명](https://www.apache.org/licenses/GPL-compatibility.html)에 따르면 Apache-2.0 코드를 GPL v3 프로그램에 포함할 수 있다. Launcher의 ‘또는 그 이후’ 문구 덕분에 v3를 검토할 수 있지만, Nordic의 사용 제한과 2.4GHz 소스 문제는 남는다.
- GPL v3 제6조의 설치 정보 요건은 사용자 제품의 점유·사용권 이전 등 거래 조건을 따져야 한다. 이미 보유한 키보드에 업데이트만 제공하는 상황에서 배포자 비밀키 공개를 전제하지 않는다. 비밀키는 배포물에 넣지 않는다.

### 2. Nordic 조건과 2.4GHz 라이브러리의 권리

[Nordic이 공개한 동일 식별자의 조건](https://raw.githubusercontent.com/nrfconnect/sdk-nrf/v2.3.0/LICENSE)은 일정 조건 아래 수정과 재배포를 허용한다. 소스 재배포 시 저작권·조건·면책 고지를 유지해야 한다. 제2항은 Nordic 칩을 내장한 제품이나 그 업데이트에 해당하면 바이너리 동봉 문서의 고지 의무에 예외를 둔다. nRF52840용 업데이트는 이 예외를 검토할 수 있다.

제3항은 무단 추천·홍보를, 제4항은 Nordic 칩 외 사용을 제한한다. 제5항은 이 조건으로 바이너리 형태로 제공된 소프트웨어의 역공학·디컴파일·수정·디스어셈블을 제한한다. [Nordic의 라이선스 해설](https://devzone.nordicsemi.com/nordic/nordic-blog/b/blog/posts/introducing-nordics-new-software-licensing-schemes)도 소스 재배포와 칩 제한을 구별한다. 제2항의 예외를 다른 조항까지 확대할 근거는 찾지 못했다.

#### GPL을 선택하면 공개할 수 있는 범위

**기존판에서는 Nordic 5-Clause와 GPL v2·v3를 함께 충족해 결합된 펌웨어를 배포하기 어렵다.** 2.4GHz 라이브러리를 071A 업데이트에 넣을 수 있다고 가정해도 결론은 같다. [LED 코드와 피드백을 합치는 단계](../firmware/zmk/vendor_hooks.py#L26-L34)에서 Nordic 코드가 수정되고, 이 코드와 GPL Launcher가 같은 실행 파일에 링크된다.

| 대상 | 판단 |
| --- | --- |
| 독립적으로 작성하고 권리를 보유한 세벌식 변환 소스 | 해당 부분에 GPL을 선택할 수 있다. 타사 소스와 수정본의 권리까지 바뀌지 않는다. |
| 사용자가 원출처에서 의존성을 받아 개인용으로 빌드 | [GPL v3 제2조](https://opensource.org/license/gpl-3.0)는 타인에게 전달하지 않는 제작·실행을 허용한다. Nordic 등 각 의존성의 사용 조건은 유지된다. |
| 하나의 결합 저작물로 제공하는 전체 소스 또는 완성된 UF2·`.b1fw` | 소스를 모두 제공해도 제4항의 칩 제한이 남는다. 양립 가능한 별도 허가나 구현 대체 전까지 공개를 보류한다. |

- [GPL v2 제2·6·7조](https://opensource.org/license/gpl-2.0)는 결합물 전체에 GPL을 적용하고 수령자의 권리에 추가 제한을 두지 않도록 한다. [GPL v3 제2·5·7·10·12조](https://opensource.org/license/gpl-3.0)도 같은 취지다. 제7조가 허용하는 고지 유지나 홍보 목적의 명칭 사용 제한과 달리 특정 제조사 칩에서만 사용할 의무는 허용 목록에 없다. 양쪽 의무를 동시에 지킬 수 없으면 배포할 수 없다.
- 071A가 nRF52840을 사용하므로 이 기기에서 실행할 때는 제4항을 지킬 수 있다. 그러나 수령자가 다른 칩에 이식해 사용하는 것까지 라이선스로 제한해야 하는 문제가 남는다. [QMK의 공식 검토](https://docs.qmk.fm/proprietary_libs)도 소스가 공개된 Nordic 5-Clause SDK를 하드웨어 제한이 있는 사례로 든다. 이는 다른 프로젝트의 해석이며 이 펌웨어에 대한 법적 판정은 아니다.
- GPL v3 제7조로 Nordic의 독립된 라이선스 조건을 임의로 삭제할 수 없다. 자체 코드에만 링크 예외를 추가해도 기존 Launcher 코드에는 적용되지 않는다. 해결하려면 관련 권리자에게서 필요한 범위의 별도 허가를 받거나 호환 가능한 구현을 사용해야 한다. 바이너리의 대응 소스 의무도 별도로 확인한다.

[24G의 CMakeLists.txt](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/app/src/24G/CMakeLists.txt)에 이 식별자가 있지만, 해당 디렉터리에는 빌드 설정과 `.a`만 있다. 고정 버전에서 네 오브젝트의 완전한 대응 소스, 아카이브 전체에 적용할 명시적 별도 조건, GPL과 결합할 예외를 확인하지 못했다. **아카이브 전체를 MIT 또는 Nordic 조건으로 단정하지 않는다.** 동글 기능만 제거해도 LED와 Launcher의 조건은 남는다.

### 3. 추가로 확인할 고지

- MIT 적용 부분은 저작권·허가 문구를 보존한다. [참고 설정의 고지](../firmware/zmk/config/LICENSE.reference)는 해당 설정에 한정된다.
- [Zephyr 고정 버전](https://github.com/zmkfirmware/zephyr/blob/1ae0eb5ce8adafcec993e6fb8f4eeb6f818a7772/LICENSE)에 [Keychron 패치](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/0001-esb-nrf-fix.patch)가 적용됐다. 바뀐 USB, Bluetooth 컨트롤러, 배터리 서비스 코드가 모두 링크됐다. [Apache-2.0 제4조](https://www.apache.org/licenses/LICENSE-2.0#redistribution)에 따라 라이선스 사본, 변경 표시, 관련 고지와 해당하는 NOTICE를 검토한다. [Zephyr 구성 요소별 조건](https://docs.zephyrproject.org/latest/LICENSING.html)도 구분한다.
- [nrfx_clock.c](https://github.com/zephyrproject-rtos/hal_nordic/blob/249199ec5a5c31d170659921048764e96d05cc0e/nrfx/drivers/src/nrfx_clock.c)는 BSD-3-Clause를 명시한다. 바이너리 배포 자료에 저작권·조건·면책 고지를 반영한다. Nordic 코드마다 조건이 다르다. `libgcc.a`의 런타임 예외 적용 여부와 나머지 모듈·헤더도 최종 빌드별로 확인한다.
- [펌웨어 패키지](firmware-package.md) 내부는 세 파일로 고정되어 있다. 필요한 고지와 소스 제공 안내는 실제 배포 방식에 맞춰 패키지와 함께 제공한다. 관리자 ZIP의 Go 관련 고지는 펌웨어를 다루지 않는다.

## 기존판의 공개 보류를 해제하려면

1. Keychron에 적용 라이선스, 대응 소스, 제3자의 업데이트 배포 권한, 필요한 고지와 예외의 근거를 서면으로 요청한다. Keychron의 권한이 미치지 않는 코드라면 해당 권리자의 허가나 별도 라이선스도 확인한다.
2. 전체에 걸쳐 양립 가능한 조건과 소스 제공 방법을 확보하거나, 허가가 불분명한 부분을 호환 가능한 구현으로 대체한다. 별도 허가 없이 의무를 함께 충족할 수 없다면 바이너리 공개를 계속 보류한다. Launcher 사용자 배정, LED, 무선 기능을 임의로 삭제하지 않는다.
3. 최종 후보로 링크 맵과 고지 목록을 다시 대조하고, 필요한 소스와 빌드 절차를 실제로 제공할 수 있는지 확인한다. 구현을 바꾸면 [기능 및 실물 검사](testing.md)를 다시 진행한다.

## 기존판의 근거와 재확인 방법

- 11번째 설치본의 패키지 빌드 표기는 `ea6c362f39e94113e0f5bc06ab2c25bf4630365c`다. 맵을 보관한 빌드의 `source-head`는 `8668bd2b60db01338aae5c95203d71bebaa6fefb`다. 두 커밋의 `core/`, `firmware/`, `scripts/`에 차이가 없고 패키지에서 추출한 UF2와 보관한 UF2가 일치했다. 따라서 동일 이미지의 링크 근거로 사용했다.
- UF2 SHA-256은 `00b258b65f5900ead3532d6223ac291db5021190336c5655afd852dc51e4b6f5`다. 24G 아카이브 SHA-256은 `618309d96ca333f4ad6c190e300261513bc7e8bb6d41e979d54f9884d9b315d7`다.
- [고정한 소스와 도구](../scripts/common.sh)를 기준으로 빌드별 `manifest.lock`, `.config`와 `zmk.map`을 대조한다. `Linker script and memory map` 뒤에서 실제 플래시에 배치된 `.text` 섹션과 그 크기를 확인한다. 참조 목록, `LOAD`, 폐기된 섹션, 디버그 정보만으로 포함 여부를 판단하지 않는다. 이 검토는 주요 구성 요소에 한정하며 완전한 라이선스 목록을 대신하지 않는다.
