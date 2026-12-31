#!/usr/bin/env python3
"""
Generates a self-hosted Matrix-themed GitHub Telemetry SVG (assets/stats-console.svg)
using the GitHub GraphQL API so the profile README never depends on third-party
github-readme-stats instances.
"""

import json
import os
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone

USERNAME = os.environ.get("GITHUB_USERNAME", "sanjiivsingh")
OUTPUT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "assets",
    "stats-console.svg",
)

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      nodes {
        stargazerCount
        isPrivate
        primaryLanguage { name color }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
    }
  }
}
"""


def get_token() -> str:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        return token.strip()
    try:
        out = subprocess.check_output(["gh", "auth", "token"], text=True).strip()
        if out:
            return out
    except Exception:
        pass
    raise RuntimeError("No GITHUB_TOKEN or gh auth token available.")


def fetch_stats(token: str) -> dict:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "matrix-telemetry-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL errors: {data['errors']}")
    return data["data"]["user"]


def render_svg(user: dict) -> str:
    repos = user["repositories"]["nodes"]
    public_repos = sum(1 for r in repos if not r["isPrivate"])
    total_stars = sum(r["stargazerCount"] for r in repos)
    contrib = user["contributionsCollection"]
    commits = contrib["totalCommitContributions"] + contrib["restrictedContributionsCount"]
    prs = contrib["totalPullRequestContributions"]
    followers = user["followers"]["totalCount"]

    # Language breakdown across owned non-fork repos
    lang_counts: dict[str, int] = {}
    for r in repos:
        lang = (r.get("primaryLanguage") or {}).get("name")
        if lang:
            lang_counts[lang] = lang_counts.get(lang, 0) + 1

    total_lang_repos = sum(lang_counts.values()) or 1
    top_langs = sorted(lang_counts.items(), key=lambda x: x[1], reverse=True)[:4]
    lang_colors = {
        "HCL": "#39f58b",
        "TypeScript": "#40c8ff",
        "Python": "#facc15",
        "Shell": "#a78bfa",
        "HTML": "#fb7185",
    }

    # Build stacked language bar segments (width = 435px)
    bar_x = 30
    bar_total_w = 435
    bar_segments = []
    legend_items = []
    cur_x = bar_x
    for idx, (lang, count) in enumerate(top_langs):
        pct = (count / total_lang_repos) * 100
        seg_w = round((count / total_lang_repos) * bar_total_w, 1)
        if idx == len(top_langs) - 1:
            seg_w = round((bar_x + bar_total_w) - cur_x, 1)
        color = lang_colors.get(lang, "#8affb5")
        bar_segments.append(
            f'<rect x="{cur_x}" y="152" width="{max(seg_w, 2)}" height="7" fill="{color}" opacity="0.9"/>'
        )
        lx = 30 + idx * 112
        legend_items.append(
            f'<circle cx="{lx + 4}" cy="174" r="3.5" fill="{color}"/>'
            f'<text x="{lx + 12}" y="177.5" font-family="ui-monospace, Menlo, Consolas, monospace" '
            f'font-size="10.5" fill="#d1fae5">{lang} {pct:.0f}%</text>'
        )
        cur_x += seg_w

    updated_str = datetime.now(timezone.utc).strftime("%Y-%m-%d UTC")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="495" height="195" viewBox="0 0 495 195" role="img" aria-label="Sanjeev Singh GitHub Telemetry Console">
  <defs>
    <linearGradient id="hudBorder" x1="0" y1="0" x2="495" y2="195" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#39f58b" stop-opacity="0.55"/>
      <stop offset="50%" stop-color="#0b3d22"/>
      <stop offset="100%" stop-color="#40c8ff" stop-opacity="0.45"/>
    </linearGradient>
    <linearGradient id="hudScan" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#39f58b" stop-opacity="0"/>
      <stop offset="50%" stop-color="#39f58b" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#39f58b" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="langClip">
      <rect x="30" y="152" width="435" height="7" rx="3.5"/>
    </clipPath>
  </defs>

  <rect x="1" y="1" width="493" height="193" rx="10" fill="#050b08" stroke="url(#hudBorder)" stroke-width="1.5"/>

  <!-- Subtle vertical scanline -->
  <rect x="2" y="-36" width="491" height="36" fill="url(#hudScan)">
    <animate attributeName="y" values="-36;195" dur="5.5s" repeatCount="indefinite"/>
  </rect>

  <!-- Header -->
  <circle cx="28" cy="27" r="4" fill="#39f58b">
    <animate attributeName="opacity" values="1;0.3;1" dur="2s" repeatCount="indefinite"/>
  </circle>
  <text x="40" y="31" font-family="ui-monospace, Menlo, Consolas, monospace" font-size="13.5" font-weight="700" fill="#39f58b" letter-spacing="0.8">GITHUB TELEMETRY</text>
  <text x="465" y="31" text-anchor="end" font-family="ui-monospace, Menlo, Consolas, monospace" font-size="10.5" fill="#6ee7b7" opacity="0.75">{updated_str}</text>
  <line x1="24" y1="44" x2="471" y2="44" stroke="#0b3d22" stroke-width="1"/>

  <!-- 2x2 Telemetry Grid -->
  <g font-family="ui-monospace, Menlo, Consolas, monospace">
    <!-- Commits -->
    <text x="30" y="70" font-size="11" fill="#9ca3af">COMMITS (12M)</text>
    <text x="30" y="92" font-size="22" font-weight="800" fill="#f3fff7">{commits:,}</text>

    <!-- Public Repos -->
    <text x="260" y="70" font-size="11" fill="#9ca3af">PUBLIC REPOS</text>
    <text x="260" y="92" font-size="22" font-weight="800" fill="#40c8ff">{public_repos}</text>

    <!-- Stars -->
    <text x="30" y="118" font-size="11" fill="#9ca3af">TOTAL STARS</text>
    <text x="30" y="138" font-size="18" font-weight="700" fill="#39f58b">{total_stars}</text>

    <!-- PRs & Followers -->
    <text x="260" y="118" font-size="11" fill="#9ca3af">PULL REQUESTS · FOLLOWERS</text>
    <text x="260" y="138" font-size="18" font-weight="700" fill="#d1fae5">{prs} PRs · {followers} Followers</text>
  </g>

  <!-- Language Distribution Bar -->
  <rect x="30" y="152" width="435" height="7" rx="3.5" fill="#0b2416"/>
  <g clip-path="url(#langClip)">
    {"".join(bar_segments)}
  </g>
  {"".join(legend_items)}
</svg>
"""


def main() -> int:
    token = get_token()
    user = fetch_stats(token)
    svg = render_svg(user)
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"Generated {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
