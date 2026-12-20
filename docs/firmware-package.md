# .b1fw v1과 배포자 서명

배포용 release, 개발용 development, 개인 백업 backup을 구분한다. 모두 ZIP_STORED로 manifest.json 및 firmware.uf2를 순서대로 담고 release에만 64바이트 manifest.sig를 추가한다. 작성기와 같은 고정 헤더·순서와 UTF-8 JSON 정렬 형식을 사용한다. 파일을 풀거나 다시 압축하면 검사를 통과하지 못한다.

- manifest에는 장치 프로파일, 펌웨어 종류와 버전, 시작 주소와 끝 주소(제외), 블록 수, 파일 길이와 SHA-256을 기록한다. 예측한 버전을 쓰지 않는다. 빌드는 소스 커밋, 백업은 Board-ID와 원본 종류를 기록한다. 시간은 UTC다.
- release는 신뢰하는 공개키로 manifest 원본 바이트에 대한 Ed25519 서명을 확인한다. CLI가 독립적으로 계산한 실제 UF2 정보와 명세가 일치해야 한다. 공개키와 서명 개인키의 배포 경로를 분리한다.
- development는 서명과 공개키 없이 사양, 실제 UF2 블록과 주소, SHA-256을 검사한다. 버전이 없는 파일도 허용한다. 무결성 검사는 제작자나 안전성을 보증하지 않는다. 신뢰하는 소스에서 직접 만든 파일만 사용한다.
- backup은 같은 Board-ID 및 사양으로 제한하고 앱 코드 전 영역을 요구한다. 개인 백업의 출처를 인증하지 못하므로 사용자가 직접 만든 파일만 허용한다. 해시와 파일을 함께 바꾸는 공격을 막지 못한다.
- 일반 UF2는 512바이트 블록당 256바이트를 담고 0x1000부터 연속이어야 한다. CURRENT.UF2는 두 번 읽어 대조하고 전체 코드 구간 [0x1000, 0xD4000)을 확보한다. 헤더와 패딩을 다시 만들고 코드 외 영역은 버린다. Family ID 0xADA52840, 071A 디스크립터, 초기 스택과 리셋 벡터를 확인한다. 다른 블록 체계나 일부 영역만 제공하는 부트로더는 거부한다.

### 판과 용도

`device.variant`는 항상 `n-version`이다. `firmware.variant`는 release와 development에서 기존판 `sebeolsik390` 또는 배포판 `sebeolsik390-standalone`이다. backup은 `snapshot`만 허용한다. 1.0.0 정식 배포판은 서명 전에 `firmware.version`에 `1.0.0`을 기록한다. 기존판 `1.0.2-ZK`와 개발용·백업의 버전 처리 방식은 유지한다. 이 값은 기기에서 읽어 온 설치 버전이 아니다. CLI 0.7.0 이전 관리자는 배포판을 거부한다. 파일명 변경으로 판이나 용도가 바뀌지 않는다. 기존판과 백업은 양방향 v1 호환을 유지한다.

`verify`는 세 용도를 모두 검사한다. 정식 설치(`install`)는 release, [개발용 설치](developer-guide.md#개발용-펌웨어-설치)(`install-dev`)는 development, 복원(`restore`)은 backup만 받는다. 서명 검사에 실패한 release를 development로 처리하지 않는다. `baseline`과 단독 UF2는 설치 대상에서 제외한다.

### 071A에서 확인한 읽기 전용 형식

실물의 `CURRENT.UF2`는 Family ID `0x239A0029`와 주소 구간 `[0x1000, 0xEA000)`을 사용했다. 이 조합은 읽기 전용 스냅샷에서만 3,728개 블록 전체의 ID와 주소가 일치하는 경우 허용한다. 071A 디스크립터와 실행 벡터를 검증하고 `0xD4000`부터는 버린다. 저장용 UF2는 기존 `0xADA52840`으로 다시 구성한다. 설치·복원 패키지 내부에는 다른 ID를 허용하지 않는다.

## 기존 펌웨어 ZIP 재사용

관리자와 펌웨어는 독립적으로 버전을 관리한다. 관리자 1.1.0과 함께 배포하는 펌웨어는 `v1.0.0`의 `b1pro-sebeolsik390-1.0.0.zip` 그대로다. 서명된 파일의 `firmware.version`은 `1.0.0`, 빌드 커밋은 `a594f1c00191325f3ea3a1e6a99129bbfaf257fd`다. [원본 검증](desktop-build.md#기존-펌웨어-검증)과 [조립 및 재검증](desktop-build.md#로컬-조립과-재검증)만 수행한다. 아래 키 생성·빌드·서명 절차를 다시 실행하지 않는다.

## 개발자 작업

[빌드 환경](desktop-build.md)의 Python을 사용한다. 최초 키 등록 시 신뢰하는 개발자 Mac의 저장소 외부 보안 폴더에 전용 Ed25519 비밀키를 생성한다. 기존 키가 있으면 다시 만들지 않는다. 아래 예시는 새 키 경로와 공개키 경로 모두 비어 있을 때만 실행한다.

```bash
(
  set -euC
  umask 077
  key="$HOME/.b1pro-release.pem"
  openssl genpkey -algorithm Ed25519 > "$key"
  python3 - "$key" <<'PY'
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from pathlib import Path
import sys
key = load_pem_private_key(Path(sys.argv[1]).read_bytes(), password=None)
with Path("b1fw/profiles/release.pub").open("xb") as f:
    f.write(key.public_key().public_bytes_raw())
PY
)
```

OpenSSL 3을 사용한다. 비밀키는 암호화되지 않은 PKCS#8 PEM이므로 접근을 제한하고 오프라인에 보관한다. 공개키 32바이트만 지문 확인 후 저장소에 등록하고 CLI를 다시 빌드한다. 현재 등록한 원시 공개키 파일의 SHA-256은 `c1b2900267fe46aa9d4729de25d14da4abf53679dc182f61b0ed10cc46a184fb`다. 키를 교체할 때 CLI도 새 공개키로 다시 배포해야 한다.

```bash
# 키 없이 실행하면 development 패키지를 만든다.
unset B1FW_SIGNING_KEY
bash scripts/build-firmware.sh standalone
bash scripts/build-firmware.sh sebeolsik390
```

### 펌웨어 1.0.0 서명 절차

기존판의 `--build`와 `--legacy`는 공개 범위에서 제외한다. 배포판은 [의존성 검토](firmware-redistribution.md), [공개 조건](release-checks.md#배포-조건)과 최종 커밋의 [검사](testing.md)를 먼저 확인한다. `python3 scripts/firmware_audit.py check`만으로 승인하지 않는다. `build/standalone/review.json`의 문제 0건과 `python3 scripts/firmware_audit.py release` 성공을 모두 요구한다. 새 UF2를 보관한 시험본과 바이트 단위로 대조한다.

모든 선행 검사를 마친 깨끗한 최종 커밋에서 기존 키와 등록된 공개키의 일치를 확인하고 아래 한 프로세스에만 저장소 밖의 키 경로를 전달한다. `key`는 신뢰하는 로컬 환경에서만 지정하고 키와 경로는 출력하지 않는다.

```bash
B1FW_SIGNING_KEY="$key" python3 scripts/package-firmware.py --standalone
```

서명 직후 `build/b1pro-071a-standalone`의 `.b1fw`, `.notices.txt`, `.audit.json`을 읽기 전용으로 대조한다. 서명 후 `preflight`를 다시 실행하면 고지와 감사 결과가 무효화된다. [당시 배포 조립과 재검증](https://github.com/GuruJung/b1pro-sebeolsik-firmware/blob/v1.0.0/docs/desktop-build.md#정식-배포-전에-확인할-사항)에서 서명, 커밋과 UF2를 재확인한다. 바깥 `b1pro-sebeolsik390-1.0.0.zip`에는 `b1pro-071a-standalone.b1fw`와 `b1pro-071a-standalone.notices.txt`만 넣는다. 감사 결과와 원시 UF2는 공개하지 않는다.

산출물은 build/ 아래에 둔다. 서명용 키를 Docker, 공개 CI, 시험용 가상 장치로 넘기지 않는다. [재배포 권한](firmware-redistribution.md)과 실기 검증이 확보되기 전에는 공개하지 않는다.

## 설치 전후 백업을 파일로 대조하기

개발용 Python 환경에서 다음 명령으로 서명된 설치 패키지와 설치 전후의 백업을 비교한다. `--release`는 서명된 정식 파일 전용이며 미서명 개발용 패키지를 받지 않는다. 예시 파일명은 각자 보관한 파일에 맞춘다. 실제 USB 장치에 접근하거나 펌웨어를 기록하지 않는다.

```bash
python3 -m b1fw.readback --release release.b1fw --before before.b1fw --after after.b1fw
```

공개키로 서명을 확인하고 두 백업의 형식, 시각 순서, Board-ID, 앱 본문 및 나머지 코드 영역을 대조한다. 두 백업은 같은 기기에서 따로 만든 파일이어야 한다. 개인 백업에는 출처 서명이 없고 Board-ID로 개별 기기를 구별할 수 없다. 시계 설정이 달라 시각 순서가 맞지 않으면 판정을 중단한다. 앱이 원래부터 같았다면 일치 결과만으로 새로 기록됐음을 증명할 수 없다. 이 검사는 설치 명령의 종료 코드를 변경하지 않는다.

복원 시험에서는 본인이 만든 원본 백업, 복원 직전 백업, 복원 직후 백업 순으로 비교한다. 복원 명령은 직전 백업을 자동으로 만들지 않는다. 검증용 백업은 별도 읽기 전용 작업으로 확보한다.

```bash
python3 -m b1fw.readback --restore-source original.b1fw --before before-restore.b1fw --after after-restore.b1fw
```

세 백업의 무결성, 생성 순서와 Board-ID를 확인하고 복원 후 코드 영역 전체가 원본과 같은지 검사한다. 이미 원본과 같았는지도 구별한다. 이 대조로 키맵과 페어링의 보존 여부를 확인할 수 없다.
