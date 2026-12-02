# Changelog

## [0.22.0] - 2026-12-02

### Features
- feat(config): filter tools by name with MCP_TOOLS and MCP_EXCLUDE_TOOLS (884950e)


## [0.21.3] - 2026-11-30

### Bug Fixes
- fix: name the URL env var in the cannot-reach hint (35dc8fb)

### Chores
- chore(deps): bump cachetools to 8.0.4 (a5e06b7)
- chore(fleet): template v1.6.3 (3a41e59)


## [0.21.2] - 2026-11-30

### Bug Fixes
- fix: disable subscriptions/listen so capabilities match behaviour (c1f2025)

### Chores
- chore(deps): weekly patch 2026-11-29 (fe00563)


## [0.21.1] - 2026-11-23

### Features
- feat(release): list the GHCR image in the MCP registry (26b75b8)

### Tests
- test: compare URL hosts exactly instead of substring matching (881f961)


## [0.21.0] - 2026-11-23

### Chores
- chore(fleet): template v1.6.2 (e76f951)


## [0.20.0] - 2026-11-10

### Features
- feat(http): /health route (a3c0f63)
- feat(config): MCP_TOOLSETS (733dbcc)

### Documentation
- docs: Claude Code plugin install (4e072b6)

### Chores
- chore(fleet): template v1.5.0 (072deea)


## [0.19.0] - 2026-11-09

### Features
- feat(confluence): bound the unfiltered Team Calendars fan-out (ec8f985)

### Bug Fixes
- fix(confluence): align allDay default and widen no-sub-calendar error (e28fdb9)

### Tests
- test(confluence): mirror the fan-out bound cases across both tools (9dc1cb9)


## [0.18.0] - 2026-11-09

### Features
- feat(confluence): read events of any type from Team Calendars (792c799)
- feat: add server icon (registry and identity) (7663c72)
- feat: cache hints and server identity (5e1502e)

### Bug Fixes
- fix(confluence): tighten calendar ranges and docs (8d26a51)
- fix(annotations): require approval on destructive tools (9e35b75)
- fix(registry): title, websiteUrl and runtimeHint in server.json (ba1bbb3)

### Documentation
- docs: link contributing and security policy (f9e39d2)

### Chores
- chore(fleet): template v1.4.1 (97077d7)
- chore(fleet): template v1.4.0 (b65a3d3)
- chore(deps): weekly patch 2026-11-08 (ff9e68e)
- chore(deps): weekly patch 2026-11-06 (deecfda)


## [0.17.0] - 2026-11-06

### Features
- feat!: drop Python 3.10 (6ead1c7)

### Bug Fixes
- fix(deps): refresh uv.lock for security advisories (f1cfb4e)

### Chores
- chore(fleet): template v1.3.0 (70f92c2)

### Other
- ci: pin reusable workflows to v1.3.1 (9e7b966)
- ci: pin reusable workflows to the 3.14-matrix release (9965692)


## [0.16.2] - 2026-11-04

### Chores
- chore(deps): bump fastmcp to 4.1.2 and opentelemetry to 1.45.1 (05a8450)


## [0.16.1] - 2026-11-04

### Bug Fixes
- fix(deps): bump authlib, certifi and dnspython for open security advisories (4b078e9)


## [0.16.0] - 2026-10-22

### Features
- feat(transport): R2 timeouts, GET retries, exit 2 when nothing configured (c47d11c)

### Chores
- chore(fleet): template v1.1.1 (4557fdd)


## [0.15.2] - 2026-10-18

### Bug Fixes
- fix(ci): dispatch publish with RELEASE_PAT so reconcile's failure path fires (22a2669)
- fix(ci): dispatch-only publish.yml and wait for PyPI propagation (24726cc)

### Documentation
- docs: describe signed rebase + fast-forward landing in AGENTS.md (0ec85c5)

### Chores
- chore: adopt the vish288/.github Copier template (v1.1.0) (ab8a4cb)


## [0.15.1] - 2026-10-14

### Features
- feat: HTTP bearer gate, read-only copy, and Dockerfile (86a7900)

### Bug Fixes
- fix(ci): keep retry.sh stdout clean so captured ids aren't corrupted (3006987)
- fix(ci): create the release draft by id, no list-lookup race (18de82e)

### Documentation
- docs(read-only): honour uv.lock, bake read-only, align review copy (c851aa4)

### Other
- ci: resilient publish pipeline (split jobs, idempotent targets, reconcile) (c80698b)


## [0.15.0] - 2026-10-13

### Features
- feat(read-only): lock via MCP_READ_ONLY; hide write tools and prompts (95acdf2)


## [0.14.0] - 2026-10-13

### Features
- feat: treat an unreachable upstream as an expected tool failure (f683800)

### Tests
- test: pin leave-calendar exclusion and document httpx.HTTPError (15ef7c4)
- test: drop passthrough duplicates covered by the contract table (b121185)


## [0.13.0] - 2026-10-12

### Features
- feat!: send tool results as structuredContent objects and drop the placeholder outputSchema (9ffefa4)

### Bug Fixes
- fix: stream attachment downloads to enforce the 100MB cap before buffering (27cad70)

### Tests
- test: harden suite, close injected-config leak, cap attachment downloads (34d560b)


## [0.12.0] - 2026-10-11

### Features
- feat!: report expected tool failures with isError (8d240db)

### Bug Fixes
- fix: drop structuredContent from error results (f248f3c)
- fix: restrict attachment upload/download to configured roots (4a1f649)

### Chores
- chore: gate releases on CI, sign release commits, pin mcp-publisher, deprecate token flags, cap deps (677230c)


## [0.11.0] - 2026-10-10

### Bug Fixes
- fix: close path injection + SSRF and repair Cloud paths (review 2026-10-06) (dcddf9d)

### Documentation
- docs: list mcp-argocd in related servers and refresh counts (6d62417)


## [0.10.4] - 2026-10-06


## [0.10.3] - 2026-10-06

### Documentation
- docs(resources): verify and correct shipped rules, guides and prompts (84b59c5)


## [0.10.2] - 2026-10-03

### Bug Fixes
- fix(deps): require fastmcp 4.0.10 for MCP 2026-07-28 (5fad85c)

### Documentation
- docs: restore capability list in README intro (c822412)
- docs: tighten MCP 2026-07-28 wording; STE-100 review (15df732)
- docs: claim MCP 2026-07-28 support; AEO/SEO and STE-100 pass (5f62e54)


## [0.10.1] - 2026-09-28

### Bug Fixes
- fix: close the closing-review findings on 0.10.0 (e799caf)

### Documentation
- docs: keep the 0.10.0 changelog to its release range (032d210)


## [0.10.0] - 2026-09-27

### Bug Fixes
- fix: date parameters accept YYYY-MM-DD and the documented keywords only (ae70bcf)

### Refactoring
- refactor: merge the Jira URL parsers and two small cuts (1d46559)
- refactor: fold Confluence filter tools, drop jira_create_epic, and housekeeping (72f0258)

### Documentation
- docs: record the test-confidence and error-contract spec (f54198a)

### Tests
- test: match the who-is-out eval to the replacement tool's output keys (1c1c19f)
- test: point the who-is-out eval at confluence_get_time_off (bb145aa)

### Other
- build: derive gemini-extension.json and llms.txt instead of hand-maintaining them (5e2d375)
- deps: fastmcp 4.0.10 (461d543)


## [0.9.1] - 2026-09-27

### Refactoring
- refactor: declare resources once, in a table (ef5ac3b)
- refactor: share Atlassian response handling between the two clients (9a6b907)
- refactor: one AtlassianConfig dataclass for both products (4ccfd53)


## [0.9.0] - 2026-09-26

### Features
- feat: report unexpected tool failures as MCP tool errors (64cde46)


## [0.8.2] - 2026-09-25

### Tests
- test: remove assertions that cannot fail, freeze the clock, drop redundant marks (09b9bda)
- test: pin every tool's outgoing request and failure envelope (2b37323)

### Chores
- chore: ignore the .internal ticket tracker (f4f6af0)

### Other


## [0.8.1] - 2026-09-21

### Bug Fixes
- fix: make link checks opt-in and run them weekly (fac8baa)


## [0.8.0] - 2026-09-20

### Bug Fixes
- fix: compare full origin on attachment URLs, and report real paging state (55e113b)

### Documentation
- docs: record the has_more over-report as deliberate (efbeceb)


## [0.7.2] - 2026-09-20

### Bug Fixes
- fix(deps): bump click to clear PYSEC-2026-2132 (d3b1ca6)
- fix(ci): changelog classified commits by whole message, not subject (9b455ce)

### Chores
- chore(release): 0.7.1 (542faf8)
- chore(deps): bump anyio in the uv group across 1 directory (5e7297b)


## [0.7.1] - 2026-09-20

### Bug Fixes
- fix(ci): changelog classified commits by whole message, not subject (9b455ce)

### Chores
- chore(deps): bump anyio in the uv group across 1 directory (5e7297b)


## [0.7.0] - 2026-09-20

### Bug Fixes
- fix: client Content-Type broke attachment uploads; correct auth error messages (cbda978)
- fix: scope write guard per service and stop PAT shadowing cloud basic auth (da81fee)


## [0.6.16] - 2026-08-22

### Chores
- chore(deps): bump cryptography in the uv group across 1 directory (bbf6dc4)
- chore(deps): bump mcp in the uv group across 1 directory (58ba605)


## [0.6.15] - 2026-07-08

### Chores
- chore(ci): bump actions/checkout from 6 to 7 (bafbae1)
- chore(deps): bump pydantic-settings in the uv group across 1 directory (8b3a5b7)


## [0.6.14] - 2026-06-17

### Bug Fixes
- fix: sync server.json and gemini-extension.json versions, auto-bump on release (#60) (b45d6a0)

### Chores
- chore(deps): bump starlette from 0.52.1 to 1.3.1 (#56) (f260bdc)
- chore(deps): bump fastmcp from 3.0.1 to 3.2.0 (#45) (3d428fa)
- chore(deps): bump python-multipart from 0.0.22 to 0.0.31 (#59) (7f4f2df)
- chore(deps): bump cryptography from 46.0.5 to 48.0.1 (#57) (02e1cec)
- chore(deps): bump authlib from 1.6.8 to 1.6.12 (#53) (eee7601)
- chore(deps): bump python-dotenv from 1.2.1 to 1.2.2 (#51) (d7916da)
- chore(deps): bump idna from 3.11 to 3.15 (#54) (2067864)
- chore(deps): bump pygments from 2.19.2 to 2.20.0 (#44) (ff9f937)
- chore(deps-dev): bump pytest from 9.0.2 to 9.0.3 (#48) (8ba0c1c)
- chore(deps): bump pyjwt from 2.11.0 to 2.13.0 (e373ac0)
- chore(ci): bump softprops/action-gh-release from 2 to 3 (36963db)


## [0.6.13] - 2026-03-05

### Documentation
- docs: update tool count 23→26, add Jira Versions category (#40) (e7862a4)


## [0.6.12] - 2026-03-05

### Features
- feat: add Jira version CRUD tools using REST API v2 (#39) (d9692be)


## [0.6.11] - 2026-03-03

### Features
- feat: add startup logging with package version and config summary (#38) (adc04be)


## [0.6.10] - 2026-02-27

### Bug Fixes
- fix: shorten server.json description to <=100 chars for MCP Registry (#37) (4e11346)


## [0.6.9] - 2026-02-27

### Bug Fixes
- fix: correct broken MCP Registry URLs (#36) (5c3d6d5)


## [0.6.8] - 2026-02-27

### Chores
- chore: improve SEO and discoverability (#35) (f912e9f)


## [0.6.7] - 2026-02-27

### Bug Fixes
- fix: harden resource/prompt loading and add URL support (#33) (0e46b4f)


## [0.6.6] - 2026-02-27

### Features
- feat: add MCP Registry auto-publish on release (9ad379e)


## [0.6.5] - 2026-02-25

### Bug Fixes
- fix: update installation gateway URLs to SPA route (#32) (d248771)


## [0.6.4] - 2026-02-25

### Chores
- chore(ci): bump astral-sh/setup-uv from 5 to 7 (#31) (6e64faf)
- chore(ci): bump actions/checkout from 4 to 6 (#30) (3eaa07a)
- chore: add Dependabot for Python deps and GitHub Actions (#29) (9a360a4)


## [0.6.3] - 2026-02-24

### Features
- feat: add Gemini CLI extension manifest and context (#28) (cc75241)


## [0.6.2] - 2026-02-24

### Documentation
- docs: sync README structure across MCP repos (#27) (0b66cf0)

### Other


## [0.6.1] - 2026-02-24

### Bug Fixes
- fix: disable FastMCP startup banner (#26) (8d433b7)


## [0.6.0] - 2026-02-24

### Features
- feat(#24): add 5 MCP prompts for multi-tool workflows (#25) (735f846)


## [0.5.0] - 2026-02-24


## [0.4.0] - 2026-02-24

### Features
- feat(#20): MCP builder compliance — immediate fixes (#22) (cfbdaa0)

### Documentation
- docs: update AGENTS.md — add release workflow, fix stale info (4afdab3)

### Other


## [0.3.0] - 2026-02-23

### Other


## [0.2.1] - 2026-02-23

### Bug Fixes
- fix(ci): use temp files for blob creation to avoid ARG_MAX (#18) (606a858)
- fix(ci): include uv.lock and CHANGELOG.md in release commits (#17) (8be8ffb)

