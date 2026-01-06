from __future__ import annotations
from datetime import datetime
from typing import Dict, Any
from ..config import settings
from ..db import get_cursor
import logging

logger = logging.getLogger(__name__)

def parse_iso(dt_str: str | None) -> datetime | None:
    if not dt_str:
        return None
    from dateutil import parser
    return parser.isoparse(dt_str)

def transform_raw_to_report(raw_row: Dict[str, Any]) -> Dict[str, Any]:
    base_url = settings.JIRA_BASE_URL

    payload = raw_row.get('raw_payload') or raw_row

    if isinstance(payload, str):
        import json
        payload = json.loads(payload)

    fields = payload.get('fields', {})

    issue_id = payload.get('id')
    issue_key = payload.get('key')
    assignee = (fields.get('assignee') or {}).get('displayName') if fields.get('assignee') else None
    creator = (fields.get('creator') or {}).get('displayName') if fields.get('creator') else None
    status = (fields.get('status') or {}).get('name') if fields.get('status') else None
    affected_area = (fields.get('customfield_10175') or {}).get('value') if fields.get('customfield_10175') else None
    priority = (fields.get('priority') or {}).get('name') if fields.get('priority') else None
    tt = (fields.get('timetracking') or {}).get('timeSpentSeconds') if fields.get('timetracking') else None
    time_tracking = tt / 60 if isinstance(tt, (int, float)) else None
    label = fields.get("labels", []) or []
    created_at = datetime.strptime(fields.get('created'), "%Y-%m-%dT%H:%M:%S.%f%z").date()
    ticket_link = f'{base_url}/browse/{issue_key}'
    sprint_raw = fields.get("customfield_10020")
    if isinstance(sprint_raw, list):
        sprint = [item.get("name") for item in sprint_raw if isinstance(item, dict)]
    else:
        sprint = []
    qa_performer = ((fields.get('customfield_10307')[0] or {}).get('displayName')
                    if fields.get('customfield_10307') else None)
    updated = parse_iso(fields.get('updated'))
    summary = fields.get('summary') or None

    return {
        'id': issue_id,
        'jira_key': issue_key,
        'assignee': assignee,
        'creator': creator,
        'status': status,
        'affected_area': affected_area,
        'priority': priority,
        'time_tracking': time_tracking,
        'label': label,
        'created_at': created_at,
        'ticket_link': ticket_link,
        'sprint': sprint,
        'qa_performer': qa_performer,
        'updated': updated,
        'summary': summary
    }

def upsert_report_bug(bug: Dict[str, Any]) -> None:
    sql = '''
    INSERT INTO report.bugs (id, jira_key, assignee, creator, 
    status, affected_area, priority, time_tracking, label, 
    created_at, ticket_link, sprint, qa_performer, updated, summary)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON CONFLICT (id) DO UPDATE SET
        jira_key = EXCLUDED.jira_key,
        assignee = EXCLUDED.assignee,
        creator = EXCLUDED.creator,
        status = EXCLUDED.status,
        affected_area = EXCLUDED.affected_area,
        priority = EXCLUDED.priority,
        time_tracking = EXCLUDED.time_tracking,
        label = EXCLUDED.label,
        created_at = EXCLUDED.created_at,
        ticket_link = EXCLUDED.ticket_link,
        sprint = EXCLUDED.sprint,
        qa_performer = EXCLUDED.qa_performer,
        updated = EXCLUDED.updated,
        summary = EXCLUDED.summary;
    '''

    with get_cursor() as cur:
        cur.execute(sql, (
            bug["id"],
            bug["jira_key"],
            bug["assignee"],
            bug["creator"],
            bug["status"],
            bug["affected_area"],
            bug["priority"],
            bug["time_tracking"],
            bug["label"],
            bug["created_at"],
            bug["ticket_link"],
            bug["sprint"],
            bug["qa_performer"],
            bug["updated"],
            bug["summary"]
        ))
