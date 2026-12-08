# Deploying the Jigfinch website

The site is published with GitHub Pages from the repository `SuperMonster003/Jigfinch-Site`. A GitHub Actions workflow (`.github/workflows/pages.yml`) uploads the `site/` folder on every push to `main`. The domain `jigfinch.com` is registered at Namecheap and uses Namecheap's own DNS (BasicDNS).

Each step says who does it: **owner** means the account owner (GitHub, Namecheap, Google Search Console sign-ins); **repo** means anyone with push access and the `gh` CLI.

Official sources for every step are listed at the end. They were checked on 2026-12-08.

## Order

1. Publish at the github.io address (repo).
2. Verify `jigfinch.com` for the GitHub account (owner).
3. Add the DNS records at Namecheap (owner).
4. Check the records with DNS over HTTPS (repo).
5. Set the custom domain and turn on HTTPS (repo).
6. Verify the domain in Google Search Console (owner).
7. Fill in the placeholders (owner).

Step 2 comes before step 5 on purpose. GitHub recommends verifying a domain before it is added to a repository, so that no other account can claim it while DNS points at GitHub Pages.

## 1. Publish at the github.io address (repo)

Push `main`. Never force-push.

```
git push -u origin main
```

Then make GitHub Actions the publishing source. Do this once:

```
gh api -X POST repos/SuperMonster003/Jigfinch-Site/pages -f build_type=workflow
```

Or in the browser: repository **Settings > Pages > Build and deployment > Source: GitHub Actions**.

If the first workflow run started before the source was set and failed, run it again:

```
gh workflow run pages.yml --repo SuperMonster003/Jigfinch-Site
```

**Check:**

```
gh run list --repo SuperMonster003/Jigfinch-Site --workflow pages.yml --limit 1
gh api repos/SuperMonster003/Jigfinch-Site/pages --jq '.build_type, .status, .html_url'
curl -sI https://supermonster003.github.io/Jigfinch-Site/ | head -1
```

The run is `completed success`, the build type is `workflow`, and the page answers `HTTP/2 200`. All links in `site/` are relative, so every page also works under the `/Jigfinch-Site/` sub-path. To check the same layout locally, run `node tools/audit_pages.mjs --base-path Jigfinch-Site`.

## 2. Verify the domain for the GitHub account (owner)

1. On GitHub, open your profile picture menu, then **Settings**. Under "Code, planning, and automation", click **Pages**. This is the account's settings, not the repository's.
2. Click **Add a domain**, enter `jigfinch.com`, and click **Add domain**.
3. GitHub shows a TXT record. Its host is `_github-pages-challenge-SuperMonster003`. Copy the value from that page.
4. Add the record at Namecheap (see step 3 below): type **TXT Record**, host `_github-pages-challenge-SuperMonster003`, value as shown. Namecheap adds `.jigfinch.com` to the host itself.
5. When the record is visible (check below), go back to the same GitHub page and click **Verify**. If you left the page, use the **...** menu next to the domain and choose **Continue verifying**.

Keep the TXT record for as long as the site uses the domain. GitHub uses it to keep the domain verified.

**Check:**

```
curl -s -H "accept: application/dns-json" "https://cloudflare-dns.com/dns-query?name=_github-pages-challenge-SuperMonster003.jigfinch.com&type=TXT"
```

The `Answer` array contains the value GitHub showed. On GitHub the domain is marked as verified.

## 3. Add the DNS records at Namecheap (owner)

1. Sign in to Namecheap. Open **Domain List** and click **Manage** next to `jigfinch.com`.
2. On the **Domain** tab, check that **Nameservers** is set to **Namecheap BasicDNS**.
3. Open the **Advanced DNS** tab. Under **Host Records**, delete the records Namecheap creates for a new domain: the **CNAME** record for `www` that points to a parking page, and any **URL Redirect Record** for `@`. Leave other records (for example mail records) alone.
4. Click **Add New Record** for each row below, then click **Save All Changes**. TTL can stay at **Automatic**.

| Type | Host | Value |
| --- | --- | --- |
| A Record | `@` | `185.199.108.153` |
| A Record | `@` | `185.199.109.153` |
| A Record | `@` | `185.199.110.153` |
| A Record | `@` | `185.199.111.153` |
| AAAA Record | `@` | `2606:50c0:8000::153` |
| AAAA Record | `@` | `2606:50c0:8001::153` |
| AAAA Record | `@` | `2606:50c0:8002::153` |
| AAAA Record | `@` | `2606:50c0:8003::153` |
| CNAME Record | `www` | `supermonster003.github.io.` |
| TXT Record | `_github-pages-challenge-SuperMonster003` | value from step 2 |
| TXT Record | `@` | `google-site-verification=...` from step 6 |

Notes:

- The `www` record points at the account's github.io host, without the repository name.
- Don't add a wildcard record (`*`). GitHub warns that wildcard records allow domain takeover even when the domain is verified.
- The AAAA records are optional, but they let IPv6 visitors reach the site directly.
- Namecheap says new records usually take effect within about 30 minutes. GitHub allows up to 24 hours.

## 4. Check the records with DNS over HTTPS (repo)

Use Cloudflare's DNS-over-HTTPS JSON endpoint. Some local networks filter or rewrite DNS answers, so a local `nslookup` can show nothing even when the records exist.

```
curl -s -H "accept: application/dns-json" "https://cloudflare-dns.com/dns-query?name=jigfinch.com&type=A"
curl -s -H "accept: application/dns-json" "https://cloudflare-dns.com/dns-query?name=jigfinch.com&type=AAAA"
curl -s -H "accept: application/dns-json" "https://cloudflare-dns.com/dns-query?name=www.jigfinch.com&type=CNAME"
```

**Check:** `"Status": 0`. The A answer lists exactly the four `185.199.108-111.153` addresses, the AAAA answer lists the four `2606:50c0:800x::153` addresses, and the CNAME answer is `supermonster003.github.io.`. Any other address, such as a Namecheap parking address, means a default record is still there.

## 5. Set the custom domain and turn on HTTPS (repo)

Only after steps 2 and 4 pass:

```
gh api -X PUT repos/SuperMonster003/Jigfinch-Site/pages -f cname=jigfinch.com
```

Or in the browser: repository **Settings > Pages > Custom domain**, enter `jigfinch.com`, **Save**.

The repository needs no `CNAME` file: a site published by a GitHub Actions workflow ignores it.

GitHub then checks DNS and requests a certificate. When the certificate is ready (GitHub says this can take up to 24 hours), turn on **Enforce HTTPS**:

```
gh api -X PUT repos/SuperMonster003/Jigfinch-Site/pages -F https_enforced=true
```

If GitHub answers that the certificate does not exist yet, wait and run it again.

**Check:**

```
gh api repos/SuperMonster003/Jigfinch-Site/pages --jq '.cname, .https_enforced, .https_certificate.state'
curl -sI https://jigfinch.com/ | head -1
curl -sI http://jigfinch.com/ | grep -i '^location'
curl -sI https://www.jigfinch.com/ | grep -i '^location'
curl -sI https://supermonster003.github.io/Jigfinch-Site/ | grep -i '^location'
```

Expected: `jigfinch.com`, `true` and `approved`; `HTTP/2 200` for `https://jigfinch.com/`; the `http://` address and `www` redirect to `https://jigfinch.com/`; the github.io address redirects to the custom domain.

Then repeat the browser audit against the live site, page by page, or open each page and confirm the browser shows a valid certificate: `/`, `/alarm/`, `/automations/`, `/consulting/`, `/consulting/resume/`, `/privacy/alarm/`.

## 6. Verify the domain in Google Search Console (owner)

1. Open Google Search Console and add a property. Choose **Domain** (not **URL prefix**) and enter `jigfinch.com`. A Domain property covers `https://`, `http://`, `www` and every other subdomain.
2. Search Console shows a TXT record value that starts with `google-site-verification=`. Copy it.
3. At Namecheap, add a **TXT Record** with host `@` and that value (see the table in step 3), then **Save All Changes**.
4. Back in Search Console, click **Verify**. If it fails, wait and try again: Google says some providers take up to two or three days to serve a new record.

Keep the TXT record after verification succeeds. Search Console checks it again later, and removing it ends the verification.

**Check:**

```
curl -s -H "accept: application/dns-json" "https://cloudflare-dns.com/dns-query?name=jigfinch.com&type=TXT"
```

The answer contains the `google-site-verification=` value. Search Console shows the property as verified.

The verified site is what Google Play's organization verification checks, so do this before applying for the organization developer account.

## 7. Fill in the placeholders (owner)

Before linking the site from Google Play, replace every `data-placeholder` element: the legal business name, registered address and contact e-mail in the footer of every page, the contact e-mail on the consulting pages, and the effective date of the privacy policy. Then run:

```
python tools/check_site.py --release
```

It fails while any placeholder remains.

## Sources

- GitHub Docs, "Managing a custom domain for your GitHub Pages site": <https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site> (A and AAAA addresses, `www` CNAME target, CNAME files with Actions workflows, Enforce HTTPS, wildcard warning, verify first).
- GitHub Docs, "Verifying your custom domain for GitHub Pages": <https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/verifying-your-custom-domain-for-github-pages> (account-level verification, `_github-pages-challenge-<username>` TXT record, keep the record).
- GitHub REST API, "GitHub Pages": <https://docs.github.com/en/rest/pages/pages> (`build_type`, `cname`, `https_enforced`).
- Google Search Console Help, "Verify your site ownership": <https://support.google.com/webmasters/answer/9008080> (Domain property, DNS TXT record, keep the record).
- Namecheap Knowledgebase, "How do I link my domain to GitHub Pages": <https://www.namecheap.com/support/knowledgebase/article.aspx/9645/2208/how-do-i-link-my-domain-to-github-pages/> (Advanced DNS records, conflicting default records, about 30 minutes to take effect).
- Cloudflare, DNS over HTTPS JSON API: <https://developers.cloudflare.com/1.1.1.1/encryption/dns-over-https/make-api-requests/dns-json/>.
