# Fonts

All three fonts are subset (Latin) and converted to WOFF2 from the upstream variable fonts.
They are licensed under the SIL Open Font License 1.1; the full texts are next to this file.

| File | Font | Source |
|------|------|--------|
| `google-sans-flex.woff2` | Google Sans Flex (wght 350–700, opsz 18, ROND 0) | https://github.com/googlefonts/googlesans-flex |
| `space-grotesk.woff2` | Space Grotesk (wght 500–700) | https://github.com/floriankarsten/space-grotesk |
| `jetbrains-mono.woff2` | JetBrains Mono (wght 400–600) | https://github.com/JetBrains/JetBrainsMono |

Subset command (fonttools + brotli):

```sh
fonttools varLib.instancer GoogleSansFlex.ttf wght=350:700 ROND=0 opsz=18 -o gsf.ttf
pyftsubset gsf.ttf --unicodes="U+0020-007E,U+00A0-00FF,U+2010-2027,U+2030-203A,U+2190-2193,U+2197,U+2212,U+2318,U+2022,U+2026,U+00B7,U+2122,U+20AC" \
  --flavor=woff2 --layout-features="kern,liga,calt,tnum,case" --output-file=google-sans-flex.woff2
```
