"""Generate the README cards from public GitHub data. Python 3.10+, no dependencies."""

import json
import os
from collections import Counter
from math import tau
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
from xml.etree import ElementTree

OWNER = "burakyalim"
ASSETS = Path(__file__).resolve().parents[1] / "assets"
LANGUAGES = {
    ".ts": ("TypeScript", "#65e0cf"),
    ".html": ("HTML", "#ffb47b"),
    ".css": ("CSS", "#91baff"),
}


def github(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-analytics"}
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(f"https://api.github.com{path}", headers=headers), timeout=20) as response:
        return json.load(response)


def repositories():
    page = 1
    while True:
        batch = github(f"/users/{OWNER}/repos?type=owner&per_page=100&page={page}")
        for repo in batch:
            if not repo["private"] and repo["owner"]["login"] == OWNER:
                yield repo
        if len(batch) < 100:
            return
        page += 1


def collect():
    followers = github(f"/users/{OWNER}")["followers"]
    repos = list(repositories())
    projects = components = 0
    sizes = Counter()
    for repo in repos:
        if repo["fork"] or repo["disabled"] or not repo["size"] or repo["name"] == OWNER:
            continue
        name = quote(repo["name"], safe="")
        branch = quote(repo["default_branch"], safe="")
        data = github(f"/repos/{OWNER}/{name}/git/trees/{branch}?recursive=1")
        if data["truncated"]:
            raise RuntimeError(f"Incomplete file tree for {name}. Keeping previous graphics.")
        files = [f for f in data["tree"] if f["type"] == "blob" and f["mode"] != "120000"]
        if not any(f["path"] == "angular.json" for f in files):
            continue
        projects += 1
        for item in files:
            path = item["path"]
            if not path.startswith("src/") or "/node_modules/" in path:
                continue
            components += path.endswith(".component.ts")
            extension = Path(path).suffix.lower()
            if extension in LANGUAGES:
                sizes[extension] += item["size"]
    return (len(repos), followers, projects, components), sizes


def card(title, description, icon, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="398" height="184" viewBox="0 0 398 184" role="img" aria-labelledby="title desc">
  <title id="title">{title}</title>
  <desc id="desc">{description}</desc>
  <rect x=".5" y=".5" width="397" height="183" rx="14" fill="#0b2034" stroke="#224157"/>
  <g fill="#f4f8f9" font-family="Segoe UI, Helvetica, Arial, sans-serif">
    <g transform="translate(21 16)" fill="none" stroke="#65e0cf" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round">{icon}</g>
    <text x="53" y="32" font-size="17" font-weight="600">{title}</text>
    <path stroke="#27445b" d="M21 48H377"/>
    {body}
  </g>
</svg>
"""


def overview(numbers):
    labels = ["Public repositories", "Followers", "Angular projects", "Angular components"]
    description = ". ".join(f"{label} {n}" for label, n in zip(labels, numbers))
    icon = '<path d="M1 11h4l3-8 4 15 3-9h5"/>'
    cells = ['<path d="M198 63v105" stroke="#27445b"/>']
    for i, (label, count) in enumerate(zip(labels, numbers)):
        x, y = 22 + (i % 2) * 198, 86 + (i // 2) * 60
        cells.append(f'<text x="{x}" y="{y}" font-size="27" font-weight="700">{count:,}</text>')
        cells.append(f'<text x="{x}" y="{y+19}" font-size="14" fill="#bfd3e2">{label}</text>')
    return card("Public profile", description, icon, "\n    ".join(cells))


def languages(sizes):
    total = sum(sizes.values())
    icon = '<path d="m6 5-5 5 5 5M14 5l5 5-5 5M12 2l-4 16"/>'
    if not total:
        return card("Angular source code", "No matching source files.", icon,
                    '<text x="22" y="120">No matching source files</text>')
    elements = ['<text x="83" y="122" font-size="16" font-weight="600" text-anchor="middle">src/</text>']
    descriptions = []
    circumference = tau * 44
    offset = 0.0
    for i, (extension, (name, color)) in enumerate(LANGUAGES.items()):
        share = 100 * sizes[extension] / total
        length = circumference * share / 100
        descriptions.append(f"{name} {share:.1f}%")
        y = 90 + i * 31
        elements.extend([
            f'<circle cx="83" cy="116" r="44" fill="none" stroke="{color}" stroke-width="15" '
            f'stroke-dasharray="{length:.5f} {circumference:.5f}" stroke-dashoffset="{-offset:.5f}" '
            'transform="rotate(-90 83 116)"/>',
            f'<circle cx="169" cy="{y-5}" r="5" fill="{color}"/>',
            f'<text x="185" y="{y}" font-size="15" fill="#ddeaf2">{name}</text>',
            f'<text x="374" y="{y}" font-size="15" font-weight="600" text-anchor="end">{share:.1f}%</text>',
        ])
        offset += length
    return card("Angular source code", ", ".join(descriptions) + " by file size.", icon,
                "\n    ".join(elements))


if __name__ == "__main__":
    numbers, sizes = collect()
    cards = {"overview.svg": overview(numbers), "languages.svg": languages(sizes)}
    for name, content in cards.items():
        ElementTree.fromstring(content)
        (ASSETS / name).write_text(content, encoding="utf-8", newline="\n")
    print("Profile metrics:", numbers, "Source bytes:", dict(sizes))
