#!/usr/bin/env python3
"""Render data/projects.json + data/github.json into index.html (and optionally a profile README).

  python3 scripts/sync_projects.py                    # rewrite the generated blocks in index.html
  python3 scripts/sync_projects.py --check            # exit 1 if index.html is out of date
  python3 scripts/sync_projects.py --readme PATH      # also rewrite the block in a profile README.md
  python3 scripts/sync_projects.py --check --readme PATH

Generated regions sit between "<key>:start" and "<key>:end" HTML comments, so everything
else stays hand-written. The page is fully rendered here, at build time: it needs no
JavaScript and makes no GitHub API calls from the visitor's browser. If data/github.json
is missing or lacks a repo, the card simply renders without its GitHub metadata.
"""

from __future__ import annotations

import datetime
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "projects.json"
GH = ROOT / "data" / "github.json"
INDEX = ROOT / "index.html"

e = html.escape


def load() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def load_gh() -> dict:
    if not GH.is_file():
        return {"repos": {}, "summary": {}, "fetched": None}
    return json.loads(GH.read_text(encoding="utf-8"))


def url(owner: str, name: str) -> str:
    return f"https://github.com/{owner}/{name}"


def fmt_date(iso: str) -> str:
    d = datetime.date.fromisoformat(iso)
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def time_el(iso: str) -> str:
    return f'<time datetime="{iso}">{fmt_date(iso)}</time>'


def icon(name: str, cls: str = "i") -> str:
    return f'<svg class="{cls}" aria-hidden="true"><use href="#i-{name}"/></svg>'


def site_link(meta: dict) -> str | None:
    hp = meta.get("homepage")
    if hp and hp.startswith("https://") and "github.com/" not in hp:
        return hp
    return None


def cats(d: dict) -> dict[str, str]:
    return {c["id"]: c["label"] for c in d["categories"]}


def facts(meta: dict) -> str:
    out = []
    if meta.get("language"):
        out.append(f'<li><span class="lang-dot" aria-hidden="true"></span>{e(meta["language"])}</li>')
    if meta.get("stars"):
        out.append(f'<li>{icon("star")}<span class="visually-hidden">Stars: </span>{meta["stars"]}</li>')
    if meta.get("pushed"):
        out.append(f'<li><span class="visually-hidden">Last push: </span>{icon("clock")}{time_el(meta["pushed"])}</li>')
    return "".join(out)


def cards_html(d: dict, gh: dict | None = None) -> str:
    gh = gh if gh is not None else load_gh()
    labels = cats(d)
    out = []
    for i, p in enumerate(d["featured"]):
        meta = gh["repos"].get(p["name"], {})
        tags = "".join(f"<li>{e(t)}</li>" for t in p["tags"])
        hl = "".join(f'<li>{icon("check")}{e(h)}</li>' for h in p.get("highlights", []))
        im = p.get("image")
        shot = (f'              <figure class="project-shot"><img src="{e(im["src"])}" srcset="{e(im["small"])} 720w, {e(im["src"])} {im["width"]}w" '
                f'sizes="(min-width: 1100px) 860px, 100vw" width="{im["width"]}" height="{im["height"]}" loading="lazy" decoding="async" alt="{e(im["alt"])}"></figure>\n') if im else ""
        hl_html = f'              <ul class="highlights" aria-label="Highlights">{hl}</ul>\n' if hl else ""
        rel = meta.get("release")
        extra = []
        if rel:
            extra.append(f'<a class="pill-link" href="{e(rel["url"])}">{icon("tag")}{e(rel["tag"])}'
                         f'<span class="visually-hidden"> release of {e(p["name"])}</span></a>')
        site = site_link(meta)
        if site:
            extra.append(f'<a class="pill-link" href="{e(site)}">{icon("globe")}Site'
                         f'<span class="visually-hidden"> for {e(p["name"])}</span></a>')
        links = f'\n                <div class="project-links">{"".join(extra)}</div>' if extra else ""
        fx = facts(meta)
        out.append(
            f'            <li class="project{" project-lead" if i == 0 else ""}" id="p-{e(p["name"])}" data-cat="{e(p["category"])}">\n'
            f'              <div class="project-head"><span class="cat">{e(labels[p["category"]])}</span>{icon("arrow-up-right", "i go")}</div>\n'
            + shot +
            f'              <h3><a class="name" href="{url(d["owner"], p["name"])}">{e(p["name"])}'
            '<span class="visually-hidden"> on GitHub</span></a></h3>\n'
            f'              <p class="desc">{e(p["description"])}</p>\n'
            + hl_html +
            f'              <ul class="tags" aria-label="Technologies">{tags}</ul>\n'
            f'              <div class="project-foot">\n'
            f'                <ul class="facts" aria-label="Repository facts">{fx}</ul>{links}\n'
            f'              </div>\n'
            '            </li>'
        )
    return "\n".join(out)


def directory_html(d: dict, gh: dict | None = None) -> str:
    gh = gh if gh is not None else load_gh()
    labels = cats(d)
    entries = [dict(p, featured=True) for p in d["featured"]] + [dict(p, featured=False) for p in d["directory"]]
    entries.sort(key=lambda p: gh["repos"].get(p["name"], {}).get("pushed", ""), reverse=True)
    out = []
    for p in entries:
        meta = gh["repos"].get(p["name"], {})
        rel = meta.get("release")
        lang = meta.get("language") or ""
        search = " ".join([p["name"], p["description"], labels[p["category"]], lang, " ".join(p.get("tags", []))]).lower()
        star = f'<span class="badge">{icon("star")}featured</span>' if p["featured"] else ""
        relh = f'<span class="mono">{e(rel["tag"])}</span>' if rel else ""
        pushed = time_el(meta["pushed"]) if meta.get("pushed") else ""
        out.append(
            f'            <li class="entry" data-cat="{e(p["category"])}" data-search="{e(search)}">\n'
            f'              <a class="entry-name" href="{url(d["owner"], p["name"])}">{e(p["name"])}</a>{star}\n'
            f'              <p class="entry-desc">{e(p["description"])}</p>\n'
            f'              <p class="entry-meta"><span class="cat">{e(labels[p["category"]])}</span>'
            f'<span class="mono">{e(lang)}</span>{relh}<span class="entry-date">{pushed}</span></p>\n'
            '            </li>'
        )
    return "\n".join(out)


def filters_html(d: dict) -> str:
    present = Counter(p["category"] for p in d["featured"] + d["directory"])
    total = sum(present.values())
    btns = [f'<button type="button" class="filter" data-filter="all" aria-pressed="true">All <span class="count">{total}</span></button>']
    for c in d["categories"]:
        if present[c["id"]]:
            btns.append(f'<button type="button" class="filter" data-filter="{e(c["id"])}" aria-pressed="false">'
                        f'{e(c["label"])} <span class="count">{present[c["id"]]}</span></button>')
    return "\n".join("              " + b for b in btns)


def widgets_html(d: dict, gh: dict | None = None) -> str:
    """Hero status widgets. Only real numbers from data/github.json; omitted if unavailable."""
    gh = gh if gh is not None else load_gh()
    repos = gh.get("repos", {})
    names = [p["name"] for p in d["featured"] + d["directory"]]
    out = []
    n = gh.get("summary", {}).get("public_repos")
    if n:
        out.append(
            '<li class="widget widget-stat">\n'
            f'  <p class="widget-label">{icon("folder-git")}Public repositories</p>\n'
            f'  <p class="stat"><span class="stat-num">{n}</span><span class="stat-unit">on GitHub</span></p>\n'
            f'  <p class="widget-sub">{len([x for x in names if x in repos])} showcased below</p>\n'
            '</li>')
    rels = sorted(((m["release"]["date"], k, m["release"]) for k, m in repos.items() if m.get("release")), reverse=True)
    if rels:
        date, name, rel = rels[0]
        out.append(
            '<li class="widget">\n'
            f'  <p class="widget-label">{icon("tag")}Latest release</p>\n'
            f'  <p class="widget-main"><a href="{e(rel["url"])}">{e(name)} <span class="mono accent">{e(rel["tag"])}</span></a></p>\n'
            f'  <p class="widget-sub">{time_el(date)}</p>\n'
            '</li>')
    recent = sorted(((m["pushed"], k) for k, m in repos.items() if k in names and k != "dotfiles"), reverse=True)[:3]
    if recent:
        items = "".join(f'<li><a href="{url(d["owner"], k)}">{e(k)}</a>{time_el(date)}</li>' for date, k in recent)
        out.append(
            '<li class="widget widget-wide">\n'
            f'  <p class="widget-label">{icon("activity")}Recently pushed</p>\n'
            f'  <ul class="recent">{items}</ul>\n'
            '</li>')
    langs = Counter(repos[k]["language"] for k in names if k in repos and repos[k].get("language"))
    if langs:
        total = sum(langs.values())
        top = langs.most_common(5)
        rest = total - sum(c for _, c in top)
        if rest:
            top.append(("Other", rest))
        segs = "".join(f'<span class="seg seg-{i}"></span>' for i, (_, c) in enumerate(top))
        legend = "".join(f'<li><span class="sw sw-{i}" aria-hidden="true"></span>{e(l)} <span class="mono">{c}</span></li>'
                         for i, (l, c) in enumerate(top))
        out.append(
            '<li class="widget widget-wide">\n'
            f'  <p class="widget-label">{icon("code")}Primary languages <span class="widget-hint">showcased repos</span></p>\n'
            f'  <div class="langbar" aria-hidden="true">{segs}</div>\n'
            f'  <ul class="legend" aria-label="Repositories by primary language">{legend}</ul>\n'
            '</li>')
    return "\n".join(out)


def setup_html(d: dict) -> str:
    rows = "".join(
        f'<li><span class="k">{e(s["label"])}</span><span class="v">{e(s["value"])}</span><span class="n">{e(s["note"])}</span></li>'
        for s in d["setup"]["stack"])
    return f'              <ul class="stack-list">{rows}</ul>'


def fetched_html(gh: dict | None = None) -> str:
    gh = gh if gh is not None else load_gh()
    f = gh.get("fetched")
    return f'GitHub data {time_el(f)}' if f else "GitHub data unavailable"


def lang_widths_css(d: dict, gh: dict | None = None) -> str:
    """Segment widths as CSS (inline style attributes are not allowed by check_site)."""
    gh = gh if gh is not None else load_gh()
    repos = gh.get("repos", {})
    names = [p["name"] for p in d["featured"] + d["directory"]]
    langs = Counter(repos[k]["language"] for k in names if k in repos and repos[k].get("language"))
    total = sum(langs.values()) or 1
    top = langs.most_common(5)
    rest = total - sum(c for _, c in top)
    if rest:
        top.append(("Other", rest))
    return " ".join(f".seg-{i}{{flex:{c} 1 0}}" for i, (_, c) in enumerate(top))


def readme_md(d: dict) -> str:
    lines = []
    for p in d["featured"]:
        tags = " · ".join(p["tags"])
        lines.append(f"- [**{p['name']}**]({url(d['owner'], p['name'])}) — {p['description']} <sub>{tags}</sub>")
    return "\n".join(lines)


def splice(text: str, key: str, body: str, indent: str = "          ", inline: bool = False) -> str:
    start, end = f"<!-- {key}:start -->", f"<!-- {key}:end -->"
    if inline:
        start, end = f"/* {key}:start */", f"/* {key}:end */"
    pat = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
    if not pat.search(text):
        raise SystemExit(f"marker {start} not found")
    sep = "" if inline else "\n"
    return pat.sub(lambda _m: f"{start}{sep}{body}{sep}{'' if inline else indent}{end}", text, count=1)


def herostrip_html(d: dict) -> str:
    links = "".join(f'<li><a href="#p-{e(p["name"])}">{e(p["name"])}</a></li>' for p in d["featured"])
    return f'            <ul class="strip-list" aria-label="Featured projects">{links}</ul>'


def index_regions(d: dict) -> dict:
    gh = load_gh()
    return {
        "projects": (cards_html(d, gh), "          "),
        "herostrip": (herostrip_html(d), "            "),
        "directory": (directory_html(d, gh), "          "),
        "filters": (filters_html(d), "            "),
        "widgets": (widgets_html(d, gh), "          "),
        "setup": (setup_html(d), "            "),
        "fetched": (fetched_html(gh), None),
        "langcss": (lang_widths_css(d, gh), None),
    }


def render(path: Path, regions: dict, md: bool = False) -> tuple[str, str]:
    old = path.read_text(encoding="utf-8")
    new = old
    for key, val in regions.items():
        if md:
            new = splice(new, key, val, indent="")
        else:
            body, indent = val
            if indent is None:
                new = splice(new, key, body, inline=True) if key == "langcss" else _inline(new, key, body)
            else:
                new = splice(new, key, body, indent=indent)
    return old, new


def _inline(text: str, key: str, body: str) -> str:
    start, end = f"<!-- {key}:start -->", f"<!-- {key}:end -->"
    pat = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
    if not pat.search(text):
        raise SystemExit(f"marker {start} not found")
    return pat.sub(lambda _m: f"{start}{body}{end}", text, count=1)


def main(argv: list[str]) -> int:
    check = "--check" in argv
    d = load()
    jobs = [(INDEX, index_regions(d), False)]
    if "--readme" in argv:
        jobs.append((Path(argv[argv.index("--readme") + 1]), {"projects": readme_md(d)}, True))
    stale = False
    for path, regions, md in jobs:
        old, new = render(path, regions, md)
        if old != new:
            if check:
                print(f"STALE {path}: run python3 scripts/sync_projects.py" + (" --readme ..." if md else ""))
                stale = True
            else:
                path.write_text(new, encoding="utf-8")
                print(f"updated {path}")
        elif not check:
            print(f"unchanged {path}")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
