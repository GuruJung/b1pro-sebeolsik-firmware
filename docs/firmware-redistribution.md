# B1 Pro 071A 펌웨어 재배포 검토

## 배포판 공개 후보 검사 · 2026-12-19

**두 판 모두 공개 보류.** [MIT License](../LICENSE)는 권리를 보유한 자체 코드에 적용한다. Launcher 소스를 제거해도 외부 코드와 완성된 펌웨어의 배포 권리는 별도 검토 대상이다. CLI 0.7.0 ZIP에 넣는 자체 `LICENSE`와 Go 관련 `THIRD-PARTY-NOTICES.txt`는 관리자용이다.

### 배포판 검토 결론

검토 대상은 [Mac과 Parallels Windows에서 시험한 배포판](release-checks.md#시험에-사용한-빌드)이다. 검증 커밋 `18b8e7e`와 통합 커밋 `0c2111d`의 소스 트리가 같다. 배포판 UF2의 SHA-256은 `50b2535457606dba28b58e2279fbe266ce51492121afd8f8b4d8c4b018244ec1`이다.

빌드 입력 918개와 플래시에 배치된 라이브러리 오브젝트 272개를 대조했다. 이 빌드에서는 기존판의 GPL Launcher 구현을 Nordic 코드와 함께 링크하지 않았고 Launcher 전용 USB 인터페이스도 제외했다. 사전 컴파일된 2.4GHz 라이브러리 내부의 코드 출처는 미확인이다. `review.json`에는 검토 대기, 고지 누락, 빌드 범위 미승인 항목이 남아 있다.

| 구분 | 공개 전 남은 조건 |
|---|---|
| 2.4GHz 라이브러리 | [Keychron README](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/README.md)와 [24G 빌드 파일](https://github.com/Keychron/zmk/blob/c284513085c005edf5f9a52b28c8090cc6ed01d2/app/src/24G/CMakeLists.txt)만으로는 네 오브젝트 전체의 적용 조건이 명확하지 않다. 제3자가 071A용 업데이트에 포함해 재배포할 수 있는 근거와 필요한 고지를 확인한다. |
| Nordic LED·Keychron 패치·GCC | LED의 [Nordic 5-Clause](https://github.com/nrfconnect/sdk-nrf/blob/main/LICENSE) 준수, Zephyr 패치의 적용 조건과 변경 표시, 링크된 런타임에 대한 [GCC 예외](https://github.com/gcc-mirror/gcc/blob/releases/gcc-12.1.0/COPYING.RUNTIME) 적용 근거를 기록한다. |
| 타사 고지 | ZMK·Zephyr·Nordic HAL·CMSIS·TinyCrypt의 파일별 조건에 맞춰 고지를 완성한다. TinyCrypt의 ECC 파일은 Kenneth MacKay와 Intel 양쪽 고지를 포함한다. |

### 실제 빌드와 검토 목록

[의존성 목록](../firmware/dependencies.json)의 `west`는 원출처, 경로, 프로젝트 이름과 고정 리비전을 담는다. manifest에만 있는 저장소와 실제 컴파일·링크 입력을 구분한다. 빌드 중 [감사 도구](../scripts/firmware_audit.py)가 아래 자료를 `build/standalone/`에 남긴다.

| 자료 | 확인하는 내용 |
|---|---|
| `inventory.json` | 컴파일 명령, Ninja·장치 트리·링커 의존성, 링크 맵의 입력 파일별 SHA-256과 도구 버전. 컨테이너 경로를 사용하며 로컬에만 보관한다. |
| `zephyr.dts.d`, `linker.cmd.dep` | 보드·실드의 키맵, 오버레이, 장치 트리, 헤더와 링커 스크립트 등 전처리 입력. 각 경로를 정규화하고 실제 파일의 해시를 inventory와 대조한다. |
| `build-record.sha256` | 커밋·작업 트리 상태, UF2와 해시 기록, 설정과 inventory의 일치 여부. inventory는 ELF, 맵, DTS, 설정, 명령, 헤더 의존성, manifest, UF2와 연결된다. |
| `review.json` | 검토 범위와 판정 사유. 입력을 구성 요소별로 나누고 경로와 내용 해시를 함께 대조한다. 플래시 범위에 배치된 아카이브 멤버 집합의 개수와 해시도 기록한다. |

`LOAD`와 헤더 목록은 보수적으로 검토 범위에 넣는다. 실제 링크 여부는 최종 맵의 플래시 배치, 소스와 파일별 고지를 함께 검토한다. [생성기](../firmware/standalone/generate.py)가 바꾼 부분과 Launcher 디렉터리 밖에 남을 수 있는 파생 코드도 확인한다.

- Keychron ZMK 및 Zephyr의 최상위 고지만으로 파일별 검토를 마칠 수 없다. LED와 Nordic HAL·MDK, CMSIS, TinyCrypt, 제조사 패치, 생성 소스와 링크 결과를 대조한다.
- 변경하지 않은 2.4GHz 아카이브의 `via_worker`는 두 콜백을 요구한다. 배포판은 [거부 횟수만 세는 코드](../firmware/standalone/reject.c)의 SHA-256, 컴파일 출처, 두 함수의 링크 위치와 ELF 심볼을 검사한다. 이 구현에는 Launcher 요청 처리나 전송·저장 기능이 없다. 아카이브 내부 구현과 재배포 권리는 확인되지 않았다.
- [빌드 이미지](../scripts/common.sh)의 식별자와 west·CMake·Ninja·Python 버전을 기록한다. Zephyr SDK 0.15.2 헤더와 GCC 12.1.0의 `libgcc.a`는 펌웨어 입력으로 따로 검토한다. `libgcc.a`, 2.4GHz 아카이브, Zephyr 패치와 적용 트리의 고정값을 확인한다. 참고 프로젝트와 빌드 전용 도구의 고지는 펌웨어에 포함하는 고지와 구분한다.

### 개발 빌드와 공개 후보

```bash
unset B1FW_SIGNING_KEY
bash scripts/build-firmware.sh standalone
python3 scripts/firmware_audit.py check
# 공개 후보 사전 검사. 미검토 항목이 남아 있는 현재는 종료 코드 1이다.
python3 scripts/firmware_audit.py release
```

기술 검사에 필요한 증거가 없거나 다른 빌드와 섞였거나 금지된 Launcher 구현이 발견되면 개발 빌드도 중단한다. 미검토 권리와 고지 누락은 개발용 결과에 표시한다. 공개 후보에는 모든 사용 구성 요소의 라이선스·검토 근거·원문 고지와 해시를 검토해 등록해야 한다. 검토자가 확정한 범위의 `scope_sha256`만 `reviewed_scope_sha256`에 기록한다. 범위 변경 시 다시 검토한다. 목록 자체를 바꾸는 경우도 독립적으로 검토한다.

배포판 패키지를 만들 때 서명 여부와 관계없이 기술 검사를 다시 실행한다. 감사 출력 경로에 심볼릭 링크나 하드 링크가 있으면 기록을 중단한다. 공개 후보에는 권리와 고지 검사도 적용한다. 실패하면 이전 후보의 고지와 감사 보고서를 재사용하지 않는다. 통과한 후보는 `build/b1pro-071a-standalone.b1fw`와 같은 위치에 자체 MIT 고지와 사용한 구성 요소의 고지를 담은 `.notices.txt`, 소스 커밋·검토 목록·증거·UF2·패키지·고지 해시를 연결한 `.audit.json`을 둔다. 배포용 패키지 내부는 기존 세 파일을 유지한다.

Mac과 Parallels Windows에서는 별도 시험 키로 서명한 로컬 시험본을 설치하고 기존판을 복원했다. 일반 관리자는 시험 서명을 거부했다. [두 환경의 사후 코드 대조](release-checks.md)는 이 시험본의 기록 결과만 확인한다.

정식 배포 키를 사용한 배포판 서명과 그 후보의 실물 검증은 보류 중이다. 권리와 고지 검사를 통과한 뒤에도 [최종 후보의 설치·복원과 공개 승인](release-checks.md#배포-조건)을 별도로 확인한다.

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
