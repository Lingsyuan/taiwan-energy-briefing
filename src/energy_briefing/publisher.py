import base64
import json
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen
from pathlib import Path


def _github_request(url: str, token: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(
        url,
        data=data,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "TaiwanEnergyBriefing/1.0",
            **({"Content-Type": "application/json"} if data is not None else {}),
        },
        method="PUT" if data is not None else "GET",
    )
    with urlopen(request, timeout=60) as response:
        body = response.read()
        return json.loads(body.decode("utf-8")) if body else {}


def pdf_preview_url(
    repository: str, branch: str, reports_path: str, report_date: str
) -> str:
    relative_path = f"{reports_path}/{report_date}.pdf"
    return (
        f"https://github.com/{repository}/blob/{quote(branch, safe='')}/"
        f"{quote(relative_path, safe='/')}"
    )


def pdf_raw_url(
    repository: str, branch: str, reports_path: str, report_date: str
) -> str:
    relative_path = f"{reports_path}/{report_date}.pdf"
    return (
        f"https://raw.githubusercontent.com/{repository}/"
        f"{quote(branch, safe='')}/{quote(relative_path, safe='/')}"
    )


def publish_pdf(
    pdf_path: Path,
    report_date: str,
    token: str,
    repository: str,
    branch: str,
    reports_path: str,
) -> str:
    repo_api = f"https://api.github.com/repos/{repository}"
    repo_info = _github_request(repo_api, token)
    if repo_info.get("private") is not False:
        raise RuntimeError("The configured GitHub repository must be public for LINE PDF links.")

    relative_path = f"{reports_path}/{report_date}.pdf"
    contents_url = f"{repo_api}/contents/{quote(relative_path, safe='/')}"
    payload = {
        "message": f"Publish energy briefing for {report_date}",
        "content": base64.b64encode(pdf_path.read_bytes()).decode("ascii"),
        "branch": branch,
    }
    try:
        current = _github_request(f"{contents_url}?ref={quote(branch, safe='')}", token)
        if current.get("sha"):
            payload["sha"] = current["sha"]
    except HTTPError as error:
        if error.code != 404:
            raise

    _github_request(contents_url, token, payload)
    return pdf_preview_url(repository, branch, reports_path, report_date)