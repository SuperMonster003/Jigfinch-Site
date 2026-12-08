# Sources for the consulting pages

Every fact on [`site/consulting/index.html`](../site/consulting/index.html) and [`site/consulting/resume/index.html`](../site/consulting/resume/index.html) comes from a public repository on GitHub. This file lists the source for each one. All sources were checked on 2026-12-08.

Changelog line numbers refer to the English AutoJs6 changelog as of v6.8.1: <https://github.com/SuperMonster003/AutoJs6/blob/master/app/src/main/assets-app/doc/CHANGELOG-en.md>.

## AutoJs6

| Claim on the pages | Source |
| --- | --- |
| Open-source JavaScript automation environment for Android, developed from Auto.js | Repository description, and the README (in Chinese), which says AutoJs6 was started on 2021/12/01 from the final Auto.js project: <https://github.com/SuperMonster003/AutoJs6> |
| Maintained from the first release, 6.0.0 (December 2021), to the final release, 6.8.1 (December 2026); five years | GitHub releases: v6.0.0 published 2021-12-01, v6.8.1 published 2026-12-04: <https://github.com/SuperMonster003/AutoJs6/releases> |
| 23 GitHub releases | GitHub releases API, 23 entries on 2026-12-08 |
| About 6,700 stars and 1,800 forks (December 2026) | Repository page on 2026-12-08: 6,760 stars, 1,845 forks |
| MPL-2.0; Kotlin, Java, JavaScript, Python | Repository license and language bar |
| No longer maintained as of December 2026 | End-of-maintenance notice, issue #603 (2026-12-02): <https://github.com/SuperMonster003/AutoJs6/issues/603> |
| Accessibility service manager with start and stop, caches, self-checks, event monitoring and diagnostics | Changelog v6.8.0, line 221 |
| Automatic enabling of the accessibility service through Shizuku | Changelog v6.8.0, line 341 |
| Automatic enabling through the "Modify secure settings" permission | Changelog v6.0.3, line 1423 |
| Layout analysis with search, "Copy as selector" and node trees saved for offline analysis | Changelog v6.8.0, line 233 |
| When vivo, ColorOS or Flyme blocks a plugin connection, the app names the setting to allow | Changelog v6.8.1, line 84 ("Connection blocked by the system" and the items to allow in the system settings) |
| Fixed plugins that could not be connected on ColorOS until activated by hand | Changelog v6.8.0, line 255 |
| power_manager module for battery optimization | Changelog v6.8.0, line 204 |
| Stop button on the screen capture notification, for systems such as HyperOS | Changelog v6.8.1, line 42 |
| Skills: Shizuku and root | Changelog v6.8.1, line 135 (restricted accessibility settings cleared through Shizuku or Root) |

## AutoJs6 MCP Server

Source: README (English) at <https://github.com/SuperMonster003/AutoJs6-Plugin-MCP-Server/blob/master/.readme/README-en.md>, and the repository page.

| Claim on the pages | Source |
| --- | --- |
| Turns a phone running AutoJs6 into a Model Context Protocol server; AI agents on a computer connect over USB or Wi-Fi to run scripts, read the accessibility node tree, tap and type, and take screenshots | README introduction |
| Version 1.4.0: 39 built-in tools (35 on by default) and 8 plugin capability tools | README, version paragraph |
| One Streamable HTTP endpoint (`/mcp`) | README, setup steps and connection paths |
| Rotating bearer token, pairing confirmation on the phone, per-group tool switches, loopback-only by default | README, "Security" |
| Text and barcode recognition run on the phone; images don't leave it | README, plugin capability tools; `ocr_recognize` and `barcode_detect` descriptions |
| Screen capture falls back to MediaProjection | README, screenshot group; `screen_capture` description |
| Kotlin, MPL-2.0 | Repository language bar and license |
| Author, September 2026 - December 2026 | Repository created 2026-09-16; v1.4.0 published 2026-12-04; archived |

## AutoJs6 MCP Bridge

Source: README (English) at <https://github.com/SuperMonster003/AutoJs6-MCP-Bridge/blob/master/.readme/README-en.md>, and the repository page.

| Claim on the pages | Source |
| --- | --- |
| Bridge from stdio to Streamable HTTP for MCP clients that can only start local servers | README introduction |
| Adds no tools or permissions; the token and pairing still apply | README: "The bridge does not add tools, permissions or state of its own." |
| npm package `autojs6-mcp-bridge` | README, installation (`npm install -g autojs6-mcp-bridge`) |
| TypeScript | Repository language bar |
| September 2026 - December 2026 | Repository created 2026-09-15; archived |

## AutoJs6 VS Code extension

Source: README at <https://github.com/SuperMonster003/AutoJs6-VSCode-Extension>, and the repository page.

| Claim on the pages | Source |
| --- | --- |
| A fork of the original Auto.js extension | README: cloned from hyb1996/Auto.js-VSCode-Extension |
| Connection by QR code or local network; run and stop scripts; device logs; device files | README, connection modes, commands ("Run", "Stop", "Stop All"), log panel and "Device Files" view |
| Debugging on the device with breakpoints, stepping, watches, conditional breakpoints, logpoints and data breakpoints; needs AutoJs6 6.8.1 and the 3-Probe Debugger plugin | README, feature list and "Debugging" section |
| GPL-3.0, TypeScript | Repository license and language bar |
| Maintained December 2021 - December 2026 | Repository created 2021-12-06; v1.4.1 published 2026-12-05; archived |

## Service description

The scope of a review (one issue, one working day, one reproduction report and the next test; what the client sends; what happens if the issue does not reproduce) is the offer itself, not a fact about past work. The page states no prices.

## Not on the pages

The pages use only the GitHub name SuperMonster003. They contain no real name, location, client names or prices. The contact e-mail is a placeholder (`data-placeholder="contact-email"`), filled in by the site owner.
