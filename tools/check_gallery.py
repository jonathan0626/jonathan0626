"""Check the profile's public repository, Pages and release buttons on demand."""

import json
import re
import sys
from urllib.parse import quote, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from check_profile import Profile, ROOT

OWNER = "jonathan0626"
PAGES = f"{OWNER}.github.io"
API = "https://api.github.com"


class DirectLinks(HTTPRedirectHandler):
    """Report moved targets instead of silently following a stale link."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


http = build_opener(DirectLinks())


def github(path):
    req = Request(API + path, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-gallery-check",
    })
    with http.open(req, timeout=12) as response:
        return json.load(response)


def catalog(fetch):
    repos = {}
    page = 1
    while True:
        batch = fetch(f"/users/{OWNER}/repos?type=owner&per_page=100&page={page}")
        repos.update((r["name"], r) for r in batch)
        if len(batch) < 100:
            return repos
        page += 1


def probe(url):
    with http.open(url, timeout=12) as response:
        return (response.status == 200 and response.headers.get_content_type() == "text/html"
                and bool(response.read(512).strip()))


def audit(links, fetch=github, visit=probe):
    repos = catalog(fetch)
    seen, demos, releases = set(), set(), set()
    problems = []
    for link in dict.fromkeys(links):
        url = urlsplit(link)
        path = url.path.strip("/")
        if url.netloc == PAGES:
            name = path.split("/")[0]
        elif url.netloc == "github.com" and path.startswith(f"{OWNER}/"):
            name = path.split("/")[1]
        else:
            continue
        if url.scheme != "https" or name not in repos:
            problems.append(f"Missing public project or invalid URL: {link}")
            continue
        seen.add(name)
        repo = repos[name]
        try:
            if url.netloc == PAGES:
                expected = f"https://{PAGES}/{name}/"
                if not repo["has_pages"] or link != expected or repo["homepage"] != expected:
                    problems.append(f"Check Pages settings, homepage and spelling: {link}")
                elif not visit(expected):
                    problems.append(f"Expected an HTML page: {link}")
                else:
                    demos.add(link)
            elif path != f"{OWNER}/{name}":
                shortcut = url.path.split("/", 3)[3]
                tag = re.fullmatch(r"releases/tag/(.+)", shortcut)
                latest = re.fullmatch(r"releases/latest/download/([^/]+)", shortcut)
                if latest and not url.query and not url.fragment:
                    asset_name = unquote(latest[1])
                    release = fetch(f"/repos/{OWNER}/{name}/releases/latest")
                    valid = any(a["name"] == asset_name and a["state"] == "uploaded"
                                and a["size"] > 0 for a in release["assets"])
                elif tag:
                    version = quote(unquote(tag[1]), safe="")
                    release = fetch(f"/repos/{OWNER}/{name}/releases/tags/{version}")
                    valid = release["html_url"] == link and any(
                        a["state"] == "uploaded" and a["size"] > 0 for a in release["assets"]
                    )
                else:
                    problems.append(f"Unexpected project shortcut: {link}")
                    continue
                if not valid:
                    problems.append(f"Missing published download: {link}")
                else:
                    releases.add(link)
        except (OSError, ValueError) as error:
            problems.append(f"Could not check {link} ({error})")
    if not seen:
        problems.append("No project links found in the profile.")
    return len(seen), len(demos), len(releases), problems


def main():
    profile = Profile()
    profile.feed((ROOT / "README.md").read_text(encoding="utf-8"))
    profile.close()
    try:
        projects, demos, releases, problems = audit(profile.links)
    except (OSError, ValueError) as error:
        sys.exit(f"Could not load public repositories ({error})")
    print(f"Projects: {projects} | Live demos: {demos} | Releases with downloads: {releases}")
    for problem in problems:
        print(problem, file=sys.stderr)
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
