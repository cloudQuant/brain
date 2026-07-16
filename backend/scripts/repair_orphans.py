"""Repair orphan records across MySQL and MongoDB (AD-3 cross-DB consistency).

Usage:
    python -m scripts.repair_orphans [--dry-run]

Checks:
    1. Users in MySQL with no matching MongoDB sessions (orphan users).
    2. Session summaries referencing deleted users.
    3. MongoDB sessions whose user_id has no MySQL record.

In dry-run mode, reports issues without modifying data.
"""

from __future__ import annotations

import argparse
import sys
from datetime import timezone, datetime

from sqlalchemy import select, text


def check_orphan_users(relational, telemetry) -> list[dict]:
    """Find users in MySQL that have no MongoDB sessions (potential orphans)."""
    issues = []
    with relational._sessionmaker() as session:
        users = session.execute(text("SELECT id FROM users")).fetchall()
    user_ids = {row[0] for row in users}

    # Check if MongoDB has sessions for these users
    mongo_sessions = telemetry._sessions.find({}, {"_id": 0, "user_id": 1}).distinct("user_id")
    mongo_user_ids = set(mongo_sessions)

    orphans = user_ids - mongo_user_ids
    for uid in orphans:
        issues.append({
            "type": "orphan_user",
            "user_id": uid,
            "detail": "User exists in MySQL but has no MongoDB sessions",
        })
    return issues


def check_orphan_summaries(relational, telemetry) -> list[dict]:
    """Find session summaries referencing deleted users."""
    issues = []
    with relational._sessionmaker() as session:
        summaries = session.execute(text("SELECT id, user_id, mongo_session_id FROM session_summaries")).fetchall()

    user_ids = {row[0] for row in session.execute(text("SELECT id FROM users")).fetchall()}
    for summary in summaries:
        if summary.user_id not in user_ids:
            issues.append({
                "type": "orphan_summary",
                "summary_id": summary.id,
                "user_id": summary.user_id,
                "mongo_session_id": summary.mongo_session_id,
                "detail": "Session summary references deleted user",
            })
    return issues


def check_orphan_mongo_sessions(relational, telemetry) -> list[dict]:
    """Find MongoDB sessions whose user_id has no MySQL record."""
    issues = []
    with relational._sessionmaker() as session:
        user_ids = {row[0] for row in session.execute(text("SELECT id FROM users")).fetchall()}

    mongo_docs = telemetry._sessions.find({}, {"_id": 1, "user_id": 1}).limit(1000)
    for doc in mongo_docs:
        if doc["user_id"] not in user_ids:
            issues.append({
                "type": "orphan_mongo_session",
                "mongo_session_id": doc["_id"],
                "user_id": doc["user_id"],
                "detail": "MongoDB session references deleted user",
            })
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description="Repair orphan records across MySQL and MongoDB")
    parser.add_argument("--dry-run", action="store_true", help="Report only, don't modify data")
    args = parser.parse_args()

    from app.infrastructure.mysql.relational import SqlAlchemyRelational
    from app.infrastructure.telemetry.mongo import MongoTelemetry

    mysql_url = "sqlite:///:memory:"  # Default for testing; override via env
    mysql_url = __import__("os").environ.get(
        "BRAINDAILY_MYSQL_URL", "sqlite:///:memory:"
    )

    relational = SqlAlchemyRelational.for_url(mysql_url)
    from pymongo import MongoClient

    mongo_url = __import__("os").environ.get("BRAINDAILY_MONGODB_URL", "mongodb://localhost:27017")
    client = MongoClient(mongo_url)
    mongo_db_name = __import__("os").environ.get("BRAINDAILY_MONGODB_DATABASE", "braindaily")
    telemetry = MongoTelemetry(client[mongo_db_name])

    all_issues = []
    all_issues.extend(check_orphan_users(relational, telemetry))
    all_issues.extend(check_orphan_summaries(relational, telemetry))
    all_issues.extend(check_orphan_mongo_sessions(relational, telemetry))

    if not all_issues:
        print("✅ No orphan records found.")
        return 0

    print(f"⚠️  Found {len(all_issues)} orphan record(s):\n")
    for issue in all_issues:
        print(f"  [{issue['type']}] {issue['detail']}")
        for k, v in issue.items():
            if k not in ("type", "detail"):
                print(f"    {k}: {v}")
        print()

    if args.dry_run:
        print("Dry run mode — no changes made.")
        return 1

    # TODO: implement actual repair logic based on issue type
    print("Repair logic not yet implemented. Use --dry-run to review issues first.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
