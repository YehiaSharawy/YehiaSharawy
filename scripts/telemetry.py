#!/usr/bin/env python3
"""Generate assets/telemetry.svg from the GitHub GraphQL API.

Runs inside GitHub Actions (uses GITHUB_TOKEN). No external services, no dependencies.
Usage: python scripts/telemetry.py <username> [--mock]
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from html import escape

USER = sys.argv[1] if len(sys.argv) > 1 else "YehiaSharawy"
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "telemetry.svg")

QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def fetch():
    token = os.environ["GITHUB_TOKEN"]
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if "errors" in payload:
        raise SystemExit(f"GraphQL error: {payload['errors']}")
    return payload["data"]["user"]


def mock():
    import random
    random.seed(4)
    days = [{"date": f"d{i}", "contributionCount": random.choice([0, 0, 1, 2, 3, 5, 8])} for i in range(365)]
    weeks = [{"contributionDays": days[i:i + 7]} for i in range(0, 365, 7)]
    langs = [("C++", 52000), ("Python", 30000), ("QML", 18000), ("C", 9000), ("Svelte", 6000), ("Rust", 3000)]
    return {
        "createdAt": "2020-03-01T00:00:00Z",
        "followers": {"totalCount": 42},
        "repositories": {"totalCount": 24, "nodes": [
            {"stargazerCount": 3, "languages": {"edges": [{"size": s, "node": {"name": n}} for n, s in langs]}}
        ]},
        "contributionsCollection": {
            "totalCommitContributions": 612, "totalPullRequestContributions": 38,
            "totalIssueContributions": 11,
            "contributionCalendar": {"totalContributions": 701, "weeks": weeks},
        },
    }


def build(u):
    cc = u["contributionsCollection"]
    repos = u["repositories"]
    stars = sum(n["stargazerCount"] for n in repos["nodes"])

    lang_bytes = {}
    for n in repos["nodes"]:
        for e in n["languages"]["edges"]:
            lang_bytes[e["node"]["name"]] = lang_bytes.get(e["node"]["name"], 0) + e["size"]
    total = sum(lang_bytes.values()) or 1
    top = sorted(lang_bytes.items(), key=lambda kv: -kv[1])[:6]

    days = [d["contributionCount"] for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    last = days[-30:] if len(days) >= 30 else days
    streak = 0
    for c in reversed(days):
        if c == 0 and streak == 0:
            continue  # allow today to be empty
        if c == 0:
            break
        streak += 1

    W, H = 1200, 420
    AMBER, FG, MID, DIM, LINE, BG = "#E9B44C", "#F2F2F2", "#8A8A8A", "#4A4A4A", "#2A2A2A", "#0A0A0A"
    mono = "font-family=\"'SF Mono','JetBrains Mono',Menlo,Consolas,'Liberation Mono',monospace\""
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%MZ")

    s = []
    a = s.append
    a(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
    a('<defs><pattern id="g" width="40" height="40" patternUnits="userSpaceOnUse">'
      f'<path d="M40 0H0V40" stroke="#151515" fill="none"/></pattern>'
      f'<linearGradient id="a" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{AMBER}" stop-opacity=".25"/>'
      f'<stop offset="1" stop-color="{AMBER}" stop-opacity="0"/></linearGradient>'
      '<style>.b{animation:b 1.6s steps(1) infinite}@keyframes b{50%{opacity:0}}</style></defs>')
    a(f'<rect width="{W}" height="{H}" fill="{BG}"/><rect width="{W}" height="{H}" fill="url(#g)"/>')
    for p in ("M24 44V24H44", f"M{W-44} 24H{W-24}V44", f"M24 {H-44}V{H-24}H44", f"M{W-24} {H-44}V{H-24}H{W-44}"):
        a(f'<path d="{p}" stroke="#E8E8E8" stroke-width="1.5" fill="none"/>')

    # Header
    a(f'<circle class="b" cx="64" cy="62" r="4" fill="{AMBER}"/>')
    a(f'<text x="78" y="66" {mono} font-size="12" fill="{MID}" letter-spacing="3">TELEMETRY  //  @{escape(USER.upper())}</text>')
    a(f'<text x="{W-60}" y="66" {mono} font-size="11" fill="{DIM}" letter-spacing="2" text-anchor="end">LAST SYNC {stamp}</text>')
    a(f'<rect x="60" y="84" width="{W-120}" height="1" fill="{LINE}"/>')

    # KPI row
    kpis = [
        ("CONTRIBUTIONS", cc["contributionCalendar"]["totalContributions"], "LAST 12 MO"),
        ("COMMITS", cc["totalCommitContributions"], "LAST 12 MO"),
        ("PULL REQUESTS", cc["totalPullRequestContributions"], "LAST 12 MO"),
        ("REPOSITORIES", repos["totalCount"], "PUBLIC"),
        ("STARS", stars, "EARNED"),
        ("STREAK", streak, "DAYS ACTIVE"),
    ]
    colw = (W - 120) / len(kpis)
    for i, (label, val, sub) in enumerate(kpis):
        x = 60 + i * colw
        if i:
            a(f'<rect x="{x:.0f}" y="108" width="1" height="74" fill="{LINE}"/>')
        tx = x + (0 if i == 0 else 20)
        a(f'<text x="{tx:.0f}" y="124" {mono} font-size="10" fill="{MID}" letter-spacing="2">{label}</text>')
        a(f'<text x="{tx:.0f}" y="162" font-family="\'Helvetica Neue\',Helvetica,Arial,sans-serif" font-size="34" '
          f'font-weight="300" fill="{FG}">{val:,}</text>')
        a(f'<text x="{tx:.0f}" y="180" {mono} font-size="9" fill="{DIM}" letter-spacing="2">{sub}</text>')

    a(f'<rect x="60" y="204" width="{W-120}" height="1" fill="{LINE}"/>')

    # Activity trace (left)
    gx, gy, gw, gh = 60, 250, 640, 110
    a(f'<text x="{gx}" y="232" {mono} font-size="10" fill="{MID}" letter-spacing="2">ACTIVITY TRACE  //  30 DAYS</text>')
    for k in range(4):
        y = gy + gh * k / 3
        a(f'<line x1="{gx}" y1="{y:.1f}" x2="{gx+gw}" y2="{y:.1f}" stroke="#1C1C1C"/>')
    peak = max(last) or 1
    n = max(len(last) - 1, 1)
    pts = [(gx + gw * i / n, gy + gh - gh * c / peak) for i, c in enumerate(last)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    a(f'<polygon points="{gx},{gy+gh} {line} {gx+gw},{gy+gh}" fill="url(#a)"/>')
    a(f'<polyline points="{line}" fill="none" stroke="{AMBER}" stroke-width="1.6" stroke-linejoin="round"/>')
    lx, ly = pts[-1]
    a(f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="3.5" fill="{FG}"/>')
    a(f'<text x="{gx}" y="{gy+gh+20}" {mono} font-size="9" fill="{DIM}" letter-spacing="2">T-30D</text>')
    a(f'<text x="{gx+gw}" y="{gy+gh+20}" {mono} font-size="9" fill="{DIM}" letter-spacing="2" text-anchor="end">NOW  ·  PEAK {peak}/DAY</text>')

    # Language payload (right)
    px, pw = 760, W - 60 - 760
    a(f'<text x="{px}" y="232" {mono} font-size="10" fill="{MID}" letter-spacing="2">PAYLOAD  //  LANGUAGES</text>')
    for i, (name, b) in enumerate(top):
        y = 256 + i * 22
        pct = b / total
        a(f'<text x="{px}" y="{y+8}" {mono} font-size="11" fill="{FG}" letter-spacing="1">{escape(name.upper())}</text>')
        bx, bw = px + 110, pw - 170
        a(f'<rect x="{bx}" y="{y}" width="{bw}" height="6" fill="#1C1C1C"/>')
        a(f'<rect x="{bx}" y="{y}" width="{max(bw*pct,2):.1f}" height="6" fill="{AMBER if i == 0 else MID}"/>')
        a(f'<text x="{px+pw}" y="{y+8}" {mono} font-size="11" fill="{MID}" text-anchor="end">{pct*100:.1f}%</text>')

    a('</svg>')
    return "\n".join(s)


if __name__ == "__main__":
    data = mock() if "--mock" in sys.argv else fetch()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        f.write(build(data))
    print(f"wrote {os.path.abspath(OUT)}")
