# 오늘의 3대 처방

운동 전 피로도 설문 다섯 문항으로 그날의 **스쿼트 · 벤치프레스 · 데드리프트** 무게와 세트를 정해 주는 자기조절 근력 훈련 웹앱입니다. 휴대폰 홈 화면에 설치해 쓰는 웹앱(PWA)이고, 오프라인에서도 동작합니다.

- **오늘**: 피로도 입력 → 종목·모드 선택 → 워밍업·탑세트·백오프·보조운동을 세트 단위로 기록, 휴식 타이머
- **주간**: 4주 축적 + 1주 디로드 블록, 종목별 주간 ≥80% 세트, 등·어깨 균형
- **기록**: 월간 달력, 주별 세트, 추정 1RM 추이, 피로도와 수행의 관계, 세션 수정
- **설정**: 기준 1RM, 1RM 추정 계산기, 보유 원판, 보조운동 이름 정리, 백업·복원

기록은 이 기기의 브라우저에만 저장됩니다. 서버로 보내지 않습니다.

## 배포 — Cloudflare

`site` 폴더가 사이트 전체입니다. Cloudflare 대시보드의 **Workers & Pages → Create application → Get started → Drag and drop your files**에 `site` 폴더를 끌어다 놓으면 `https://<프로젝트 이름>.<계정 이름>.workers.dev`로 열립니다. 새 버전은 프로젝트(`sbd3`)의 **New deployment**로 올립니다.

자세한 순서와 다른 주소(예: Netlify)에서 기록을 옮기는 방법은 [docs/배포-Cloudflare.md](docs/배포-Cloudflare.md)에 있습니다.

## 개발

앱 원본은 `prescription.html` 한 파일입니다. `site/index.html`은 `build.py`가 만듭니다.

```bash
python3 -m pip install -r tests/requirements.txt
python3 -m playwright install chromium

python3 build.py                              # site/index.html 생성
python3 tests/e2e.py                          # 회귀 테스트
RX_APP=site/index.html python3 tests/e2e.py   # 빌드 결과물 테스트
python3 tools/package.py                      # 배포용 압축 파일(dist/)
```

배포할 때는 `site/sw.js`의 `VERSION`을 올려야 이미 설치한 기기에도 새 버전이 반영됩니다. 작업 규칙과 확정된 설계 결정은 [CLAUDE.md](CLAUDE.md)에 정리되어 있습니다.

## 주의

이 앱의 무게는 출발점입니다. 통증이 있거나 자세가 무너지면 처방을 무시하고 중단하십시오. 의료적 조언이 아닙니다. 추정 1RM은 개인차가 큰 계산값입니다.
