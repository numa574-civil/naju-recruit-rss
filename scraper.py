Python
import re
from datetime import datetime, timezone, timedelta
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
from feedgen.feed import FeedGenerator

TARGET_URL = "https://www.naju.go.kr/www/administration/notice/recruit_news_new"
KST = timezone(timedelta(hours=9))


def fetch_notices():
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "ko-KR,ko;q=0.9",
    }
    resp = requests.get(TARGET_URL, headers=headers, timeout=20)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding or "utf-8"

    soup = BeautifulSoup(resp.text, "html.parser")
    items = []
    seen_links = set()

    # 게시판 테이블 행(tr) 순회
    rows = soup.select("table tbody tr")
    if not rows:
        rows = soup.select("ul.board_list li, .board-list li")

    for row in rows:
        link_tag = row.find("a", href=True)
        if not link_tag:
            continue

        title = " ".join(link_tag.get_text(strip=True).split())
        if not title or len(title) < 2:
            continue

        href = link_tag["href"].strip()
        # 자바스크립트 링크 예외 처리 (예: fn_view('12345') 형태 대비)
        if href.startswith("javascript:"):
            match = re.search(r"['\"]?(\d+)['\"]?", href)
            if match:
                full_url = f"{TARGET_URL}?mode=view&idx={match.group(1)}"
            else:
                continue
        else:
            full_url = urljoin(TARGET_URL, href)

        if full_url in seen_links:
            continue
        seen_links.add(full_url)

        # 행 전체 텍스트에서 YYYY-MM-DD 또는 YYYY.MM.DD 날짜 추출
        row_text = row.get_text(" ", strip=True)
        date_match = re.search(r"(20\d{2})[-./](\d{1,2})[-./](\d{1,2})", row_text)
        if date_match:
            year, month, day = map(int, date_match.groups())
            pub_date = datetime(year, month, day, 9, 0, 0, tzinfo=KST)
        else:
            pub_date = datetime.now(KST)

        # 부서명 등 부가 정보 요약
        cols = [c.get_text(strip=True) for c in row.find_all(["td", "span"]) if c.get_text(strip=True)]
        description = " | ".join(cols) if cols else title

        items.append({
            "title": title,
            "link": full_url,
            "description": description,
            "pub_date": pub_date,
        })

    return items


def build_rss(items, output_path="rss.xml"):
    fg = FeedGenerator()
    fg.title("나주시청 채용정보")
    fg.link(href=TARGET_URL, rel="alternate")
    fg.description("나주시청 홈페이지 채용정보 게시판 자동 수집 피드")
    fg.language("ko")

    # 최신 글이 상단에 오도록 역순 추가 (feedgen은 나중에 추가된 항목을 위로 배치)
    for item in reversed(items):
        fe = fg.add_entry()
        fe.id(item["link"])
        fe.title(item["title"])
        fe.link(href=item["link"])
        fe.description(item["description"])
        fe.pubDate(item["pub_date"])

    fg.rss_file(output_path, pretty=True)
    print(f"Generated {output_path} with {len(items)} items.")


if __name__ == "__main__":
    notices = fetch_notices()
    if not notices:
        raise RuntimeError("게시글을 하나도 추출하지 못했습니다. HTML 선택자를 점검하세요.")
    build_rss(notices, "rss.xml")
