#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
공통 유틸리티
- 설정/저장 파일 로드
- 검색어(키워드) 매칭  ← config.json에서 편집, 크롤링 시점에 적용
- 안정적인 공고 ID 생성 (대시보드 localStorage 상태 유지를 위해)
- 고유번호 기준 병합 / 마감 공고 자동 삭제
"""

import json
import os
import hashlib
from datetime import date, datetime, timedelta, timezone

# 프로젝트 루트 (이 파일의 한 단계 위 디렉터리)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# GitHub Actions 서버는 UTC이므로 날짜 계산은 항상 한국시간으로 함
KST = timezone(timedelta(hours=9))


def now_kst():
    """현재 한국시간."""
    return datetime.now(KST)


def _resolve(path):
    """상대 경로를 프로젝트 루트 기준 절대 경로로 변환."""
    return path if os.path.isabs(path) else os.path.join(ROOT, path)


def load_config():
    """config.json 로드."""
    config_path = _resolve("config.json")
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print("❌ config.json 파일이 없습니다! 프로젝트 루트에 생성해주세요.")
        raise


def matches_keywords(title, config):
    """
    config.json의 검색어 규칙에 따라 제목이 수집 대상인지 판단.

    - keywords 가 비어 있으면 모든 공고를 수집 (필터 없음)
    - keyword_match: "any"(하나라도 포함) | "all"(모두 포함)
    - case_sensitive: 대소문자 구분 여부
    """
    keywords = config.get("keywords") or []
    if not keywords:
        return True  # 키워드 미설정 시 전체 수집

    text = title if config.get("case_sensitive") else title.lower()
    norm = (lambda k: k) if config.get("case_sensitive") else (lambda k: k.lower())
    hits = [kw for kw in keywords if norm(kw) in text]

    if config.get("keyword_match", "any") == "all":
        return len(hits) == len(keywords)
    return len(hits) > 0


def make_job_id(company, source_id):
    """
    회사명 + 채용 사이트의 공고 고유번호로 안정적인 ID 생성.
    제목이 같아도 고유번호가 다르면(재공고) 별개의 공고로 취급됨.
    """
    raw = f"{company}|{source_id}".encode("utf-8")
    return "job_" + hashlib.md5(raw).hexdigest()[:16]


def load_existing_jobs(output_path):
    """기존 jobs.json의 공고 리스트 로드 (없으면 빈 리스트)."""
    try:
        with open(_resolve(output_path), "r", encoding="utf-8") as f:
            return json.load(f).get("jobs", [])
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def merge_jobs(existing, crawled, collected_at):
    """
    고유번호(source_id) 기준으로 병합 → (공고 리스트, 신규 공고 ID set).

    - 이미 있는 공고: 제목·링크·마감일을 최신 값으로 갱신
      (id는 유지해 대시보드의 '확인 완료'·'책갈피'가 풀리지 않게 함)
    - source_id가 없는 예전 데이터는 고유번호가 들어 있는 url로 대조
    """
    merged = [dict(job) for job in existing]
    by_source = {
        (j["company"], j["source_id"]): j for j in merged if j.get("source_id")
    }
    by_url = {j["url"]: j for j in merged if not j.get("source_id")}
    new_ids = set()

    for job in crawled:
        key = (job["company"], job["source_id"])
        old = by_source.get(key) or by_url.get(job["url"])
        if old is None:
            old = dict(job)
            merged.append(old)
            new_ids.add(old["id"])
        else:
            posted_date = job["posted_date"] or old.get("posted_date")
            old.update(job, id=old["id"], posted_date=posted_date)
        # 게시일을 알 수 없으면 최초 수집 시각으로 대신함
        old["posted_date"] = old.get("posted_date") or collected_at
        by_source[key] = old

    return merged, new_ids


def should_delete(job, today, delete_after_days):
    """마감일 + delete_after_days 일이 지났으면 True (마감일 없는 공고는 유지)."""
    try:
        end = date.fromisoformat((job.get("end_date") or "")[:10])
    except ValueError:
        return False
    return today > end + timedelta(days=delete_after_days)


def save_jobs(output_path, jobs, updated_at, failures):
    """공고 리스트와 수집 실패 내역을 jobs.json으로 저장 (게시일 기준 내림차순)."""
    path = _resolve(output_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)

    jobs_sorted = sorted(
        jobs, key=lambda j: j.get("posted_date") or "", reverse=True
    )
    payload = {
        "updated_at": updated_at,
        "count": len(jobs_sorted),
        "failures": failures,
        "jobs": jobs_sorted,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"💾 {len(jobs_sorted)}개 공고 저장 → {path}")
