"""Render the profile widgets (widgets/*.svg) from live GitHub and PyPI data.

Any failed request aborts the run, so the last good widgets stay in place.
"""

import json
import os
import sys
import urllib.request
from datetime import date
from html import escape
from pathlib import Path

USER = "NightzDev"
TOKEN = os.environ.get("GITHUB_TOKEN", "")

PAPER, INK, GRAY, FAINT = "#f4efe3", "#1d1c1a", "#5b564c", "#d9d2c1"
STRIPES = ["#61bb46", "#fdb827", "#f5821f", "#e03a3e", "#963d97", "#009ddc"]
SERIF = "Times,'Times New Roman','Liberation Serif',serif"

# repo, description, PyPI package (or None), pixel icon
PROJECTS = [
    ("memprofilerx", "A memory profiler for Python.", "memprofilerx", """
..#..#..#..#..
..#..#..#..#..
##############
#............#
#..########..#
#..#......#..#
#..#......#..#
#..########..#
#............#
##############
..#..#..#..#..
..#..#..#..#..
"""),
    ("scanme", "Recon for authorized security testing.", None, """
...#####......
..#.....#.....
.#.......#....
#.........#...
#.........#...
#.........#...
#.........#...
.#.......#....
..#.....###...
...#####.###..
..........###.
...........##.
"""),
]


def get(url, body=None, token=""):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


def fetch_weeks():
    """Return [(first day, contributions)] for each week of the last year."""
    query = (
        "query($login:String!){user(login:$login){contributionsCollection"
        "{contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"
    )
    res = get(
        "https://api.github.com/graphql",
        {"query": query, "variables": {"login": USER}},
        TOKEN,
    )
    calendar = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return [
        (
            date.fromisoformat(week["contributionDays"][0]["date"]),
            sum(day["contributionCount"] for day in week["contributionDays"]),
        )
        for week in calendar["weeks"]
    ]


def text(x, y, size, content, fill=INK, condense=0.88):
    return (
        f'<text transform="translate({x} {y}) scale({condense} 1)" '
        f'font-size="{size}" fill="{fill}">{escape(content)}</text>'
    )


def card(width, height, label, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}" '
        f'font-family="{SERIF}">\n'
        f'<rect width="{width}" height="{height}" rx="10" fill="{PAPER}"/>\n'
        + "\n".join(body)
        + "\n</svg>\n"
    )


def activity(weeks):
    total = sum(count for _, count in weeks)
    peak = max(count for _, count in weeks) or 1
    left, right, base, tall = 380, 929, 196, 136
    step = (right - left) / len(weeks)
    bar = step * 0.62
    body = [
        text(56, 142, 92, f"{total:,}", condense=0.84),
        text(60, 184, 26, "contributions in the last year", GRAY),
    ]
    peak_done = False
    for i, (day, count) in enumerate(weeks):
        x = left + i * step
        if day.day <= 7 and day.month % 3 == 1:
            body.append(text(round(x, 1), 230, 18, day.strftime("%b"), GRAY))
        if not count:
            body.append(
                f'<rect x="{x:.1f}" y="{base - 2}" width="{bar:.1f}" height="2" fill="{FAINT}"/>'
            )
            continue
        h = max(tall * count / peak, 4)
        if count == peak and not peak_done:  # the best week wears the stripes
            peak_done = True
            for j, color in enumerate(STRIPES):
                body.append(
                    f'<rect x="{x:.1f}" y="{base - h + j * h / 6:.1f}" '
                    f'width="{bar:.1f}" height="{h / 6 + 0.3:.1f}" fill="{color}"/>'
                )
        else:
            body.append(
                f'<rect x="{x:.1f}" y="{base - h:.1f}" width="{bar:.1f}" '
                f'height="{h:.1f}" fill="{INK}"/>'
            )
    return card(985, 270, f"{total:,} contributions in the last year", body)


def project(name, description, package, icon):
    repo = get(f"https://api.github.com/repos/{USER}/{name}", token=TOKEN)
    facts = [repo["language"]]
    if package:
        version = get(f"https://pypi.org/pypi/{package}/json")["info"]["version"]
        facts.append(f"{version} on PyPI")
    if repo["stargazers_count"]:
        stars = repo["stargazers_count"]
        facts.append(f"{stars:,} star" + ("" if stars == 1 else "s"))
    size = 4
    pixels = "".join(
        f'<rect x="{400 + c * size}" y="{34 + r * size}" width="{size}" height="{size}"/>'
        for r, line in enumerate(icon.strip().splitlines())
        for c, char in enumerate(line)
        if char == "#"
    )
    body = [
        f'<g fill="{INK}" shape-rendering="crispEdges">{pixels}</g>',
        text(34, 72, 44, name),
        text(35, 110, 23, description, GRAY),
    ]
    body += [
        f'<rect x="35" y="{143 + i * 2}" width="14" height="2" fill="{color}"/>'
        for i, color in enumerate(STRIPES)
    ]
    body.append(text(59, 155, 19, ", ".join(facts), GRAY))
    return card(490, 185, f"{name}: {description}", body)


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "widgets")
    files = {"activity.svg": activity(fetch_weeks())}
    for spec in PROJECTS:
        files[f"{spec[0]}.svg"] = project(*spec)
    out.mkdir(exist_ok=True)
    for name, svg in files.items():
        (out / name).write_text(svg, encoding="utf-8", newline="\n")
        print(f"wrote {out / name}")


if __name__ == "__main__":
    main()
