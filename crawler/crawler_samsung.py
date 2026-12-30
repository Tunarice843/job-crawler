#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
삼성 채용공고 크롤러 (HTML 파싱, 페이지네이션 지원)
- 출처: https://www.samsungcareers.com/hr/list.data
- 검색어 필터·중복 제거·오류 처리는 run.py에서 공통으로 적용
"""

import requests
from datetime import datetime
from bs4 import BeautifulSoup

from .utils import make_job_id

COMPANY = "삼성"


def crawl(config):
    """삼성 채용 페이지를 파싱해 공고를 하나씩 내보냄 (해석 못 한 건은 None)."""
    print(f"\n🔍 {COMPANY} 크롤링 시작...")

    url = "https://www.samsungcareers.com/hr/list.data"
    headers = {
        "Content-Type": "application/x-www-form-urlencoded;charset=utf-8",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Referer": "https://www.samsungcareers.com/hr/",
    }

    max_pages = config.get("max_pages", 5)
    previous_ids = set()

    for page in range(1, max_pages + 1):
        data = {
            "currentPageNo": str(page),
            "intNo": "0",
            "strVal": "",
            "strTxt": "",
            "strKey": "",
            "strCompany": "",
            "strType": "",
            "strOrderBy": "",
            "strEntity": "",
        }

        response = requests.post(url, headers=headers, data=data, timeout=15)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        items = soup.find_all("li")
        if not items:
            break

        # 같은 페이지가 반복되면(더 이상 다음 페이지 없음) 중단
        current_ids = set()
        for item in items:
            link = item.find("a")
            if link:
                current_ids.add(link.get("data-value", "").strip().replace(",", ""))
        if page > 1 and current_ids == previous_ids:
            break
        previous_ids = current_ids

        for item in items:
            yield _parse_item(item)

        if len(items) < 9:  # 마지막 페이지로 판단
            break


def _parse_item(item):
    """삼성 공고 <li> 1건 → 표준 공고 dict. 실패 시 None."""
    title_elem = item.find("h3", class_="title")
    if not title_elem:
        return None
    title = title_elem.get_text(strip=True)
    if not title:
        return None

    company_elem = item.find("p", class_="company")
    company_name = company_elem.get_text(strip=True) if company_elem else ""
    if company_name and company_name not in title:
        title = f"[{company_name}] {title}"

    link = item.find("a")
    if not link:
        return None
    job_id = link.get("data-value", "").strip().replace(",", "")
    if not job_id:
        return None
    job_url = f"https://www.samsungcareers.com/hr/?no={job_id}"

    posted_date, end_date = None, None
    period_elem = item.find("span", class_="period")
    if period_elem:
        parts = period_elem.get_text(strip=True).split("~")
        posted_date = _parse_dot_date(parts[0]) if parts else None
        if len(parts) > 1:
            end_date = _parse_dot_date(parts[1], end_of_day=True)

    return {
        "id": make_job_id(COMPANY, job_id),
        "source_id": job_id,
        "company": COMPANY,
        "title": title,
        "url": job_url,
        "posted_date": posted_date,
        "end_date": end_date,
    }


def _parse_dot_date(value, end_of_day=False):
    """'2026.06.01' 형식 → ISO. 실패 시 None."""
    try:
        parsed = datetime.strptime(value.strip(), "%Y.%m.%d")
        fmt = "%Y-%m-%dT23:59:59" if end_of_day else "%Y-%m-%dT00:00:00"
        return parsed.strftime(fmt)
    except Exception:
        return None
