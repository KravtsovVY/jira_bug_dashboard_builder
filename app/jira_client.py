from __future__ import annotations
import logging
from typing import List, Dict, Any
import requests
from .config import settings
from .etl.transformer import parse_iso

logger = logging.getLogger(__name__)


class JiraClient:
    def __init__(self):
        self.base = settings.JIRA_BASE_URL.rstrip('/')
        self.auth = (settings.JIRA_EMAIL, settings.JIRA_API_TOKEN)
        self.session = requests.Session()
        self.session.auth = self.auth
        self.session.headers.update({'Accept': 'application/json'})
        self._field_map = None


    def jql_initial(self) -> str:
        return f'project = "{settings.JIRA_PROJECT_KEY}" AND issuetype = Bug AND created >= "{settings.BUG_SINCE_DATE}"'

    def search_issues(self, jql: str, max_results: int = 100) -> List[Dict[str, Any]]:
        issues: List[Dict[str, Any]] = []

        url_to_request = f"{self.base}/rest/api/3/search/jql"

        base_payload = {
            "expand": "renderedFields",
            "fields": ["*all"],
            "fieldsByKeys": True,
            "properties": [],
            "reconcileIssues": [2154]
        }
        next_page_token: str | None = None
        total_reported: int | None = None
        page = 0

        while True:
            post_body = base_payload.copy()
            post_body.update({
                "jql": jql,
                "maxResults": max_results,
                "nextPageToken": next_page_token
            })

            if next_page_token:
                post_body["nextPageToken"] = next_page_token

            try:
                resp = self.session.post(url_to_request, json=post_body)
            except Exception as e:
                logger.exception("Error while requesting Jira URL %s: %s", url_to_request, e)
                break

            if not (200 <= resp.status_code < 300):
                logger.error(
                    "Jira API returned status %s for %s; body: %s",
                    resp.status_code,
                    url_to_request,
                    resp.text,
                )
                break

            data = resp.json()

            batch = data.get("issues", []) or []

            if not batch:
                break

            issues.extend(batch)
            page += 1

            if total_reported is None:
                total_reported = data.get("total")

            is_last = data.get("isLast", True)
            next_page_token = data.get("nextPageToken")

            if is_last or not next_page_token:
                break

        logger.info(
            "Finish parsing Jira Cloud, got %s issues%s.",
            len(issues),
            f" (reported total: {total_reported})" if total_reported is not None else "",
        )

        return issues

    def search_issues_by_created_since(self, since_date: str, issue_type: str) -> List[Dict[str, Any]]:
        jql = f'project = {settings.JIRA_PROJECT_KEY} AND issuetype = {issue_type} AND created >= "{since_date}"'
        return self.search_issues(jql)

    def search_issues_by_update_since(self, since_update: str, issue_type: str) -> List[Dict[str, Any]]:
        jql = f'project = {settings.JIRA_PROJECT_KEY} AND issuetype = {issue_type} AND created >= "{since_update}"'
        return self.search_issues(jql)

    def search_issue_by_id(self, issue_id: int) -> Dict[str, Any]:
        url_to_request = f"{self.base}/rest/api/3/issue/{issue_id}"

        resp = None

        try:
            resp = self.session.get(url_to_request)
        except Exception as e:
            logger.exception('Error while requesting Jira URL %s: %s', url_to_request, e)

        if 200 <= resp.status_code < 300:
            issue = resp.json()
            return issue
        else:
            logger.error('Jira API returned status to GET request %s for %s; body: %s',
                         resp.status_code, url_to_request, resp.text)

        return {}

    def get_current_issue_update_date(self, issue_id: int) -> str | None:
        issue = self.search_issue_by_id(issue_id)
        fields = issue.get("fields") or {}
        return parse_iso(fields.get("updated")) or None

def create_client() -> JiraClient:
    return JiraClient()
