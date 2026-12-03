# r3dg0d.github.io

Personal site for [r3dg0d](https://r3dg0d.github.io): open-source software built SI-natively
(Claude Code, ChatGPT Codex, Gemini, SpaceXSI Grok Bot, Cursor) on NixOS.

The design language comes from my desktop: the [niri](https://github.com/niri-wm/niri) compositor and the
iNiR Quickshell shell from my [dotfiles](https://github.com/r3dg0d/dotfiles). Colours are iNiR's generated
Material scheme, radii and glass values come from my NixOS Updates widget, and motion uses niri's animation curves.

Static HTML at the repo root, served by GitHub Pages from `main` (`.nojekyll`, no build step on Pages).
No frameworks, no third-party scripts, fonts or requests, no analytics or cookies. JavaScript is progressive
enhancement only: without it the page is complete, just without filtering, search and the mobile menu.

## Layout

| Path | What |
|------|------|
| `index.html` | The page. Blocks between `<!-- key:start -->` / `<!-- key:end -->` markers are generated |
| `404.html` | Custom not-found page (GitHub Pages serves it for unknown paths) |
| `assets/css/site.css` | Design tokens and components (one file, documented at the top) |
| `assets/js/site.js` | Nav state, mobile menu, project filters, Ctrl+K palette, lightbox, copy buttons |
| `assets/fonts/` | Self-hosted WOFF2 subsets (Google Sans Flex, Space Grotesk, JetBrains Mono; OFL, see `licenses/`) |
| `assets/img/` | Desktop screenshot (WebP, from the public dotfiles README) |
| `assets/palette.{json,css}` | Downloadable palette shown in the Setup section |
| `data/projects.json` | Hand-curated source of truth: featured projects, the directory, categories and the setup stack |
| `data/github.json` | Generated GitHub metadata (language, stars, latest release, last push) |
| `scripts/fetch_github.py` | Refreshes `data/github.json` from the GitHub REST API (public, unarchived repos only) |
| `scripts/sync_projects.py` | Renders both JSON files into `index.html` (and, with `--readme`, the profile README) |
| `scripts/check_site.py` | Structure, metadata, accessibility, local-asset and stale-reference checks |
| `scripts/render_assets.py` | Renders `og-image.png` (from `scripts/og-image.html`) and the PNG icons with Playwright |
| `tests/` | Playwright browser tests and screenshots |

## Updating projects

1. Edit `data/projects.json` (verify the repo is public, not archived, and has a README).
2. `python3 scripts/fetch_github.py` to refresh metadata (set `GITHUB_TOKEN` for a higher rate limit; optional).
3. `python3 scripts/sync_projects.py` for `index.html`.
4. If the featured list changed: `python3 scripts/sync_projects.py --readme ../r3dg0d/README.md` for the
   profile repo ([r3dg0d/r3dg0d](https://github.com/r3dg0d/r3dg0d)), then commit both.

The `refresh` workflow runs steps 2–3 weekly and commits only when a repo actually changed. Visitors never call
the GitHub API; if the API is down, the last good `data/github.json` is kept.

## Checks and tests

```sh
python3 scripts/check_site.py                              # structure, metadata, a11y, assets, banned references
python3 scripts/check_site.py --links                      # also fetch every external link (network)
python3 scripts/check_site.py --readme ../r3dg0d/README.md # also check the profile README for parity
python3 tests/test_site.py                                 # Playwright: viewports, menu, filters, palette, a11y, screenshots
python3 tests/scroll_perf.py                               # frame timing while scrolling (3440, 1440, 390px; 4x CPU throttle)
```

On NixOS the Playwright tests run with:

```sh
export PLAYWRIGHT_BROWSERS_PATH=$(nix build --no-link --print-out-paths nixpkgs#playwright-driver.browsers)
nix-shell -p 'python3.withPackages(p: [p.playwright])' --run 'python3 tests/test_site.py'
```

CI runs the checks on every push and pull request, and weekly to catch dead links.

MIT — see [LICENSE](LICENSE). Fonts are under the SIL Open Font License; icons are from [Lucide](https://lucide.dev) (ISC).
