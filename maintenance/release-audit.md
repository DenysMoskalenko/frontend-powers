# Release audit

*The procedure the maintainer follows before a frontend-powers release. Repository
documentation for this project, not a shipped skill.*

A release audit inside this repository: compare every pinned version with what is current, read
every crossed changelog, and let only the changes that alter what a skill teaches reach the skill, at
the line that teaches it. Never rewrite a section to modernize its wording; a bump that changes nothing
a skill teaches changes only the version-pin line. Between audits the weekly `canary` workflow
runs the template and the snippets on the newest releases inside each major; a red run starts an
audit. It does not run the end-to-end tests or move pnpm, Node, `@playwright/test` or an image.

## Important

- Understand first, then make the smallest edit in the right place.
- Read the whole section before editing it (the AGENTS.md rule), not only the line at issue.
- Every edit traces to a changelog line or a verified snippet, never to memory of the package.
- Smallest diff, in the owning skill; the ownership table in AGENTS.md decides which.
- Snippets passing is necessary, not sufficient: `make check` proves the API exists, not the teaching.
- A change of philosophy (a major with a different model, a library replaced by another) is an owner
  decision, recorded in STACK.md first, never made inside a skill.

## 1. Inventory

Everything pinned, and where it lives:

| Pin | Lives in |
|---|---|
| package versions | `skills/frontend-scaffolding/assets/app/package.json` (`dependencies`, `devDependencies`) and that directory's `pnpm-lock.yaml`, the only exact copy; majors in STACK.md `## Scaffold packages` (validator-enforced) and the version-pin lines |
| add-on package versions | STACK.md `## Add-on packages` block (major ranges, no lockfile; `make snippets` resolves each to the newest release past the cooldown on top of the scaffold lockfile); the version-pin lines of the add-on skills |
| pnpm and Node.js | `devEngines` in the scaffold `package.json`; the version-pin lines of `frontend-tooling` and `frontend-scaffolding`; every other copy is listed by `make validate` |
| pnpm settings | scaffold `pnpm-workspace.yaml` (`minimumReleaseAge`, `trustPolicy`, catalogs); mirrored in `frontend-tooling` references and, for catalogs, `frontend-shared-packages` |
| config files | scaffold `tsconfig.json`, `biome.json`, `vite.config.ts`, `knip.json`, `.pre-commit-config.yaml`; repeated verbatim in `frontend-tooling` references |
| container and server images | scaffold `Dockerfile` (tags pinned by digest) and `deploy/Caddyfile`; the container-images line under STACK.md `## Exact pins`; `frontend-deploy` references |
| CI images | scaffold `.github/workflows/ci.yml` and `.gitlab-ci.yml`: the Playwright image (tag equal to `@playwright/test`) and the GitLab `node` image, each pinned by digest with the tag in a comment; the same STACK.md line; `frontend-tooling` and `frontend-shared-packages` references |
| GitHub Actions | `.github/workflows/check.yml` and `canary.yml`, scaffold CI files, `frontend-tooling` references (full SHA plus `# vX.Y.Z` comment) |
| prek and its hooks | `@j178/prek` in the scaffold `package.json`, the `pnpm dlx @j178/prek@...` line in `.github/workflows/check.yml` |
| Claude Code for CI | the `pnpm dlx @anthropic-ai/claude-code@...` line in `.github/workflows/check.yml` |
| browser floor | the `build.target` list in STACK.md (Build) and the scaffold `vite.config.ts`; its copy in `frontend-tooling` references and the floor prose in skills, listed by `make validate` as `stale browser floor` errors |
| versions quoted in skill bodies | the version-pin line at the top of every SKILL.md (major.minor); a copy of a pnpm, Node or image version is listed by `make validate` as a `stale version` error; other exact versions in prose record where a fact was measured, and `grep -rnE '[0-9]+\.[0-9]+\.[0-9]+' skills/ --include='*.md'` lists them to re-check |

Current versions:

- Inside a copy of the scaffold outside the repository: `pnpm outdated --long`. A new major needs
  research; a release younger than the scaffold's `minimumReleaseAge` waits for the next audit unless
  it fixes an advisory.
- `pnpm view <package> version dist-tags` for anything not in the lockfile, the add-ons included;
  `pnpm view <package> time --json` dates a release against the cooldown.
- `pnpm outdated` lists both `devEngines` pins (`pnpm (dev)`, `node (dev)`) but no image, so by
  hand: Caddy's releases and the Playwright image tag; then each image digest
  resolved again from its tag (`docker buildx imagetools inspect <image>:<tag>`). A security release
  of pnpm is taken at the next audit once past the cooldown.
- `gh api repos/<o>/<r>/releases/latest --jq .tag_name` for actions and tools, then dereference the tag
  to its commit SHA (annotated tags point at a tag object, not a commit).

Save it as `tmp/release/<date>-inventory.md` (gitignored):
package/tool | pinned | current | changelog range | bucket.

## 2. Research each change

Per changed item, in order of authority:

1. The package's CHANGELOG or GitHub releases for every version between pinned and current, not only
   the top entry.
2. The package's type definitions in the installed version for every identifier the skills use
   (`grep -rn '<identifier>' skills/` lists them): each still exists with the same signature.
3. Upstream agent docs and `llms.txt` where the project publishes them.
4. TypeScript, Biome and Vitest release notes: new compiler errors, new or promoted lint rules under
   the scaffold's `biome.json`, changed test defaults.

Classify every finding into exactly one bucket, recorded in the inventory:

| Bucket | Finding | Action |
|---|---|---|
| a | no teaching impact | pin line only |
| b | rename, removal, signature change | snippet fix plus a row in that skill's prior-version correction table |
| c | behaviour change | prose fix at the one place that teaches it |
| d | new feature replacing a workaround we teach | a proposal for the owner in `tmp/release/`; do not apply |
| e | new lint or compiler change that breaks the gate | fix scaffold and snippets; mirror any changed config file into `frontend-tooling` |
| f | philosophy change | stop and ask |

## 3. Locate the place

For each (b), (c) and (e) row: grep the identifier or the claim across `skills/` and the scaffold, list
every hit as `file:line`, read each whole section, then pick one owning location from the AGENTS.md
ownership table. A fact in both a reference and its SKILL.md is fixed in both; never add a third copy.
A fact that lives only in a Red Flags or correction-table row stays there.

## 4. Apply

The order across a release:

1. STACK.md: a new major in the One Pick table and the `## Scaffold packages` or `## Add-on packages` ranges, the
   container-images line, and prose naming the old version. A new major or library is a decision
   recorded here before anything moves, and adopted only after the template gate and the snippet run
   pass on it.
2. The scaffold: `pnpm update --latest <names>` in a copy outside the repository, then `package.json`,
   the lockfile and a regenerated `src/api/generated/` copied back. Never run pnpm inside `skills/`:
   `node_modules/` there ships with every local install and fails validation. A `devEngines` bump
   edits `package.json` by hand and runs `pnpm install`. An image moves tag and digest together, in
   the scaffold's `Dockerfile` (`<image>:<tag>@sha256:<digest>`), its `.github/workflows/ci.yml` and
   `.gitlab-ci.yml` (`<image>@sha256:<digest> # <tag>`), and STACK.md's container-images line; the
   add-ons' service images (Keycloak, Centrifugo) move in `keycloak-spa-auth`'s and
   `frontend-realtime`'s end-to-end references, in the same two forms.
3. Every copy of an exact pin: `make validate` lists each stale copy of the pnpm, Node and image
   versions under `skills/`, with the version found and the pin, and fails until none is left. A
   digest is checked by hand: `grep -rn <old digest> skills/` lists every copy, including one that
   moved under an unchanged tag.
4. `frontend-tooling` references re-mirrored byte for byte; `diff` each block against the scaffold
   file, except the `package.json` copy, which leaves out `dependencies` and `devDependencies`.
5. Skill pin lines, correction-table rows, snippets: all in one commit when the new version changes an
   API a skill teaches. An add-on has no lockfile, so a release inside its range that breaks a snippet
   fails `make snippets`: fix the skill.
6. `evals/<skill>.md` in the same commit whenever what a good answer looks like changed.
7. `metadata.version` in every skill whose files changed (`frontend-scaffolding` whenever the template
   changed): patch for wording or a pin, minor for an API change. `validate_skills.py --base` enforces it.
8. The release `version` in `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`,
   `.cursor-plugin/plugin.json` and both version fields of `.claude-plugin/marketplace.json`
   (top-level `version` and `metadata.version`). An installed plugin sees a change only when it
   changes, and `validate_skills.py --base` fails a pull request that changes `skills/` without it.
   A major bump of React, TypeScript or Vite also edits the manifest descriptions if they name it.
9. The browser floor, at every audit. Set `build.target` to the newest Chrome, Edge, Firefox (never
   below 128, which Tailwind 4 needs) and Safari released on or before the audit date minus 30
   months, from the release dates in the current `@mdn/browser-compat-data`, in STACK.md and the
   scaffold `vite.config.ts`; `make validate` lists every other copy. Then check each browser API,
   HTML attribute and CSS feature the skills and the template use against that data by its exact
   compatibility key (`api.URL.parse_static`), not its web-features group (the `url` group is
   Baseline high while `URL.parse` needs Safari 18), and build a scaffold copy with every Tailwind class from the
   skills to scan the emitted CSS. Remove workarounds the new floor makes native (as the
   `light-dark()` rewrite was), fix or feature-detect every use still above it, and check the
   STACK.md `## Watch` rows that wait for the floor (`Temporal`, `URL.parse`, stream async
   iteration, `style-src-elem`).

Editing rules: no reflow, no touching the neighbouring sentence, keep every deliberately worded warning.
Never edit the verify copy; it is regenerated on every `make snippets`.

## 5. Verify

- `make check`, without `--skip-tests`.
- The scaffold gate from a copy outside the repository, as AGENTS.md `## Verification` lists it (the
  CI `scaffold` job runs the same commands).
- `claude plugin validate --strict .` and `npx skills add . --list` (exactly the fourteen skills).
- The exercise: build a throwaway app from the `frontend-scaffolding` text alone in a scratch
  directory, run its gate, delete it.
- `grep -rn '<package>'` and read each hit for the old version: it survives only in correction tables.
- `ls skills/frontend-scaffolding/assets/app` shows no `node_modules/`, `dist/`, `coverage/`,
  `test-results/` or `playwright-report/`.

## 6. Review and release

An independent, fresh-context review of the diff against the inventory table: every (b) and (c) row
has exactly one edit, no edit lacks a row. Show the complete diff; the pull request opens only on
the owner's explicit approval, its body the inventory table plus what was verified. Run the eval
suite (`make evals`) only with the approval AGENTS.md requires, and keep its summary under
`maintenance/`. After merge, on a clean tree at the merge commit, run `claude plugin tag --push`: it
validates the plugin, checks that `plugin.json` and the marketplace entry agree, and pushes the tag
`frontend-powers--vX.Y.Z` that Claude Code's dependency resolution looks for.

The pull request body is the release note.

Users of a third-party marketplace do not get updates automatically unless they turn auto-update on
for it; README.md tells them to run `claude plugin marketplace update frontend-powers` and
`claude plugin update frontend-powers@frontend-powers`.

## Audit of 22 November 2026

Cut-off: the three-day cooldown at install time on 22 November 2026, which fell at about 12:30Z on
19 November: a release published before it was taken (i18next-cli 1.91.2, 12:20Z), one after it was not.

| Moved | From | To | Why it matters |
|---|---|---|---|
| pnpm (`devEngines`, CI, Dockerfile) | 12.21.0 | 12.22.0 | security release: `pnpm audit` dropped advisories with a string id; a registry change skipped `minimumReleaseAge` and `trustPolicy` |
| jsdom | 30.1.3 | 31.0.1 | major; adds a native `reportError` that only logs, which the setup still replaces; suite unchanged |
| `@testing-library/jest-dom` | 7.0.1 | 8.0.0 | major; drops Vitest below 5, no test changes |
| vitest, `@vitest/coverage-v8` | 5.1.0 | 5.1.1 | the seeded shuffle now sorts files first, so a printed seed reproduces the order |
| `@tanstack/react-query` | 5.107.1 | 5.108.0 | pin lines only |
| msw, user-event, knip, wrangler | 3.0.6, 14.6.12, 6.45.1, 4.163.0 | 3.0.7, 14.6.13, 6.46.1, 4.165.0 | no teaching impact |
| i18next, react-i18next, i18next-cli (add-ons) | 27.1.3, 18.0.2, 1.88.0 | 27.2.2, 18.0.3, 1.91.2 | 27.2.0 lets a load-callback or listener error reach the app |
| lucide-react, virtua (add-ons) | 1.73.0, 0.54.2 | 1.76.0, 0.55.0 | no teaching impact |
| CI images | by tag | by digest, tag in a comment | same stance as the Dockerfile and the SHA-pinned actions |
| CI `check` job | — | `pnpm audit signatures` first | verifies registry signatures, also through a mirror |

Held back: i18next 27.2.3 (21 November, inside the cooldown on the audit day). It fixes a nested
`$t()` option injection under the `escapeValue: false` that `frontend-i18n` sets, so the next audit
takes it first, with the react-i18next and i18next-cli releases of the same pass. Query 5.108.1 and
5.108.2 (5.108.1 published 19 November 14:03Z) were also inside the cooldown and carry no
security fix. i18next-cli 1.91.3 (19 November 12:34Z) fell just after the cut-off. Unchanged after
checking: Node 26.13.1, every other scaffold pin, the Faro, react-table, centrifuge, eventsource-parser,
keycloak-js, oidc-client-ts and zustand add-ons, and the `node`, `caddy` and Playwright images
(same digests).

For the next audit:

- i18next 27.2.3 or later and i18next-cli 1.91.3 or later, as above.
- Every `## Watch` row in STACK.md: check whether its event has happened.
- Caddy 2.11.10: 2.11.9 is built with a Go release that scanners will flag.
- The `@opentelemetry/api` override for Faro: drop it once `@grafana/faro-web-tracing` accepts the
  current `@opentelemetry/api` (`pnpm peers check` without the override).
- `@tanstack/react-table` now ships agent skills: the install asks for approval; decline it.

## Browser floor of 23 November 2026

First set by this procedure: `chrome125`, `edge125`, `firefox128`, `safari17.5` (was `chrome119`,
`edge119`, `firefox128`, `safari17.4`), the newest releases on or before 23 May 2024 from
`@mdn/browser-compat-data` 8.1.10, Firefox raised from 126 to 128. Among the 661 web-features
entries Baseline low by that date, the highest requirements are Chrome 125, Firefox 126 and
Safari 17.5. `ios17.5` built byte-identical output and was left out. Consequences: `light-dark()`
ships natively (the Lightning CSS rewrite and its caveats were removed); `URL.parse` became
`new URL` in `try`/`catch` in `safe-url.ts` (both copies); the SSE reader became a `getReader()`
loop, since stream async iteration needs Safari 27. Next floor moves: Chrome 126 (11 June 2024),
Edge 126, Firefox stays 128, Safari 17.6 (29 July 2024), once the audit date passes 30 months
after them. Nothing runs on a real floor browser: Playwright's engines are current builds.

## Audit of 16 December 2026

Cut-off: the three-day cooldown on 16 December 2026 at 21:00Z, so 13 December 21:00Z.

| Moved | From | To | Why it matters |
|---|---|---|---|
| pnpm (`devEngines`, CI, Dockerfile) | 12.22.0 | 12.29.0 | 12.23 lists skill approvals as `Packages awaiting approval:`; 12.24 rewords the peer warning, writes keys in the file's quote style and warns about an `allowBuilds` entry no dependency matches (`workerd` after `pnpm remove wrangler`); 12.26 refuses a `devEngines.runtime` Node inside the cooldown; 12.28 makes `pnpm audit --ignore` write `audit.ignore` and deprecates `auditConfig` |
| Node (`devEngines`, `node` image) | 26.13.1 | 26.15.0 | security release; no skill claim changes |
| orval | 8.48.0 | 8.53.0 | 8.53 fixes GHSA-58mc-22m2-xq2p and makes `mutationInvalidates` return the invalidation; 8.52 generates a stream function and no key for a `text/event-stream` operation; 8.49 drops `@orval/zod`'s TypeScript 6; the client regenerates with typed query keys and `...Min` constants |
| jsdom | 31.0.1 | 31.3.0 | 31.1 adds `window.matchMedia`, which broke the stub test in `frontend-testing` |
| `@tanstack/react-router`, `router-plugin` | 1.170.46, 1.169.0 | 1.171.0, 1.170.1 | the first-load test and the slow-first-load spec pass; `routeTree.gen.ts` unchanged |
| `@playwright/test` and its image | 1.65.1 | 1.66.0 | pin lines; `devices["iPhone 17e"]` is 390 × 651 (the skill said 664, wrong on 1.65.1 too) |
| vite, knip, wrangler | 8.3.8, 6.46.1, 4.165.0 | 8.4.2, 6.56.0, 4.173.1 | pin lines only |
| Query, Form, Biome, Vitest, MSW, user-event, `@babel/core`, `@rolldown/plugin-babel`, `@vitejs/plugin-react`, axe, `@types/*` | 5.108.0, 1.33.5, 2.6.8, 5.1.1, 3.0.7, … | 5.108.7, 1.33.6, 2.6.11, 5.1.2, 3.0.10, … | no teaching impact; Query 5.108.5 and 5.108.6 break the `useMutationState` optimistic list, so never stop there |
| prek | 0.5.11 | 0.5.12 | fix-only; the scaffold and `.github/workflows/check.yml` |
| i18next (add-on) | 27.2.2 | 27.2.12 | 27.2.3 escapes `{{x}}` in nested options but `{{- x}}` still rewrites them, and GHSA-8wxj-2q28-5gvw (since 27.2.3, fixed in 27.2.13) lets a nested `$t()` with options make a `Trans` call render its other values unescaped: the guard test stays, its "delete this test" comment was wrong |
| i18next-cli, Faro, lucide-react (add-ons) | 1.91.2, 2.14.0, 1.76.0 | 1.98.0, 2.16.0, 1.91.0 | pin lines; Faro 2.16.0 still needs the `@opentelemetry/api` override (`pnpm peers check` fails without it) |
| virtua (add-on range) | 0.55 | 0.56 | the breaking change is Solid only; the React build is byte-identical |
| Claude Code in `check.yml` | 2.1.328 | 2.1.346 | newest past the cut-off |
| (re-measured) coverage branches without and with the React Compiler | 183, 333 | 213, 416 | STACK.md and `vite-config.md`; the reason to run coverage uncompiled holds |

Held back:

- Keycloak 26.8.3 (15 December; 37 security fixes, CVE-2026-127227 and CVE-2026-114461 among
  them) and Centrifugo v6.10.6 (14 December; rebuilt on Go and `x/net` releases scanners no longer
  flag). Both are inside the cooldown and fix advisories, but neither move was proven: the add-on
  verify copy that `make snippets` builds lacks the add-on's hand-applied steps (`PUBLIC_AUTH_ORIGIN`
  in `vite.config.ts`'s `PUBLIC_ENV`, the protected routes under `_signed-in/`), so its bundle has no
  auth origin and its end-to-end specs never reach Keycloak's form; Centrifugo's were not run. The 26.8.2 tag was re-pushed on 7 and 14 December with no
  published reason, so the pinned digest `7e66a96e…` stays too. Centrifugo v6.10.5 (6 December,
  past the cut-off) fixes GHSA-3r6c-vgv7-h9mr, which enforces `allowed_origins` on HTTP-streaming
  and SSE only; the skill connects over WebSocket, so it waits for the same proof as v6.10.6.
- i18next 27.2.13 (15 December, GHSA-8wxj-2q28-5gvw): inside the cooldown, and add-ons have no
  lockfile to take it early.
- prek 0.6.1: outside the `"0.5"` range. The config is unchanged, but on Git 2.54+ `prek install`
  registers the hook in git config, so `frontend-scaffolding` ("into `.git/hooks`") and
  `hooks-ci-editor.md` ("the shim carries `--cd=web`") would change.
- Inside the cooldown, no security fix: vite 8.4.3 and 8.4.4, knip 6.56.1 and 6.56.2, msw 3.0.11,
  `@babel/core` 8.1.8, `@types/react` 19.3.4, wrangler 4.174.0 and 4.175.0, lucide-react 1.92 and 1.93, Faro 2.16.1.

Unchanged after checking: Caddy 2.11.9 (no 2.11.10; same digest), the three GitHub actions (SHAs
re-resolved), React, zod, Base UI, Tailwind, TypeScript and every other add-on.

For the next audit:

- Keycloak 26.8.3 or later and Centrifugo v6.10.6 or later, each after an end-to-end run from an
  app assembled from the add-on's text, not from the verify copy.
- i18next 27.2.13 or later.
- Base UI: no release for 68 days on the audit date, the longest gap so far; the v1.10.0 release
  pull request has been open since 15 December. No release by the next audit fires its `## Watch` row.
- prek 0.6, as above. Caddy 2.11.10. The Faro override (still needed on 2.16.0).
- `frontend-tooling`'s description now triggers on `Packages awaiting approval`: run its triggering
  evals with the approval AGENTS.md requires. `frontend-testing`'s still names "jsdom lacking
  matchMedia", true only before jsdom 31.1; the descriptions total 7,977 of 8,000 characters.
- Keycloak runs by tag locally (`auth-tests.md`, now digest `8671e6d0…`) and by digest `7e66a96e…`
  in CI: one image move settles both.
- Proposals for the owner, not applied: orval's typed keys make the explicit
  `getQueryData<T>`/`setQueryData<T>` generics redundant; orval's `...Min` constants could replace
  `.min(1)` in the form examples (the evals match the literal); orval's generated stream function
  against `apiEvents`; wrangler 4.173 recommends Cloudflare's `cf` CLI; Biome 2.6.9 to 2.6.11 add
  nursery rules for Tailwind and TanStack Query.

## Browser floor of 16 December 2026

`chrome126`, `edge126`, `firefox128`, `safari17.5` (was `chrome125`, `edge125`): the newest
releases on or before 16 June 2024 from `@mdn/browser-compat-data` 8.1.13; Firefox 127 raised to
128, Safari 17.6 (29 July 2024) not yet reached. Every non-map file of the scaffold's build is
byte-identical to the build at the old floor. With Firefox and Safari unchanged, no API or CSS
feature the skills use moved across the floor, and every `## Watch` row that waits for the floor
still waits on Safari (`URL.parse` 18, stream async iteration 27, `style-src-elem` 26.2,
`Temporal` 27.3). Next floor moves: Chrome 127 (23 July 2024), Edge 127 (25 July 2024), Safari 17.6
(29 July 2024), Firefox 129 (6 August 2024).

## Red Flags — STOP

| Signal | Instead |
|---|---|
| Rewriting a section because it reads better | Revert; only the line the changelog invalidates changes. |
| A version bumped in a skill body only | The scaffold (and STACK.md for a major) first, the pin line last. |
| A passing snippet taken as proof the teaching is right | Read the prose beside the block against the changelog entry. |
| A changelog example pasted into a snippet | Run it under the scaffold's tsconfig and Biome first; the strict flags reject most upstream examples. |
| A new library appearing in a skill | Stop; it needs a STACK.md decision first. |
| A rename fixed in a snippet with no correction-table row | Add the row; it saves the reader arriving with the old spelling. |
| An edit outside the owning skill | Move it; the sibling gets a one-sentence cross-reference at most. |
| `pnpm install` run inside `skills/` | Delete the `node_modules/`; install in a copy outside the repository. |
| An action pinned by tag | Pin the full commit SHA with the tag in a comment. |
| A container image pinned by tag | Pin the digest with the tag in a comment. |
| The floor moved in `vite.config.ts` only | STACK.md's `build.target` list first; `make validate` then lists every stale copy. |
