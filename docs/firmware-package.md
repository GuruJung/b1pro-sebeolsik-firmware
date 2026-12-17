# .b1fw v1과 배포자 서명

배포용 release, 개발용 development, 개인 백업 backup을 구분한다. 모두 ZIP_STORED로 manifest.json 및 firmware.uf2를 순서대로 담고 release에만 64바이트 manifest.sig를 추가한다. 작성기와 같은 고정 헤더·순서와 UTF-8 JSON 정렬 형식을 사용한다. 파일을 풀거나 다시 압축하면 검사를 통과하지 못한다.

- manifest에는 장치 프로파일, 펌웨어 종류와 버전, 시작 주소와 끝 주소(제외), 블록 수, 파일 길이와 SHA-256을 기록한다. 예측한 버전을 쓰지 않는다. 빌드는 소스 커밋, 백업은 Board-ID와 원본 종류를 기록한다. 시간은 UTC다.
- release는 신뢰하는 공개키로 manifest 원본 바이트에 대한 Ed25519 서명을 확인한다. CLI가 독립적으로 계산한 실제 UF2 정보와 명세가 일치해야 한다. 공개키와 서명 개인키의 배포 경로를 분리한다.
- backup은 같은 Board-ID 및 사양으로 제한하고 앱 코드 전 영역을 요구한다. 개인 백업의 출처를 인증하지 못하므로 사용자가 직접 만든 파일만 허용한다. 해시와 파일을 함께 바꾸는 공격을 막지 못한다.
- 일반 UF2는 512바이트 블록당 256바이트를 담고 0x1000부터 연속이어야 한다. CURRENT.UF2는 두 번 읽어 대조하고 전체 코드 구간 [0x1000, 0xD4000)을 확보한다. 헤더와 패딩을 다시 만들고 코드 외 영역은 버린다. Family ID 0xADA52840, 071A 디스크립터, 초기 스택과 리셋 벡터를 확인한다. 다른 블록 체계나 일부 영역만 제공하는 부트로더는 거부한다.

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

OpenSSL 3을 사용한다. 비밀키는 암호화되지 않은 PKCS#8 PEM이므로 접근을 제한하고 오프라인에 보관한다. 공개키 32바이트만 지문 확인 후 저장소에 등록하고 CLI를 다시 빌드한다. 이 저장소에는 초기 배포 키가 없다. 키를 교체할 때 CLI도 새 공개키로 다시 배포해야 한다.

```bash
# 키 없이 실행하면 development 패키지를 만든다.
bash scripts/build-firmware.sh sebeolsik390
# 확인된 소스와 깨끗한 체크아웃에서만 서명한다.
B1FW_SIGNING_KEY="$HOME/.b1pro-release.pem" bash scripts/build-firmware.sh sebeolsik390
# 기존 11번째 설치본은 기록된 파일 해시와 일치할 때만 변환할 수 있다.
B1FW_SIGNING_KEY="$HOME/.b1pro-release.pem" python3 scripts/package-firmware.py --legacy .local/previous.uf2
```

산출물은 build/ 아래에 둔다. 서명용 키를 Docker, 공개 CI, 시험용 가상 장치로 넘기지 않는다. CLI는 development 패키지의 검사만 허용한다. 단독 UF2는 기록할 수 없다. 재배포 권한과 실기 검증이 확보되기 전에는 공개하지 않는다.
