"""Refresh the auto-generated sections of the profile README.

Runs daily in GitHub Actions. Reads public repository data for the profile
owner from the GitHub REST API and rewrites the text between the
<!-- AUTO:NAME:START --> / <!-- AUTO:NAME:END --> markers in README.md.
"""
import collections
import datetime as dt
import json
import os
import re
import urllib.request

USER = os.environ.get("PROFILE_USER", "ansari8110")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
README = os.path.join(os.path.dirname(__file__), "..", "README.md")
SKIP = {USER.lower()}  # the profile repo itself
LIVE_SITES = os.path.join(os.path.dirname(__file__), "..", "live-sites.json")


def api(path):
    req = urllib.request.Request(f"https://api.github.com{path}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "profile-readme-updater")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def all_repos():
    repos, page = [], 1
    while True:
        batch = api(f"/users/{USER}/repos?per_page=100&page={page}&type=owner")
        repos += batch
        if len(batch) < 100:
            return repos
        page += 1


def replace(text, name, body):
    pattern = re.compile(
        rf"(<!-- AUTO:{name}:START -->)(.*?)(<!-- AUTO:{name}:END -->)", re.S
    )
    return pattern.sub(lambda m: f"{m.group(1)}\n{body}\n{m.group(3)}", text)


def main():
    now = dt.datetime.now(dt.timezone.utc)

    def parse(ts):
        return dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))

    def is_empty(r):
        # GitHub reports size 0 for a few days after new pushes, so only treat
        # a repo as empty when it is size 0 AND has not been pushed recently.
        return r.get("size", 1) == 0 and now - parse(r["pushed_at"]) > dt.timedelta(days=7)

    repos = [r for r in all_repos()
             if not r["fork"] and not r.get("archived") and not is_empty(r)
             and r["name"].lower() not in SKIP]
    stars = sum(r["stargazers_count"] for r in repos)
    langs = collections.Counter(r["language"] for r in repos if r["language"])
    top_langs = " · ".join(f"{lang} ({n})" for lang, n in langs.most_common(6))
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=30)
    active = sum(
        1 for r in repos
        if dt.datetime.fromisoformat(r["pushed_at"].replace("Z", "+00:00")) > since
    )

    stats = "\n".join([
        "| Public projects | Stars earned | Active in last 30 days | Top languages |",
        "|:-:|:-:|:-:|:-:|",
        f"| **{len(repos)}** | **{stars}** | **{active}** | {top_langs or '-'} |",
    ])

    try:
        with open(LIVE_SITES, encoding="utf-8") as f:
            live_sites = json.load(f)
    except FileNotFoundError:
        live_sites = {}

    recent = sorted(repos, key=lambda r: r["pushed_at"], reverse=True)[:5]
    lines = []
    for r in recent:
        day = r["pushed_at"][:10]
        desc = (r["description"] or "").strip()
        url = r.get("homepage") or live_sites.get(r["name"], {}).get("url")
        live = f" · [▶ open live]({url})" if url else ""
        lines.append(
            f"- **[{r['name']}]({r['html_url']})**"
            + (f": {desc}" if desc else "")
            + f" <sub>(updated {day}{live})</sub>"
        )

    shots = []
    for name, site in live_sites.items():
        img = f"assets/screens/{name}.jpg"
        if os.path.exists(os.path.join(os.path.dirname(README), img)):
            shots.append(
                f'<td align="center" width="33%"><a href="{site["url"]}">'
                f'<img src="{img}" alt="{site["title"]} screenshot"/></a><br/>'
                f'<a href="{site["url"]}"><b>{site["title"]}</b></a></td>'
            )
    rows = ["<tr>" + "".join(shots[i:i + 3]) + "</tr>" for i in range(0, len(shots), 3)]
    gallery = "<table>\n" + "\n".join(rows) + "\n</table>" if rows else "_Screenshots are added automatically every week._"

    today = dt.datetime.now(dt.timezone.utc).strftime("%d %b %Y")
    with open(README, encoding="utf-8") as f:
        text = f.read()
    new = replace(text, "STATS", stats)
    new = replace(new, "RECENT", "\n".join(lines) or "_Nothing public yet._")
    new = replace(new, "GALLERY", gallery)
    new = replace(new, "UPDATED", f"<p align=\"center\"><sub>Last refreshed automatically on {today}</sub></p>")
    if new != text:
        with open(README, "w", encoding="utf-8") as f:
            f.write(new)
        print("README updated")
    else:
        print("No changes")


if __name__ == "__main__":
    main()
