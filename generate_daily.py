# -*- coding: utf-8 -*-
"""
여자 연예인 관리(몸매/피부/루틴) 최신 기사 수집 → 이슈형 바이럴 X 초안 10개 생성
매일 아침 8:00 KST, GitHub Actions에서 실행
- 수집: Google News RSS (API 키 불필요)
- 생성: Claude API (ANTHROPIC_API_KEY 시크릿 필요)
- 출력: output/YYYY-MM-DD.md + output/latest.md (복붙용)
- 게시는 수동(휴먼 인 더 루프) — X 자동화 정책 준수
"""

import os
import re
import sys
import json
import html
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from xml.etree import ElementTree

KST = timezone(timedelta(hours=9))
TODAY = datetime.now(KST)
DATE_STR = TODAY.strftime("%Y-%m-%d")

# ── 수집 설정 ─────────────────────────────────────────────────────
QUERIES = [
    "여배우 몸매 비결 공개",
    "여자 아이돌 다이어트 루틴 밝혀",
    "피부 관리 비결 공개 유튜브",
    "운동 루틴 공개 인스타",
    "동안 비결 밝혀",
    "자기관리 루틴 공개",
]
MAX_AGE_DAYS = 4          # 최근 N일 기사만
MAX_ARTICLES = 25         # Claude에 넘길 최대 기사 수

# 극단 다이어트 미화 방지: 이런 키워드 중심 기사는 제외
BLOCK_WORDS = ["헌혈", "절식", "단식", "굶", "변비약", "먹토", "프로아나"]


def fetch_rss(query: str) -> list[dict]:
    q = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={q}&hl=ko&gl=KR&ceid=KR:ko"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            xml = r.read()
    except Exception as e:
        print(f"[warn] RSS 실패: {query} ({e})", file=sys.stderr)
        return []

    items = []
    root = ElementTree.fromstring(xml)
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        pub = (it.findtext("pubDate") or "").strip()
        source_el = it.find("{https://news.google.com/rss}source")
        source = source_el.text.strip() if source_el is not None and source_el.text else ""
        try:
            dt = datetime.strptime(pub, "%a, %d %b %Y %H:%M:%S %Z").replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        items.append({"title": html.unescape(title), "link": link,
                      "source": source, "published": dt})
    return items


def collect() -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)
    seen_titles = set()
    articles = []
    for q in QUERIES:
        for a in fetch_rss(q):
            if a["published"] < cutoff:
                continue
            if any(b in a["title"] for b in BLOCK_WORDS):
                continue
            key = re.sub(r"\s+", "", a["title"])[:30]
            if key in seen_titles:
                continue
            seen_titles.add(key)
            articles.append(a)
    articles.sort(key=lambda x: x["published"], reverse=True)
    return articles[:MAX_ARTICLES]


# ── 생성 ─────────────────────────────────────────────────────
SYSTEM_PROMPT = """당신은 한국 X(트위터) 연예 이슈 계정의 카피라이터다.
아래 규칙을 반드시 지켜서, 제공된 최신 기사 목록에서 좋은 소재 10개를 골라
바로 복사-붙여넣기 가능한 이슈형 바이럴 글 10개를 작성하라.

[필수 규칙]
1. 기사 제목에 명시된 사실만 사용한다. 제목에 없는 내용을 추측·창작하지 않는다.
2. 각 글 말미에 반드시 "📌출처: 매체명 (날짜)" + 기사 링크를 넣는다.
3. 한 글은 공백 포함 260자 이내(링크 제외). 훅 1줄 → 핵심 1-2줄 → 여운/질문 1줄 구조.
4. 직접 인용은 기사 제목에 있는 짧은 표현만, 글당 1회 이내.
5. 극단적 다이어트(굶기, 절식 등)를 미화하거나 따라하도록 유도하지 않는다.
   해당 소재는 '건강 관리가 대세'라는 관점으로만 다룬다.
6. 외모 평가·품평 표현("몸매 미쳤다" 등) 대신 '루틴/습관/비결' 중심으로 쓴다.
7. 남성 연예인 기사는 제외한다.
8. 소재가 10개 미만이면 있는 만큼만 쓰고, 마지막에 "오늘 소재 N개"라고 명시한다.

[출력 형식]
각 글을 "---"로 구분된 마크다운 블록으로 출력한다. 다른 설명은 붙이지 않는다."""


def build_user_prompt(articles: list[dict]) -> str:
    lines = [f"오늘 날짜: {DATE_STR} (KST)\n최근 {MAX_AGE_DAYS}일 기사 목록:\n"]
    for i, a in enumerate(articles, 1):
        d = a["published"].astimezone(KST).strftime("%Y.%m.%d")
        lines.append(f"{i}. [{a['source']}] {a['title']} ({d})\n   {a['link']}")
    lines.append("\n위 목록에서 10개를 골라 규칙대로 작성하라.")
    return "\n".join(lines)


def call_claude(system: str, user: str) -> str:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise SystemExit("ANTHROPIC_API_KEY 환경변수(시크릿)가 없습니다.")
    body = json.dumps({
        "model": "claude-sonnet-4-6",
        "max_tokens": 4000,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }).encode()
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read())
    return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")


def main():
    articles = collect()
    print(f"[info] 수집된 기사: {len(articles)}개")
    if not articles:
        raise SystemExit("최근 기사가 없습니다. QUERIES/MAX_AGE_DAYS를 조정하세요.")

    result = call_claude(SYSTEM_PROMPT, build_user_prompt(articles))

    header = (
        f"# 오늘의 바이럴 초안 — {DATE_STR}\n\n"
        f"> 자동 생성 초안입니다. **게시 전 원문 기사 확인 후 수동 게시**하세요.\n"
        f"> (X 자동화 정책 준수 · 사실 검증 · 초상권 주의)\n\n---\n\n"
    )
    os.makedirs("output", exist_ok=True)
    for path in (f"output/{DATE_STR}.md", "output/latest.md"):
        with open(path, "w", encoding="utf-8") as f:
            f.write(header + result.strip() + "\n")
    print(f"[done] output/{DATE_STR}.md 저장 완료")


if __name__ == "__main__":
    main()
