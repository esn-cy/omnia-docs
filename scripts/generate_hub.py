#!/usr/bin/env python3
"""Generate a Zensical hub index page by discovering GitHub Pages repositories in an organization."""

from __future__ import annotations

import argparse
import json
import os
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

LOGO_CANDIDATE_PATHS = (
    "assets/images/logo.svg",
    "assets/image/logo.svg",
)


def _github_get(url: str, token: str | None) -> bytes | None:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "omnia-docs-hub-generator",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read()
    except urllib.error.URLError:
        return None


def _fetch_zensical_meta(full_name: str, default_branch: str, token: str | None) -> dict[str, str]:
    raw_url = f"https://raw.githubusercontent.com/{full_name}/{default_branch}/docs/zensical.toml"
    data = _github_get(raw_url, token)
    if not data:
        return {}
    try:
        parsed = tomllib.loads(data.decode("utf-8"))
        project = parsed.get("project", {})
        return {
            "site_name": str(project.get("site_name", "")).strip(),
            "site_description": str(project.get("site_description", "")).strip(),
            "site_url": str(project.get("site_url", "")).strip(),
        }
    except Exception:
        return {}


def _fetch_project_logo(
    full_name: str,
    default_branch: str,
    repo_name: str,
    logos_dir: Path,
    token: str | None,
) -> str | None:
    for rel_path in LOGO_CANDIDATE_PATHS:
        raw_url = f"https://raw.githubusercontent.com/{full_name}/{default_branch}/{rel_path}"
        data = _github_get(raw_url, token)
        if data:
            logos_dir.mkdir(parents=True, exist_ok=True)
            logo_file = logos_dir / f"{repo_name}.svg"
            logo_file.write_bytes(data)
            return f"assets/logos/{repo_name}.svg"
    return None


def discover_projects(
    org: str,
    root_domain: str,
    logos_dir: Path,
    token: str | None,
) -> list[dict[str, str]]:
    projects: list[dict[str, str]] = []
    page = 1
    org_site_repo = f"{org.lower()}.github.io"

    while True:
        url = f"https://api.github.com/orgs/{org}/repos?per_page=100&page={page}&type=public"
        raw = _github_get(url, token)
        if not raw:
            break
        repos = json.loads(raw.decode("utf-8"))
        if not repos:
            break

        for repo in repos:
            name = repo.get("name", "")
            if not repo.get("has_pages") or repo.get("archived") or name.lower() == org_site_repo:
                continue

            full_name = repo.get("full_name", f"{org}/{name}")
            default_branch = repo.get("default_branch", "master")
            meta = _fetch_zensical_meta(full_name, default_branch, token)
            if not meta:
                continue
            logo_href = _fetch_project_logo(full_name, default_branch, name, logos_dir, token)

            title = meta.get("site_name") or name.replace("-", " ").replace("_", " ").title()
            description = meta.get("site_description") or (repo.get("description") or "").strip()
            docs_url = meta.get("site_url") or f"https://{root_domain}/{name}/"

            projects.append({
                "name": name,
                "title": title,
                "description": description,
                "docs_url": docs_url,
                "repo_url": repo.get("html_url", f"https://github.com/{full_name}"),
                "logo": logo_href or "",
            })

        if len(repos) < 100:
            break
        page += 1

    projects.sort(key=lambda p: p["title"].lower())
    return projects


def render_hub_markdown(title: str, intro: str, projects: list[dict[str, str]]) -> str:
    lines: list[str] = [
        "---",
        "hide:",
        "  - navigation",
        "  - toc",
        "---",
        "",
        "<style>",
        '@import url("https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:opsz,wght,FILL,GRAD@20,500,0,0&icon_names=code,menu_book");',
        '.md-search, [for="__search"] { display: none !important; }',
        ".omnia-hub-card-header { display: inline-flex; align-items: center; gap: 0.6rem; }",
        ".omnia-hub-card-logo { width: 28px; height: 28px; object-fit: contain; flex-shrink: 0; }",
        ".md-typeset .grid.cards > ul > li { display: flex !important; flex-direction: column; }",
        ".md-typeset .grid.cards > ul > li > p:last-child { margin-top: auto !important; padding-top: 0.75rem; margin-bottom: 0; }",
        ".omnia-hub-actions { display: flex; flex-wrap: wrap; gap: 0.5rem; }",
        ".omnia-hub-btn { display: inline-flex !important; align-items: center; gap: 0.4rem; padding: 0.4rem 0.85rem !important; font-size: 0.8rem !important; }",
        ".omnia-hub-btn .material-symbols-outlined { font-size: 18px; line-height: 1; }",
        "</style>",
        "",
        f"# {title}",
        "",
        intro,
        "",
    ]

    if not projects:
        lines.append("_No published project documentation sites were found yet._")
        return "\n".join(lines) + "\n"

    lines.append('<div class="grid cards" markdown>')
    lines.append("")
    for project in projects:
        if project["logo"]:
            header = (
                f'<span class="omnia-hub-card-header">'
                f'<img class="omnia-hub-card-logo" src="{project["logo"]}" alt="" />'
                f'<strong>{project["title"]}</strong>'
                f"</span>"
            )
        else:
            header = f"**{project['title']}**"

        lines.append(f"-   {header}")
        lines.append("")
        lines.append("    ---")
        lines.append("")
        if project["description"]:
            lines.append(f"    {project['description']}")
            lines.append("")
        lines.append(
            '    <span class="omnia-hub-actions">'
            f'<a class="md-button md-button--primary omnia-hub-btn" href="{project["docs_url"]}">'
            '<span class="material-symbols-outlined" aria-hidden="true">menu_book</span>'
            "<span>Open Documentation</span></a>"
            f'<a class="md-button omnia-hub-btn" href="{project["repo_url"]}" target="_blank" rel="noopener noreferrer">'
            '<span class="material-symbols-outlined" aria-hidden="true">code</span>'
            "<span>GitHub</span></a>"
            "</span>"
        )
        lines.append("")
    lines.append("</div>")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a Zensical hub index from GitHub org Pages repos.")
    parser.add_argument("--org", required=True, help="GitHub organization name (e.g. esn-cy)")
    parser.add_argument("--root-domain", required=True, help="Root docs domain (e.g. docs.esncy.org)")
    parser.add_argument("--output", type=Path, default=Path(".wiki/Home.md"), help="Output Markdown path")
    parser.add_argument("--title", default="Documentation Hub", help="Page heading")
    parser.add_argument(
        "--intro",
        default="Browse documentation and API references for all published projects.",
        help="Introductory paragraph",
    )
    args = parser.parse_args()

    token = os.environ.get("GITHUB_TOKEN")
    logos_dir = args.output.parent / "assets/logos"
    projects = discover_projects(args.org, args.root_domain, logos_dir, token)
    markdown = render_hub_markdown(args.title, args.intro, projects)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(markdown, encoding="utf-8")


if __name__ == "__main__":
    main()
