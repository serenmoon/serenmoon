#!/usr/bin/env python3
"""Generate static SVG cards for the GitHub profile README.

Zero third-party dependencies: only the standard library, so it runs on a
bare ubuntu-latest runner and never depends on github-readme-stats' public
instance (which is currently paused / rate limited).

Usage: python gen_stats.py [output_dir]
Env:   GH_TOKEN / GITHUB_TOKEN, GH_LOGIN
"""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import datetime as _dt
from datetime import datetime, timezone

API = "https://api.github.com"
LOGIN = os.environ.get("GH_LOGIN") or "serenmoon"
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""

# ---- palette (matches the banner) -----------------------------------------
BG = "#1c1219"
BORDER = "#2f2330"
TITLE = "#e3a6c0"
TEXT = "#c9d1d9"
MUTED = "#8b949e"
ACCENT = "#a2557a"
LEVELS = ["#241a22", "#4a2438", "#7a3553", "#a84a6f", "#e3a6c0"]

FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"


def request(url, data=None, headers=None):
    hdrs = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-readme-stats",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if TOKEN:
        hdrs["Authorization"] = "Bearer " + TOKEN
    if headers:
        hdrs.update(headers)
    payload = None
    if data is not None:
        payload = json.dumps(data).encode()
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=payload, headers=hdrs)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def search_commits(since_iso):
    """Commit count by LOGIN in the last year, via the commit search API."""
    q = urllib.parse.quote("author:{} committer-date:>={}".format(LOGIN, since_iso))
    url = "{}/search/commits?q={}&per_page=1".format(API, q)
    try:
        return request(url, headers={"Accept": "application/vnd.github.cloak-preview+json"}).get(
            "total_count", 0
        )
    except Exception as exc:  # noqa: BLE001
        print("commit search failed:", exc, file=sys.stderr)
        return 0


def search_pr_count(since_iso):
    q = urllib.parse.quote("is:pr author:{} created:>={}".format(LOGIN, since_iso))
    try:
        return request("{}/search/issues?q={}&per_page=1".format(API, q)).get("total_count", 0)
    except Exception as exc:  # noqa: BLE001
        print("pr search failed:", exc, file=sys.stderr)
        return 0


def collect():
    since = (_dt.date.today() - _dt.timedelta(days=364)).isoformat()

    user = request(API + "/users/" + LOGIN)
    repos = request(API + "/users/{}/repos?per_page=100&type=owner".format(LOGIN))

    stars = sum(r.get("stargazers_count", 0) for r in repos)

    langs = {}
    for repo in repos:
        if repo.get("fork") or repo.get("archived"):
            continue
        try:
            detail = request(repo["languages_url"])
        except Exception:  # noqa: BLE001
            continue
        for name, size in detail.items():
            langs[name] = langs.get(name, 0) + size

    return {
        "followers": user.get("followers", 0),
        "repos": user.get("public_repos", len(repos)),
        "stars": stars,
        "commits": search_commits(since),
        "prs": search_pr_count(since),
        "langs": langs,
    }


def fmt(n):
    if n >= 1000:
        return "{:.1f}k".format(n / 1000).replace(".0k", "k")
    return str(n)


def shell(width, height, body):
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        'viewBox="0 0 {w} {h}" role="img">\n'
        '<rect x="0.5" y="0.5" width="{w2}" height="{h2}" rx="10" fill="{bg}" '
        'stroke="{bd}" stroke-width="1"/>\n{body}\n</svg>\n'
    ).format(w=width, h=height, w2=width - 1, h2=height - 1, bg=BG, bd=BORDER, body=body)


def text(x, y, s, size=12, fill=TEXT, weight=400, anchor="start"):
    s = str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return (
        '<text x="{x}" y="{y}" font-family="{f}" font-size="{s}" font-weight="{w}" '
        'fill="{c}" text-anchor="{a}">{t}</text>'
    ).format(x=x, y=y, f=FONT, s=size, w=weight, c=fill, a=anchor, t=s)


def build_stats(d):
    w, h = 495, 186
    items = [
        ("Stars", fmt(d["stars"])),
        ("Commits", fmt(d["commits"])),
        ("Pull requests", fmt(d["prs"])),
        ("Repos", fmt(d["repos"])),
        ("Followers", fmt(d["followers"])),
    ]
    body = [text(22, 34, "GitHub Stats", 15, TITLE, 600)]
    body.append('<line x1="22" y1="48" x2="{}" y2="48" stroke="{}" stroke-width="1"/>'.format(w - 22, BORDER))
    col = (w - 44) / len(items)
    for i, (label, value) in enumerate(items):
        cx = 22 + col * i + col / 2
        body.append(text(cx, 92, value, 24, TITLE, 700, "middle"))
        body.append(text(cx, 116, label, 11, MUTED, 400, "middle"))
        if i:
            x = 22 + col * i
            body.append('<line x1="{x}" y1="72" x2="{x}" y2="104" stroke="{c}" stroke-width="1"/>'.format(x=x, c=BORDER))
    body.append(text(22, 156, "since 2024 \u00b7 refreshed daily", 10, MUTED))
    return shell(w, h, "\n".join(body))


def build_langs(d):
    w = 495
    langs = sorted(d["langs"].items(), key=lambda kv: kv[1], reverse=True)
    total = sum(v for _, v in langs) or 1
    langs = [(n, v) for n, v in langs if v / total * 100 >= 0.5][:5]
    h = max(186, 72 + 33 * max(len(langs) - 1, 0) + 30)
    body = [text(22, 34, "Top Languages", 15, TITLE, 600)]
    body.append('<line x1="22" y1="48" x2="{}" y2="48" stroke="{}" stroke-width="1"/>'.format(w - 22, BORDER))
    y = 72
    for i, (name, size) in enumerate(langs):
        pct = size / total * 100
        body.append(text(22, y, name, 12, TEXT, 500))
        body.append(text(w - 22, y, "{:.1f}%".format(pct), 12, MUTED, 400, "end"))
        body.append('<rect x="22" y="{}" width="{}" height="5" rx="2.5" fill="{}"/>'.format(y + 8, w - 44, LEVELS[1]))
        body.append(
            '<rect x="22" y="{}" width="{:.1f}" height="5" rx="2.5" fill="{}"/>'.format(
                y + 8, max(3.0, (w - 44) * pct / 100), LEVELS[min(2 + i // 2, 4)]
            )
        )
        y += 33
    return shell(w, h, "\n".join(body))


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "assets"
    os.makedirs(out, exist_ok=True)
    data = collect()
    files = {
        "stats.svg": build_stats(data),
        "langs.svg": build_langs(data),
    }
    for name, svg in files.items():
        path = os.path.join(out, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(svg)
        print("wrote", path, len(svg), "bytes")
    print("date:", datetime.now(timezone.utc).isoformat())


if __name__ == "__main__":
    main()
