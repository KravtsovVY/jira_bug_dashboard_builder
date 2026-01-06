from __future__ import annotations
import argparse
import logging
from datetime import timezone
from .logging_config import configure_logging
from .jira_client import create_client
from .etl.raw_loader import upsert_raw_issues
from .etl.transformer import transform_raw_to_report, upsert_report_bug, parse_iso
from .etl.sync_state import get_last_sync_ts, set_last_sync_ts
from .config import settings
from .db import get_cursor


configure_logging()
logger = logging.getLogger(__name__)

def cmd_fetch_initial(args):
    logger.info('Starting fetch-initial')
    client = create_client()
    issues = None

    try:
        issues = client.search_issues_by_created_since(settings.BUG_SINCE_DATE, 'Bug')
    except Exception as e:
        logger.info('Fetch-initial error:', e)

    set_last_sync_ts()

    count = upsert_raw_issues(issues)
    logger.info('fetch-initial done: upserted %d issues', count)

def cmd_build_report(args):
    logger.info('Starting build-report')

    with get_cursor(commit=False) as cur:
        cur.execute('SELECT * FROM raw.jira_issues')
        rows = cur.fetchall()

    processed = 0
    for r in rows:
        bug = transform_raw_to_report(r)
        upsert_report_bug(bug)
        processed += 1

    set_last_sync_ts()

    logger.info('build-report done: processed %d rows', processed)

def cmd_update_db(args):
    logger.info('Starting update-db')

    def normalize_dt(value):
        if value is None:
            return None
        if isinstance(value, str):
            value = parse_iso(value)
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    with get_cursor(commit=False) as cur:
        cur.execute("SELECT * FROM raw.jira_issues WHERE is_closed = FALSE")
        rows = cur.fetchall()

    client = create_client()

    updated_rows =  0

    for row in rows:
        issue_id = row.get('id')
        db_updated = normalize_dt(row.get('updated'))
        jira_updated = normalize_dt(client.get_current_issue_update_date(issue_id))
        if db_updated == jira_updated:
            continue

        fresh_issue = client.search_issue_by_id(issue_id)
        if fresh_issue:
            upsert_raw_issues([fresh_issue])
            bug = transform_raw_to_report(fresh_issue)
        else:
            bug = transform_raw_to_report(row)

        upsert_report_bug(bug)
        updated_rows += 1

    logger.info('update-db done: updated %d rows', updated_rows)

def cmd_fetch_incremental(args):
    logger.info('Starting fetch-incremental')

    issue_type = 'Bug'
    client = create_client()

    with get_cursor(commit=False) as cur:
        cur.execute("SELECT last_sync_ts FROM technical.sync_state WHERE project_key = %s AND issue_type = %s",
                    (settings.JIRA_PROJECT_KEY, issue_type))
        last_update = cur.fetchone()

    new_issues = client.search_issues_by_update_since(last_update, issue_type)

    issues_to_update = len(new_issues)
    updated_issue = 0

    for issue in new_issues:
        updated_issue += 1
        try:
            transform_raw_to_report(issue)
        except Exception as e:
            logger.info(f'Failed to transform issue to report: '
                        f'issues count = {issues_to_update} in {updated_issue} issue with error: {e}')

    logger.info(f'fetch-incremental done: added {updated_issue} new issues')

def main():
    parser = argparse.ArgumentParser(prog='etl')
    sub = parser.add_subparsers(dest='cmd')

    sub.add_parser('fetch-initial')
    sub.add_parser('fetch-incremental')
    sub.add_parser('build-report')
    sub.add_parser('update-db')

    args = parser.parse_args()

    handlers = {
        'fetch-initial': cmd_fetch_initial,
        'fetch-incremental': cmd_fetch_incremental,
        'build-report': cmd_build_report,
        'update-db': cmd_update_db,
    }

    handler = handlers.get(args.cmd)
    if handler is None:
        parser.print_help()
        return

    handler(args)

if __name__ == '__main__':
    main()
