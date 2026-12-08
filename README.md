# Jigfinch website

Source of the Jigfinch website: a small static site in plain HTML and CSS. There is no build step, no framework, no analytics, no third-party scripts and no remote fonts. The one exception to "everything stays on this site" is the reply form on the Automations page: it is a plain HTML form that posts to Buttondown (an email list service) when the visitor presses send, without any script. The website privacy notice (`site/privacy/website/`) describes it.

## Layout

| Path | What it holds |
| --- | --- |
| `site/` | The published site. Only this folder is deployed. |
| `site/assets/` | Shared stylesheet, logo and app icons. |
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

- `check_site.py` reads the files: every resource is loaded from the site itself, internal links and anchors resolve, each page has a title, description and viewport, the header and footer are the same on every page, the only e-mail addresses published are `hello@jigfinch.com` and `support@jigfinch.com`, and a `<form>` may post only to an address on its allow list (`ALLOWED_FORM_ACTIONS`). It lists the remaining placeholders; `--release` fails while any remain.
- `audit_pages.mjs` opens every page in headless Edge or Chrome at desktop and mobile sizes (and in dark mode), saves full-page screenshots, and fails on requests to any other host, failed requests, console errors or horizontal overflow. It needs Node 22 or later and no npm packages. `--base-path` serves the site under a sub-path the way a github.io project site does.

## Placeholders

The footer's legal business name and registered address, and the privacy policy's effective date, are placeholders (`data-placeholder="..."`) to be filled in by the site owner before the site is linked from Google Play.

Contact addresses: `hello@jigfinch.com` in the footer and on the consulting pages, `support@jigfinch.com` where the privacy policy, the Play listing and in-app feedback need a support contact.

## Deployment

See [docs/deploy.md](docs/deploy.md).
