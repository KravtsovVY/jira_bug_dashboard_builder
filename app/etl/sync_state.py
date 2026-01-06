from __future__ import annotations
from typing import Optional
from ..config import settings
from ..db import get_cursor
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


def get_last_sync_ts(project_key=settings.JIRA_PROJECT_KEY, issue_type='Bug') -> Optional[str]:
    with get_cursor(commit=False) as cur:
        cur.execute('SELECT last_sync_ts FROM technical.sync_state '
                    'WHERE project_key = %s AND issue_type = %s',
                    (project_key, issue_type))
        row = cur.fetchone()
        if not row:
            return None
        return row.get('last_sync_ts')

def set_last_sync_ts(project_key=settings.JIRA_PROJECT_KEY, issue_type='Bug') -> None:
    ts = datetime.now()
    with get_cursor() as cur:
        cur.execute("""
        INSERT INTO technical.sync_state (project_key, issue_type, last_sync_ts) 
        VALUES (%s,%s,%s) 
        ON CONFLICT (project_key, issue_type) DO UPDATE 
        SET last_sync_ts = EXCLUDED.last_sync_ts
        """,
        (project_key, issue_type, ts))
