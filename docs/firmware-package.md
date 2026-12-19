# .b1fw v1과 배포자 서명

배포용 release, 개발용 development, 개인 백업 backup을 구분한다. 모두 ZIP_STORED로 manifest.json 및 firmware.uf2를 순서대로 담고 release에만 64바이트 manifest.sig를 추가한다. 작성기와 같은 고정 헤더·순서와 UTF-8 JSON 정렬 형식을 사용한다. 파일을 풀거나 다시 압축하면 검사를 통과하지 못한다.

- manifest에는 장치 프로파일, 펌웨어 종류와 버전, 시작 주소와 끝 주소(제외), 블록 수, 파일 길이와 SHA-256을 기록한다. 예측한 버전을 쓰지 않는다. 빌드는 소스 커밋, 백업은 Board-ID와 원본 종류를 기록한다. 시간은 UTC다.
- release는 신뢰하는 공개키로 manifest 원본 바이트에 대한 Ed25519 서명을 확인한다. CLI가 독립적으로 계산한 실제 UF2 정보와 명세가 일치해야 한다. 공개키와 서명 개인키의 배포 경로를 분리한다.
- backup은 같은 Board-ID 및 사양으로 제한하고 앱 코드 전 영역을 요구한다. 개인 백업의 출처를 인증하지 못하므로 사용자가 직접 만든 파일만 허용한다. 해시와 파일을 함께 바꾸는 공격을 막지 못한다.
- 일반 UF2는 512바이트 블록당 256바이트를 담고 0x1000부터 연속이어야 한다. CURRENT.UF2는 두 번 읽어 대조하고 전체 코드 구간 [0x1000, 0xD4000)을 확보한다. 헤더와 패딩을 다시 만들고 코드 외 영역은 버린다. Family ID 0xADA52840, 071A 디스크립터, 초기 스택과 리셋 벡터를 확인한다. 다른 블록 체계나 일부 영역만 제공하는 부트로더는 거부한다.

### 판과 용도

`device.variant`는 항상 `n-version`이다. `firmware.variant`는 release와 development에서 기존판 `sebeolsik390` 또는 배포판 `sebeolsik390-standalone`이다. backup은 `snapshot`만 허용한다. CLI 0.7.0 이전 관리자는 배포판을 거부한다. 파일명 변경으로 판이나 용도가 바뀌지 않는다. 기존판과 백업은 양방향 v1 호환을 유지한다.

### 071A에서 확인한 읽기 전용 형식

실물의 `CURRENT.UF2`는 Family ID `0x239A0029`와 주소 구간 `[0x1000, 0xEA000)`을 사용했다. 이 조합은 읽기 전용 스냅샷에서만 3,728개 블록 전체의 ID와 주소가 일치하는 경우 허용한다. 071A 디스크립터와 실행 벡터를 검증하고 `0xD4000`부터는 버린다. 저장용 UF2는 기존 `0xADA52840`으로 다시 구성한다. 설치·복원 패키지 내부에는 다른 ID를 허용하지 않는다.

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
# 확인된 소스와 깨끗한 체크아웃에서만 서명한다.
B1FW_SIGNING_KEY="$HOME/.b1pro-release.pem" bash scripts/build-firmware.sh sebeolsik390
# 기존 11번째 설치본은 기록된 파일 해시와 일치할 때만 변환할 수 있다.
B1FW_SIGNING_KEY="$HOME/.b1pro-release.pem" python3 scripts/package-firmware.py --legacy .local/previous.uf2
```

빌드 후 기존판은 `--build`, 배포판은 `--standalone`으로 `scripts/package-firmware.py`를 호출한다. `--legacy`는 기존판 과거 이미지 전용이다. 배포판은 현재 [의존성 검토](firmware-redistribution.md)가 끝나지 않아 서명이 차단된다. 시험용 실물 설치가 필요하다면 먼저 권리 근거와 별도 승인 절차를 재검토한다. 고지는 패키지 외부에 제공한다.

산출물은 build/ 아래에 둔다. 서명용 키를 Docker, 공개 CI, 시험용 가상 장치로 넘기지 않는다. CLI는 development 패키지의 검사만 허용한다. 단독 UF2는 기록할 수 없다. [재배포 권한](firmware-redistribution.md)과 실기 검증이 확보되기 전에는 공개하지 않는다.

## 설치 전후 백업을 파일로 대조하기

개발용 Python 환경에서 다음 명령으로 서명된 설치 패키지와 설치 전후의 백업을 비교한다. 예시 파일명은 각자 보관한 파일에 맞춘다. 실제 USB 장치에 접근하거나 펌웨어를 기록하지 않는다.

```bash
python3 -m b1fw.readback --release release.b1fw --before before.b1fw --after after.b1fw
```

공개키로 서명을 확인하고 두 백업의 형식, 시각 순서, Board-ID, 앱 본문 및 나머지 코드 영역을 대조한다. 두 백업은 같은 기기에서 따로 만든 파일이어야 한다. 개인 백업에는 출처 서명이 없고 Board-ID로 개별 기기를 구별할 수 없다. 시계 설정이 달라 시각 순서가 맞지 않으면 판정을 중단한다. 앱이 원래부터 같았다면 일치 결과만으로 새로 기록됐음을 증명할 수 없다. 이 검사는 설치 명령의 종료 코드를 변경하지 않는다.

복원 시험에서는 본인이 만든 원본 백업, 복원 직전 백업, 복원 직후 백업 순으로 비교한다. 복원 명령은 직전 백업을 자동으로 만들지 않는다. 검증용 백업은 별도 읽기 전용 작업으로 확보한다.

```bash
python3 -m b1fw.readback --restore-source original.b1fw --before before-restore.b1fw --after after-restore.b1fw
```

세 백업의 무결성, 생성 순서와 Board-ID를 확인하고 복원 후 코드 영역 전체가 원본과 같은지 검사한다. 이미 원본과 같았는지도 구별한다. 이 대조로 키맵과 페어링의 보존 여부를 확인할 수 없다.
