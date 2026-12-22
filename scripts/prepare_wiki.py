#!/usr/bin/env python3
"""Prepare a cloned GitHub Wiki for building with Zensical.

Supports PHPDoc (`phpdoc`), Dokka v2 (`dokka`), or Wiki-only (`none`) repositories.
Expected to be run from the caller repository's `docs/` directory (or with explicit path arguments).
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

WIKI_META_FILES = {"_Sidebar.md", "_Footer.md", "_Header.md"}

MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
WIKI_LINK_RE = re.compile(r"\[\[([^\]]+)\]\]")
API_REF_RE = re.compile(r"<!--\s*api-ref\s*\n(.*?)\n\s*-->", re.DOTALL)

GITHUB_ALERTS = {
    "NOTE": "!!! note",
    "TIP": "!!! tip",
    "IMPORTANT": '!!! info "Important"',
    "WARNING": "!!! warning",
    "CAUTION": '!!! danger "Caution"',
}
ALERT_HEADER_RE = re.compile(r"^>\s*\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*$", re.IGNORECASE)


def _ignore_dotfiles(_dir: str, names: list[str]) -> set[str]:
    return {name for name in names if name.startswith(".") or name in WIKI_META_FILES}


def copy_wiki_to_docs(
    wiki_dir: Path,
    content_dir: Path,
    repo_root: Path,
    default_logo: Path | None = None,
) -> None:
    if content_dir.exists():
        shutil.rmtree(content_dir)
    content_dir.mkdir(parents=True, exist_ok=True)

    if wiki_dir.exists():
        for item in wiki_dir.iterdir():
            if item.name.startswith(".") or item.name in WIKI_META_FILES:
                continue
            target = content_dir / item.name
            if item.is_dir():
                shutil.copytree(item, target, ignore=_ignore_dotfiles)
            else:
                shutil.copy2(item, target)

    home_md = content_dir / "Home.md"
    index_md = content_dir / "index.md"
    readme_md = repo_root / "README.md"
    if home_md.exists() and not index_md.exists():
        home_md.rename(index_md)
    elif not index_md.exists() and readme_md.exists():
        shutil.copy2(readme_md, index_md)

    logo_src = repo_root / "assets/images/logo.svg"
    if not logo_src.exists() and default_logo and default_logo.exists():
        logo_src = default_logo
    if logo_src.exists():
        logo_dst = content_dir / "assets/images/logo.svg"
        logo_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(logo_src, logo_dst)


def rewrite_wiki_links(content_dir: Path) -> None:
    md_files: dict[str, Path] = {}
    for md_path in content_dir.rglob("*.md"):
        rel = md_path.relative_to(content_dir)
        md_files[md_path.stem] = rel
        md_files[md_path.stem.lower()] = rel

    def resolve_page(target: str, current_md: Path) -> str | None:
        key = target.strip()
        rel_target: Path | None = None
        if key.lower() == "home" and "index" in md_files:
            rel_target = md_files["index"]
        elif key in md_files:
            rel_target = md_files[key]
        elif key.replace(" ", "-") in md_files:
            rel_target = md_files[key.replace(" ", "-")]
        elif key.lower() in md_files:
            rel_target = md_files[key.lower()]

        if rel_target is None:
            return None

        current_rel_dir = current_md.relative_to(content_dir).parent
        rel_href = os.path.relpath(rel_target, start=current_rel_dir)
        return Path(rel_href).as_posix()

    for md_path in content_dir.rglob("*.md"):
        def replace_md_link(match: re.Match[str], path: Path = md_path) -> str:
            label, href = match.group(1), match.group(2)
            if re.match(r"^(?:https?:|mailto:|#|/)", href):
                return match.group(0)
            page, sep, anchor = href.partition("#")
            if "." in Path(page).name:
                return match.group(0)
            resolved = resolve_page(page, path)
            if not resolved:
                return match.group(0)
            return f"[{label}]({resolved}{sep}{anchor})"

        def replace_wiki_link(match: re.Match[str], path: Path = md_path) -> str:
            inner = match.group(1).strip()
            if "|" in inner:
                label, page = (part.strip() for part in inner.split("|", 1))
            else:
                label = page = inner
            resolved = resolve_page(page, path)
            if not resolved:
                return match.group(0)
            return f"[{label}]({resolved})"

        text = md_path.read_text(encoding="utf-8")
        updated = WIKI_LINK_RE.sub(replace_wiki_link, text)
        updated = MD_LINK_RE.sub(replace_md_link, updated)
        if updated != text:
            md_path.write_text(updated, encoding="utf-8")


def convert_github_alerts(content_dir: Path) -> None:
    """Convert GitHub blockquote alerts (> [!NOTE], etc.) into Zensical admonitions."""
    for md_path in content_dir.rglob("*.md"):
        lines = md_path.read_text(encoding="utf-8").splitlines()
        out: list[str] = []
        in_fence = False
        i = 0

        while i < len(lines):
            line = lines[i]
            if line.lstrip().startswith("```"):
                in_fence = not in_fence
                out.append(line)
                i += 1
                continue

            if not in_fence:
                match = ALERT_HEADER_RE.match(line)
                if match:
                    alert_type = match.group(1).upper()
                    out.append(GITHUB_ALERTS[alert_type])
                    i += 1
                    while i < len(lines) and lines[i].startswith(">"):
                        body = lines[i][1:]
                        if body.startswith(" "):
                            body = body[1:]
                        out.append(f"    {body}" if body else "")
                        i += 1
                    continue

            out.append(line)
            i += 1

        updated = "\n".join(out) + "\n"
        if updated != md_path.read_text(encoding="utf-8"):
            md_path.write_text(updated, encoding="utf-8")


def _dokka_slug(name: str) -> str:
    """Convert a Kotlin identifier to Dokka's HTML path slug (e.g. StatusIcons -> -status-icons)."""
    return re.sub(r"([A-Z])", lambda m: f"-{m.group(1).lower()}", name)


def _format_phpdoc_ref(symbol: str, base_url: str) -> tuple[str, str]:
    if "::" in symbol:
        fqcn, member = symbol.split("::", 1)
        anchor = f"#method_{member.rstrip('()')}"
        label = f"{fqcn.split('\\')[-1]}::{member}"
    else:
        fqcn, anchor = symbol, ""
        label = fqcn.split("\\")[-1]

    slug = fqcn.lstrip("\\").replace("\\", "-")
    href = f"{base_url}classes/{slug}.html{anchor}"
    return label, href


def _format_dokka_ref(symbol: str, base_url: str) -> tuple[str, str]:
    """Resolve a Dokka v2 symbol reference.

    Supported formats:
      - `module:pkg.ClassName`              -> `{base_url}{module}/{pkg}/-class-name/index.html`
      - `module:pkg.ClassName#member`       -> `{base_url}{module}/{pkg}/-class-name/member.html`
      - `module:pkg.topLevelFunction()`     -> `{base_url}{module}/{pkg}/top-level-function.html`
    """
    module = ""
    rest = symbol
    if ":" in symbol:
        module, rest = symbol.split(":", 1)
        module = module.strip("/") + "/"

    member = ""
    if "#" in rest:
        rest, member = rest.split("#", 1)

    is_function = rest.endswith("()")
    clean_rest = rest.rstrip("()")
    pkg, _, simple = clean_rest.rpartition(".")

    if member:
        clean_member = member.rstrip("()")
        label = f"{simple}.{member}"
        href = f"{base_url}{module}{pkg}/{_dokka_slug(simple)}/{_dokka_slug(clean_member)}.html"
    elif is_function or (simple and simple[0].islower()):
        label = rest
        href = f"{base_url}{module}{pkg}/{_dokka_slug(simple)}.html"
    else:
        label = simple or clean_rest
        href = f"{base_url}{module}{pkg}/{_dokka_slug(simple)}/index.html"

    return label, href


def inject_api_refs(content_dir: Path, api_url: str, api_engine: str) -> None:
    """Replace invisible `<!-- api-ref ... -->` blocks with Zensical API Reference admonitions."""
    if api_engine == "none":
        for md_path in content_dir.rglob("*.md"):
            text = md_path.read_text(encoding="utf-8")
            updated = API_REF_RE.sub("", text)
            if updated != text:
                md_path.write_text(updated, encoding="utf-8")
        return

    base_url = api_url.rstrip("/") + "/"
    engine_label = "PHPDoc" if api_engine == "phpdoc" else "Dokka API reference"

    def render_block(match: re.Match[str]) -> str:
        lines = [line.strip() for line in match.group(1).splitlines() if line.strip()]
        if not lines:
            return ""

        items: list[str] = []
        for entry in lines:
            if "|" in entry:
                symbol, description = (part.strip() for part in entry.split("|", 1))
            else:
                symbol, description = entry, ""

            if api_engine == "phpdoc":
                label, href = _format_phpdoc_ref(symbol, base_url)
            else:
                label, href = _format_dokka_ref(symbol, base_url)

            link = f'[`{label}`]({href}){{ target="_blank" }}'
            items.append(f"    * {link}: {description}" if description else f"    * {link}")

        return (
            "---\n\n"
            '!!! info "API Reference"\n'
            f"    For full signatures, parameters, and return types, see the generated {engine_label}:\n\n"
            + "\n".join(items)
        )

    for md_path in content_dir.rglob("*.md"):
        text = md_path.read_text(encoding="utf-8")
        updated = API_REF_RE.sub(render_block, text)
        if updated != text:
            md_path.write_text(updated, encoding="utf-8")


def generate_changelog(repo_root: Path, content_dir: Path, repo_url: str, site_name: str) -> None:
    """Generate Changelog.md from the repository's git tags and commit history."""
    repo_url = repo_url.rstrip("/")
    record_sep = "\x1e"
    field_sep = "\x1f"
    fmt = f"%H{field_sep}%h{field_sep}%ad{field_sep}%D{field_sep}%s{field_sep}%b{record_sep}"

    result = subprocess.run(
        ["git", "-C", str(repo_root), "log", "--date=short", f"--pretty=format:{fmt}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0 or not result.stdout.strip():
        return

    tag_re = re.compile(r"tag:\s*([^,\s]+)")
    releases: list[dict[str, object]] = []
    current_release: dict[str, object] | None = None

    for raw_record in result.stdout.split(record_sep):
        raw_record = raw_record.strip()
        if not raw_record:
            continue
        parts = raw_record.split(field_sep)
        if len(parts) < 6:
            continue
        full_hash, short_hash, commit_date, refs, subject, body = parts[:6]
        tags = tag_re.findall(refs)

        if tags:
            current_release = {"tag": tags[0], "date": commit_date, "commits": []}
            releases.append(current_release)
        elif current_release is None:
            current_release = {"tag": None, "date": commit_date, "commits": []}
            releases.append(current_release)

        current_release["commits"].append({
            "hash": full_hash,
            "short": short_hash,
            "date": commit_date,
            "subject": subject.strip(),
            "body": body.strip(),
        })

    if not releases:
        return

    lines: list[str] = [
        "# Changelog",
        "",
        f"Automatically generated from the {site_name} git commit history and release tags.",
        "",
    ]

    for release in releases:
        tag = release["tag"]
        date = release["date"]
        if tag:
            lines.append(f"## [{tag}]({repo_url}/releases/tag/{tag}) ({date})")
        else:
            lines.append("## Unreleased")
        lines.append("")

        for commit in release["commits"]:
            commit_link = f"[`{commit['short']}`]({repo_url}/commit/{commit['hash']})"
            lines.append(f"### {commit['subject']} ({commit_link})")
            if commit["body"]:
                lines.append("")
                for body_line in commit["body"].splitlines():
                    lines.append(body_line)
            lines.append("")

    (content_dir / "Changelog.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def format_title(stem: str) -> str:
    return stem.replace("-", " ").replace("_", " ").strip()


def escape_toml(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def build_config(
    config_path: Path,
    output_path: Path,
    content_dir: Path,
    api_engine: str,
    base_config_path: Path | None = None,
    api_url_override: str | None = None,
) -> None:
    raw_toml = config_path.read_text(encoding="utf-8")
    parsed = tomllib.loads(raw_toml)
    project = parsed.get("project", {})

    # Append shared base theme/markdown config if the caller config omitted them
    combined_toml = raw_toml
    if base_config_path and base_config_path.exists():
        if "theme" not in project and "markdown_extensions" not in project:
            combined_toml = raw_toml.rstrip() + "\n\n" + base_config_path.read_text(encoding="utf-8")

    if "nav" in project:
        output_path.write_text(combined_toml, encoding="utf-8")
        return

    site_url = project.get("site_url", "https://omnia.esncy.org/").rstrip("/") + "/"
    api_url = api_url_override or f"{site_url}api/"

    nav_entries: list[str] = []
    if (content_dir / "index.md").exists():
        nav_entries.append('  { "Home" = "index.md" },')

    for page in sorted(p for p in content_dir.glob("*.md") if p.name not in {"index.md", "Changelog.md"}):
        title = escape_toml(format_title(page.stem))
        nav_entries.append(f'  {{ "{title}" = "{escape_toml(page.name)}" }},')

    section_dirs = sorted(
        (d for d in content_dir.iterdir() if d.is_dir() and any(d.glob("*.md"))),
        key=lambda d: (0 if d.name == "User Manual" else 1 if d.name == "Developer Guide" else 2, d.name),
    )
    for section_dir in section_dirs:
        section_title = escape_toml(format_title(section_dir.name))
        pages = sorted(section_dir.glob("*.md"))
        page_lines = []
        for page in pages:
            page_title = escape_toml(format_title(page.stem))
            rel_posix = escape_toml(page.relative_to(content_dir).as_posix())
            page_lines.append(f'      {{ "{page_title}" = "{rel_posix}" }},')
        nav_entries.append(
            f'  {{\n    "{section_title}" = [\n' + "\n".join(page_lines) + "\n    ]\n  },"
        )

    if (content_dir / "Changelog.md").exists():
        nav_entries.append('  { "Changelog" = "Changelog.md" },')

    if api_engine != "none":
        nav_entries.append(f'  {{ "API Reference" = "{escape_toml(api_url)}" }},')

    nav_block = "nav = [\n" + "\n".join(nav_entries) + "\n]\n"
    updated_toml = re.sub(
        r"(^\[project\]\s*\n)",
        r"\1" + nav_block,
        combined_toml,
        count=1,
        flags=re.MULTILINE,
    )
    output_path.write_text(updated_toml, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare GitHub Wiki docs for Zensical.")
    parser.add_argument("--repo-root", type=Path, default=Path.cwd().parent, help="Path to caller repository root")
    parser.add_argument("--wiki-dir", type=Path, default=Path(".wiki"), help="Path to cloned wiki repo")
    parser.add_argument("--content-dir", type=Path, default=Path("docs"), help="Output Zensical docs dir")
    parser.add_argument("--config", type=Path, default=Path("zensical.toml"), help="Caller Zensical config")
    parser.add_argument("--base-config", type=Path, default=None, help="Optional shared base Zensical theme config")
    parser.add_argument("--default-logo", type=Path, default=None, help="Fallback logo.svg if caller repo has none")
    parser.add_argument(
        "--output-config",
        type=Path,
        default=Path(".zensical.build.toml"),
        help="Generated Zensical build config",
    )
    parser.add_argument(
        "--api-engine",
        choices=("none", "phpdoc", "dokka"),
        default="none",
        help="API reference generator used by this repository",
    )
    parser.add_argument(
        "--api-url",
        type=str,
        default=None,
        help="Override the API Reference nav URL (e.g. /api/ for local preview)",
    )
    args = parser.parse_args()

    parsed = tomllib.loads(args.config.read_text(encoding="utf-8"))
    project = parsed.get("project", {})
    site_url = project.get("site_url", "https://omnia.esncy.org/").rstrip("/") + "/"
    site_name = project.get("site_name", "Omnia")
    repo_url = project.get("repo_url", "")
    api_url = args.api_url or f"{site_url}api/"

    copy_wiki_to_docs(args.wiki_dir, args.content_dir, args.repo_root, args.default_logo)
    if repo_url:
        generate_changelog(args.repo_root, args.content_dir, repo_url, site_name)
    rewrite_wiki_links(args.content_dir)
    convert_github_alerts(args.content_dir)
    inject_api_refs(args.content_dir, api_url, args.api_engine)
    build_config(
        config_path=args.config,
        output_path=args.output_config,
        content_dir=args.content_dir,
        api_engine=args.api_engine,
        base_config_path=args.base_config,
        api_url_override=api_url,
    )


if __name__ == "__main__":
    main()
