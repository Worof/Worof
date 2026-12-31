"""Draw the profile's stats cards as SVG files, from GitHub's own API."""
import json
import os
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from html import escape
from pathlib import Path

QUERY = """
query($login: String!, $after: String) {
  user(login: $login) {
    followers { totalCount }
    contributionsCollection { contributionCalendar { totalContributions } }
    repositories(first: 100, after: $after, ownerAffiliations: OWNER,
                 isFork: false, privacy: PUBLIC) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes { stargazerCount primaryLanguage { name } }
    }
  }
}
"""


def fetch(login, token):
    repos, after = [], None
    while True:
        body = json.dumps({"query": QUERY, "variables": {"login": login, "after": after}})
        request = urllib.request.Request(
            "https://api.github.com/graphql", body.encode(),
            {"Authorization": f"bearer {token}"})
        with urllib.request.urlopen(request, timeout=30) as response:
            reply = json.load(response)
        if "errors" in reply:
            sys.exit(reply["errors"])
        user = reply["data"]["user"]
        page = user["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        after = page["pageInfo"]["endCursor"]
    return {
        "contributions": user["contributionsCollection"]["contributionCalendar"]["totalContributions"],
        "repos": page["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos),
        "followers": user["followers"]["totalCount"],
        "languages": Counter(r["primaryLanguage"]["name"] for r in repos if r["primaryLanguage"]),
    }


def card(title, note, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="420" height="200" viewBox="0 0 420 200" role="img" aria-label="{escape(title)}">
<style>text{{font-family:'Segoe UI',Ubuntu,Helvetica,Arial,sans-serif}}.t{{fill:#ff8a6b;font-size:17px;font-weight:700}}.n{{fill:#fff6e8;font-size:30px;font-weight:700}}.l{{fill:#b8c2d9;font-size:12px}}.s{{fill:#7f8bab;font-size:10px}}</style>
<rect width="420" height="200" rx="12" fill="#101a2e"/>
<text class="t" x="24" y="34">{escape(title)}</text>
{body}
<text class="s" x="24" y="186">{escape(note)}</text>
</svg>
"""


def stats_card(data, today):
    items = [("contributions", "contributions, last 12 months"), ("repos", "original public repos"),
             ("stars", "stars earned"), ("followers", "followers")]
    body = "\n".join(
        f'<text class="n" x="{24 + (i % 2) * 204}" y="{82 + (i // 2) * 62}">{data[key]:,}</text>'
        f'<text class="l" x="{24 + (i % 2) * 204}" y="{101 + (i // 2) * 62}">{label}</text>'
        for i, (key, label) in enumerate(items))
    return card("On GitHub", f"Updated {today}", body)


def language_card(data, today):
    top = Counter(data["languages"]).most_common(6)
    biggest = top[0][1] if top else 1
    body = "\n".join(
        f'<text class="l" x="24" y="{62 + i * 20}">{escape(name)}</text>'
        f'<rect x="150" y="{54 + i * 20}" width="{max(6, 214 * count / biggest):.0f}" height="8" rx="4" fill="#3fc1c9"/>'
        f'<text class="l" x="396" y="{62 + i * 20}" text-anchor="end">{count}</text>'
        for i, (name, count) in enumerate(top))
    return card("Main language per repo", f"Original public repos, forks left out. Updated {today}", body)


def main():
    if len(sys.argv) > 1:  # draw from a saved JSON file
        data = json.loads(Path(sys.argv[1]).read_text())
    else:
        data = fetch(os.environ["GH_LOGIN"], os.environ["GH_TOKEN"])
    today = datetime.now(timezone.utc).strftime("%d %b %Y")
    Path("assets").mkdir(exist_ok=True)
    Path("assets/stats.svg").write_text(stats_card(data, today))
    Path("assets/languages.svg").write_text(language_card(data, today))


if __name__ == "__main__":
    main()
