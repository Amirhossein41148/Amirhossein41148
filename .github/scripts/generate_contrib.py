#!/usr/bin/env python3
"""Generate assets/contrib.svg from the GitHub contribution calendar.

Stdlib only. In GitHub Actions it queries the GraphQL API with GITHUB_TOKEN.
Set CONTRIB_FIXTURE to a JSON file with a `weeks` list to render offline.
"""

import datetime
import json
import os
import urllib.request
import xml.sax.saxutils as sax

USER = os.environ.get("GH_USER", "Amirhossein41148")
OUT = os.environ.get("CONTRIB_OUT", "assets/contrib.svg")
CELL, GAP = 11, 3
STEP = CELL + GAP
COLORS = ["#211d33", "#4c1d95", "#6d28d9", "#9333ea", "#c084fc"]
QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { weeks { contributionDays { contributionCount date } } }
    }
  }
}
"""


def level(count):
    if count == 0:
        return 0
    if count <= 2:
        return 1
    if count <= 5:
        return 2
    if count <= 9:
        return 3
    return 4


def fetch_weeks():
    fixture = os.environ.get("CONTRIB_FIXTURE")
    if fixture:
        with open(fixture, encoding="utf-8") as fh:
            data = json.load(fh)
        return data["weeks"] if "weeks" in data else data

    now = datetime.datetime.now(datetime.timezone.utc)
    frm = (now - datetime.timedelta(days=364)).strftime("%Y-%m-%dT%H:%M:%SZ")
    to = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    body = json.dumps(
        {"query": QUERY, "variables": {"login": USER, "from": frm, "to": to}}
    ).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"Bearer {os.environ['GH_TOKEN']}",
            "Content-Type": "application/json",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req) as resp:  # noqa: S310 - fixed GitHub API URL
        data = json.load(resp)
    if data.get("errors"):
        raise SystemExit(f"GitHub API error: {data['errors']}")
    calendar = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return calendar["weeks"]


def render(weeks):
    pad_x, pad_top = 16, 44
    width = pad_x * 2 + len(weeks) * STEP - GAP
    height = pad_top + 7 * STEP + 30
    total = sum(d["contributionCount"] for w in weeks for d in w["contributionDays"])

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img">',
        f'<rect width="{width}" height="{height}" rx="12" fill="#0d1117"/>',
        '<text x="16" y="24" fill="#e6edf3" font-family="Segoe UI,Helvetica,Arial,sans-serif" '
        f'font-size="14" font-weight="600">Contributions in the last year</text>',
        '<text x="16" y="38" fill="#8b949e" font-family="Segoe UI,Helvetica,Arial,sans-serif" '
        f'font-size="11">{total:,} contributions</text>',
    ]

    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                   "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    last_month = None
    for col, week in enumerate(weeks):
        days = week["contributionDays"]
        if not days:
            continue
        first = datetime.date.fromisoformat(days[0]["date"])
        if first.month != last_month:
            last_month = first.month
            x = pad_x + col * STEP
            parts.append(
                f'<text x="{x}" y="{pad_top - 6}" fill="#8b949e" '
                f'font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="10">'
                f"{month_names[first.month - 1]}</text>"
            )
        for row, day in enumerate(days):
            count = day["contributionCount"]
            x = pad_x + col * STEP
            y = pad_top + row * STEP
            label = sax.escape(f"{day['date']}: {count} contribution(s)")
            parts.append(
                f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" '
                f'fill="{COLORS[level(count)]}"><title>{label}</title></rect>'
            )

    legend_y = pad_top + 7 * STEP + 4
    legend_x = width - pad_x - 5 * STEP - 38
    parts.append(
        f'<text x="{legend_x - 4}" y="{legend_y + 9}" text-anchor="end" fill="#8b949e" '
        'font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="10">Less</text>'
    )
    for i, color in enumerate(COLORS):
        x = legend_x + i * STEP
        parts.append(
            f'<rect x="{x}" y="{legend_y}" width="{CELL}" height="{CELL}" rx="2" fill="{color}"/>'
        )
    parts.append(
        f'<text x="{legend_x + 5 * STEP + 4}" y="{legend_y + 9}" fill="#8b949e" '
        'font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="10">More</text>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


def main():
    weeks = fetch_weeks()
    if not weeks:
        raise SystemExit("No contribution weeks returned; refusing to overwrite contrib.svg")
    svg = render(weeks)
    directory = os.path.dirname(OUT)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(svg + "\n")
    print(f"Wrote {OUT} ({len(weeks)} weeks)")


if __name__ == "__main__":
    main()
