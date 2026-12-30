#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
크롤러 통합 실행 진입점.

실행:  python -m crawler.run        (프로젝트 루트에서)

동작:
  1) config.json 로드 (검색어 / 활성 회사 / 출력 경로)
  2) 활성화된 회사만 크롤링 + 검색어 필터 적용
  3) 기존 jobs.json과 병합 (공고 고유번호 기준) + 마감 후 N일 지난 공고 삭제
  4) docs/data/jobs.json 으로 저장 → GitHub Pages가 이 파일을 읽어 표시
  5) 수집에 실패한 회사가 있으면 종료 코드 1 → GitHub가 실패 메일 발송
"""

import os
import sys

import requests

# Windows 콘솔(cp949)에서도 이모지/한글 출력이 깨지지 않도록 UTF-8 강제
try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

from .utils import (
    load_config,
    load_existing_jobs,
    matches_keywords,
    merge_jobs,
    now_kst,
    save_jobs,
    should_delete,
)
from . import (
    crawler_sk,
    crawler_samsung,
    crawler_lg,
    crawler_hyundai,
    crawler_kia,
    crawler_hanwha,
    crawler_naver,
    crawler_kakao,
)

# 회사 키 → 크롤러 모듈 매핑 (새 포털 추가 시 여기에 한 줄 등록)
CRAWLERS = {
    "sk": crawler_sk,
    "samsung": crawler_samsung,
    "lg": crawler_lg,
    "hyundai": crawler_hyundai,
    "kia": crawler_kia,
    "hanwha": crawler_hanwha,
    "naver": crawler_naver,
    "kakao": crawler_kakao,
}


def collect(crawler, config):
    """
    크롤러 하나를 실행 → (검색어에 맞는 공고 리스트, 실패 사유 또는 None).
    도중에 실패해도 그때까지 받은 공고는 살린다.
    """
    received = parsed = 0
    matched = {}
    error = None

    try:
        for job in crawler.crawl(config):
            received += 1
            if job is None:
                continue
            parsed += 1
            if matches_keywords(job["title"], config):
                matched[job["id"]] = job
    except requests.exceptions.RequestException as e:
        error = "채용 사이트에 접속하지 못했습니다"
        print(f"   ❌ {error}: {e}")
    except Exception as e:
        error = "응답을 처리하지 못했습니다 (사이트 구조 변경 가능성)"
        print(f"   ❌ {error}: {type(e).__name__}: {e}")
    else:
        if received == 0:
            error = "받은 공고가 0건입니다 (실제로 없거나 사이트 구조 변경)"
        elif parsed == 0:
            error = "공고 내용을 읽지 못했습니다 (사이트 구조 변경 가능성)"
        if error:
            print(f"   ❌ {error}")

    print(f"   📊 전체 {received}건 중 해석 {parsed}건, 검색어 일치 {len(matched)}건")
    return list(matched.values()), error


def main():
    config = load_config()
    output_path = config.get("output_path", "docs/data/jobs.json")
    delete_after_days = config.get("delete_after_days", 3)
    now = now_kst()
    collected_at = now.strftime("%Y-%m-%dT%H:%M:%S")

    keywords = config.get("keywords") or []
    print("=" * 60)
    print("🚀 채용공고 크롤러 실행")
    print(f"   검색어({config.get('keyword_match', 'any')}): "
          f"{', '.join(keywords) if keywords else '(전체 수집)'}")
    print("=" * 60)

    existing = load_existing_jobs(output_path)
    print(f"📋 기존 공고: {len(existing)}개")

    crawled, failures = [], []
    enabled = config.get("companies", {})
    for key, crawler in CRAWLERS.items():
        if not enabled.get(key, False):
            continue
        jobs, error = collect(crawler, config)
        crawled.extend(jobs)
        if error:
            failures.append({"company": crawler.COMPANY, "message": error})

    # 마감일이 연장된 공고가 지워지지 않도록 병합(마감일 갱신) 후에 삭제
    merged, new_ids = merge_jobs(existing, crawled, collected_at)
    kept = [j for j in merged if not should_delete(j, now.date(), delete_after_days)]
    new_count = sum(j["id"] in new_ids for j in kept)

    print("=" * 60)
    print(f"📊 신규 {new_count}개 추가, 마감 후 {delete_after_days}일 지난 공고 "
          f"{len(merged) - len(kept)}개 삭제 (총 {len(kept)}개)")
    print("=" * 60)

    save_jobs(output_path, kept, collected_at, failures)

    if failures:
        for f in failures:
            print(f"❌ 수집 실패 - {f['company']}: {f['message']}")
            if os.environ.get("GITHUB_ACTIONS"):  # Actions 실행 화면 상단에 표시
                print(f"::error title=수집 실패::{f['company']}: {f['message']}")
        return 1

    print("🏁 완료")
    return 0


if __name__ == "__main__":
    sys.exit(main())
