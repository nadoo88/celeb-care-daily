# celeb-care-daily

여자 연예인 관리(몸매/피부/루틴) **최신 기사만** 수집해서
매일 아침 **8:00 KST**에 이슈형 바이럴 X 초안 10개를 자동 생성합니다.

- 수집: Google News RSS (키 불필요, 최근 4일 기사만)
- 생성: Claude API (`claude-sonnet-4-6`)
- 결과: `output/latest.md` — 복붙용 초안 10개 + 출처 링크
- 게시: **수동** (초안 확인 → 원문 체크 → 직접 게시)

## 설정 (1회, 약 3분)

1. GitHub에 새 repo 생성 (예: `nadoo88/celeb-care-daily`) 후 이 파일들 업로드
2. repo → Settings → Secrets and variables → Actions → **New repository secret**
   - Name: `ANTHROPIC_API_KEY`
   - Value: console.anthropic.com에서 발급한 API 키
3. Actions 탭 → `daily-viral-draft` → **Run workflow**로 즉시 테스트
4. 이후 매일 아침 8시(KST) 자동 실행 → `output/latest.md` 확인

## 안전장치 (내장)

- 기사 제목에 명시된 사실만 사용 (추측·창작 금지 프롬프트)
- 모든 글에 출처(매체명+날짜+링크) 강제
- 극단 다이어트 키워드(헌혈/절식/단식 등) 기사 자동 제외
- 외모 품평 표현 금지, '루틴/습관' 관점만
- 자동 게시 없음 → X 자동화 정책 위반 리스크 차단

## 커스터마이즈

`generate_daily.py` 상단:
- `QUERIES`: 검색어 추가/수정
- `MAX_AGE_DAYS`: 수집 기간 (기본 4일)
- `SYSTEM_PROMPT`: 문체·글자수·구조 조정

## 참고

- GitHub Actions cron은 몇 분 지연될 수 있습니다 (보통 8:00~8:15 사이 실행)
- API 비용: 1회 실행당 약 $0.01~0.03 수준
