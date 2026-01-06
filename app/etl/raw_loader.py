from __future__ import annotations
import logging
from typing import List, Dict, Any
from ..db import get_cursor
from app.etl.transformer import parse_iso

logger = logging.getLogger(__name__)

def upsert_raw_issues(issues: List[Dict[str, Any]]) -> int:
    if not issues:
        return 0
    sql = """
    INSERT INTO raw.jira_issues (id, jira_key, created, updated, raw_payload, ingested_at, is_closed)
    VALUES (%s,%s,%s,%s,%s,now(),%s)
    ON CONFLICT (id) DO UPDATE
        SET jira_key = EXCLUDED.jira_key,
            raw_payload = EXCLUDED.raw_payload,
            created = EXCLUDED.created,
            updated = EXCLUDED.updated,
            ingested_at = now(),
            is_closed = EXCLUDED.is_closed;
    """
    inserted = 0
    close_state_names = ['done', 'cancelled']
    import psycopg2.extras
    with get_cursor() as cur:
        for issue in issues:
            jira_id = issue.get("id")
            jira_key = issue.get("key")
            fields = issue.get("fields", {})
            created = parse_iso(fields.get('created'))
            updated = parse_iso(fields.get('updated'))
            raw_payload = issue
            status_name = (fields.get('status') or {}).get('name') if fields.get('priority') else ""
            is_closed = (True if status_name.lower() in close_state_names else False)
            cur.execute(sql, (jira_id, jira_key, created, updated, psycopg2.extras.Json(raw_payload), is_closed))
            inserted += 1
    logger.info('Upserted %d raw issues', inserted)
    return inserted
