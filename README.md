# Jigfinch website

Source of the Jigfinch website: a small static site in plain HTML and CSS. There is no build step, no framework, no analytics, no third-party scripts and no remote fonts. The one exception to "everything stays on this site" is the reply form on the Automations page: it is a plain HTML form that posts to Buttondown (an email list service) when the visitor presses send, without any script. The website privacy notice (`site/privacy/website/`) describes it.

## Layout

| Path | What it holds |
| --- | --- |
| `site/` | The published site. Only this folder is deployed. |
| `site/assets/` | Shared stylesheet, logo, app icons, and app screenshots (`screens/`, WebP, made from the English store screenshots in the app repositories). |
| `site/test/` | Closed-test page for Jigfinch Alarm and Jigfinch Fourge. Not in the navigation, `noindex`, left out of `sitemap.xml`. |
| `brand/` | Brand assets: app icons (vector sources, Android resources, exports), store graphics and the color and type conventions ([brand/BRAND.md](brand/BRAND.md)). Not published on the site. |
| `docs/` | Deployment notes and the sources behind the consulting page. |
| `tools/` | Checks for the site. |
| `.github/workflows/pages.yml` | Deploys `site/` to GitHub Pages on every push to `main`. |

All links inside `site/` are relative, so the same files work at `https://<owner>.github.io/<repo>/` and on a custom domain.

## Preview locally

```
python -m http.server 8642 -d site
```

Then open <http://127.0.0.1:8642/>.

## Checks

```
python tools/check_site.py
node tools/audit_pages.mjs --out build/audit
node tools/audit_pages.mjs --out build/audit-base --base-path Jigfinch-Site
```

- `check_site.py` reads the files: every resource is loaded from the site itself, internal links and anchors resolve, each page has a title, description and viewport, the header and footer are the same on every page, the only e-mail addresses published are `hello@jigfinch.com` and `support@jigfinch.com`, and a `<form>` may post only to an address on its allow list (`ALLOWED_FORM_ACTIONS`). It also fails on any placeholder or the word "draft" outside the closed-test page, on Google Play store links and badges (the only `play.google.com` links allowed are the join links on `site/test/`), on `noindex` anywhere but `404.html` and `site/test/` (where it is required), and on a `sitemap.xml` that misses a public page or lists a hidden one. It prints the image weight of each page and the links still to be filled on `site/test/`; `--release` fails while any remain.
- `audit_pages.mjs` opens every page in headless Edge or Chrome at desktop (1280 wide) and mobile (390 wide) sizes (and in dark mode), saves full-page screenshots, and fails on requests to any other host, failed requests, images that did not load, console errors or horizontal overflow. It needs Node 22 or later and no npm packages. `--base-path` serves the site under a sub-path the way a github.io project site does; `--only home,alarm/` audits just those pages.

## Layout on wide and narrow screens

From 52rem (832 px) up, the home page hero is text only and the apps are three cards, each with a phone rising from a panel in the app's color (Alarm gold, Fourge ember, Automations pine). Below that, the hero ends in phones cut off by its bottom edge and the apps are a plain list. App pages follow the same rule, with a band of screenshots in the app's color that scrolls sideways on narrow screens. The styles are in the "App screenshots and the two layouts" part of `site/assets/site.css`.

## Placeholders

Only the closed-test page has placeholders: the testers group link and the two join links (`data-placeholder="group-url"`, `"alarm-opt-in-url"`, `"fourge-opt-in-url"`), shown as "link coming when the test opens" until the test opens. Replace each `<span class="placeholder" ...>` with a link, then `python tools/check_site.py --release` passes.

Contact addresses: `hello@jigfinch.com` in the footer and on the consulting pages, `support@jigfinch.com` where the privacy policy, the Play listing and in-app feedback need a support contact.

## Deployment

See [docs/deploy.md](docs/deploy.md).
