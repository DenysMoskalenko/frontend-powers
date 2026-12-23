# Sources

The public sources behind the decisions in `STACK.md` and the skills, grouped by topic, each with the
decision it supports. Update this file whenever a decision in `STACK.md` changes: add the source that
justified the change and remove a source that no longer supports anything.

Decisions were also checked against installed package type definitions, changelogs inside package
tarballs, `--help` output and sandbox runs; those are recorded in the release inventory, not here.

## Contents

- [Tooling and language](#tooling-and-language)
- [Structure](#structure)
- [Routing and data](#routing-and-data)
- [Forms](#forms)
- [Styling and CSP](#styling-and-csp)
- [Testing](#testing)
- [Serving and security](#serving-and-security)
- [Auth](#auth)
- [i18n](#i18n)
- [Realtime](#realtime)
- [Workspace](#workspace)
- [Plugin authoring](#plugin-authoring)

## Tooling and language

| Source | URL | Supports |
|---|---|---|
| pnpm settings | https://pnpm.io/settings | `pnpm-workspace.yaml` keys: `minimumReleaseAge`, `saveExact`, `trustPolicy`, `allowBuilds` |
| pnpm dependency-resolution settings | https://pnpm.io/settings/dependency-resolution | v12 resolution defaults that need no key; `no-downgrade` as the strongest `trustPolicy` value |
| pnpm 12.22.0 release | https://github.com/pnpm/pnpm/releases/tag/v12.22.0 | the bump to 12.22 (`pnpm audit` dropped string-id advisories; a registry change skipped the cooldown and trust checks); security releases of pnpm taken at the next audit |
| pnpm 12.23.0 to 12.29.0 releases | https://github.com/pnpm/pnpm/releases | the bump to 12.29: `Packages awaiting approval:` (12.23), the peer-warning footer and the file's quote style (12.24), a `devEngines.runtime` Node inside the cooldown refused (12.26), `audit.ignore` replacing `auditConfig.ignoreGhsas` (12.28) |
| pnpm build settings | https://pnpm.io/settings/build | `allowBuilds` and `strictDepBuilds` replacing `onlyBuiltDependencies` |
| pnpm CLI settings | https://pnpm.io/settings/cli | `devEngines` with `onFail: "download"` (`pmOnFail` default) |
| pnpm audit | https://pnpm.io/cli/audit | the CI `audit` job with `--audit-level=high`, `audit.ignore`, advisory fixes under the cooldown |
| pnpm/setup README | https://github.com/pnpm/setup | the GitHub CI setup step taking pnpm and Node from `devEngines` |
| pnpm/action-setup README | https://github.com/pnpm/action-setup | the alternative replaced by `pnpm/setup` |
| Announcing TypeScript 7.0 | https://devblogs.microsoft.com/typescript/announcing-typescript-7.0/ (also cited as https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/) | TS 7 defaults (`strict`, `types: []`, `noUncheckedSideEffectImports`), removed options, no compiler API until 7.1; typescript-eslint needs TypeScript 6 beside 7 (the `## Watch` row) |
| React Compiler introduction | https://react.dev/learn/react-compiler/introduction | the React Compiler on in dev and build, no new `useMemo`, `useCallback` or `memo` |
| React `<form>` reference | https://react.dev/reference/react-dom/components/form | form actions run in a Transition and reset uncontrolled fields, so TanStack Form stays the one owner |
| React Compiler `incompatible-library` lint | https://react.dev/reference/eslint-plugin-react-hooks/lints/incompatible-library | TanStack Form kept over react-hook-form under the compiler |
| React 19.3 blog post | https://react.dev/blog/2026/09/09/react-19-3 | React 19.3 API facts in `frontend-code-style` |
| web-features: Temporal | https://web-platform-dx.github.io/web-features-explorer/features/temporal/ | `Date` and `Intl` instead of `Temporal`: the browser floor lacks it; the `## Watch` trigger (Chrome 144, Firefox 139, Safari 27.3) |
| Biome VS Code reference | https://biomejs.dev/reference/vscode/ | the scaffold's `.vscode/` settings |
| Playwright CI | https://playwright.dev/docs/ci | the Playwright image tag equal to `@playwright/test`, no browser cache |
| MDN browser compatibility data | https://github.com/mdn/browser-compat-data | the browser floor: release dates for "audit date minus 30 months", and each API's first version by its exact key (`api.URL.parse_static`) |
| web-features | https://github.com/web-platform-dx/web-features | cross-check of the floor: the highest requirement among features Baseline by the cut-off; a group's status is not its members' |
| Tailwind CSS compatibility | https://tailwindcss.com/docs/compatibility | Firefox 128 as the floor's minimum for Tailwind 4 |
| Base UI supported browsers | https://raw.githubusercontent.com/mui/base-ui/master/.browserslistrc | Base UI's own minimum is below the floor |
| TanStack Query installation | https://tanstack.com/query/latest/docs/framework/react/installation | Query's documented browser minimum is below the floor |
| pnpm `.npmrc` | https://pnpm.io/npmrc | `.npmrc` keeps registry URLs and certificates, and a `${VAR}` token only in the user-level file; behaviour settings move to `pnpm-workspace.yaml` |
| GitHub Actions triggers | https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows | `audit-full` on `schedule` and `workflow_dispatch`: default branch only; a public repository's schedule stops after 60 days without activity |
| GitLab pipeline schedules | https://docs.gitlab.com/ci/pipelines/schedules/ | `audit-full` in a schedule pipeline, created under Build > Pipeline schedules |

## Structure

| Source | URL | Supports |
|---|---|---|
| bulletproof-react project structure | https://github.com/alan2207/bulletproof-react/blob/master/docs/project-structure.md | the `routes -> features -> shared` direction, no cross-feature imports, no barrels |
| Feature-Sliced Design overview | https://feature-sliced.design/docs/get-started/overview | the rejected alternative: six layers with slices and segments |
| Feature-Sliced Design public API | https://feature-sliced.design/docs/reference/public-api | its `index.ts` re-exports conflict with no barrels and `autoCodeSplitting` |
| Biome GritQL reference | https://biomejs.dev/reference/gritql/ | boundary enforcement through `biome-plugins/boundaries.grit` |
| Biome `noPrivateImports` | https://biomejs.dev/linter/rules/no-private-imports/ | why the built-in rule does not cover layer boundaries |
| TanStack Router file naming conventions | https://tanstack.com/router/latest/docs/framework/react/routing/file-naming-conventions | directory routes and route-file naming |
| TanStack Router code splitting | https://tanstack.com/router/latest/docs/framework/react/guide/code-splitting | `autoCodeSplitting`; a route file exports only `Route` |

## Routing and data

| Source | URL | Supports |
|---|---|---|
| TanStack Router external data loading | https://tanstack.com/router/latest/docs/framework/react/guide/external-data-loading | loaders that fill the Query cache |
| TanStack Router Query integration | https://tanstack.com/router/latest/docs/framework/react/integrations/query | loaders read through `loadQuery` over `queryClient.query`; `ensureQueryData` deprecated |
| TanStack Router preloading | https://tanstack.com/router/latest/docs/framework/react/guide/preloading | `defaultPreloadStaleTime: 0`, so Query owns freshness |
| React Router 8.0 changelog | https://reactrouter.com/8.0.0/changelog.md | the `## Watch` row: no typed, validated search params in data mode |
| orval output configuration | https://github.com/orval-labs/orval/blob/master/docs/content/docs/reference/configuration/output.mdx | `override.zod.exactOptional`; the `zod/mini` variant in `## Watch` |
| orval full configuration example | https://github.com/orval-labs/orval/blob/master/docs/content/docs/reference/configuration/full-example.mdx | `urlEncodeParameters: true`, so a path parameter cannot reach another endpoint |
| orval 8.49.0 to 8.53.0 releases | https://github.com/orval-labs/orval/releases | the bump to 8.53: GHSA-58mc-22m2-xq2p fixed and `mutationInvalidates` returning the invalidation (8.53), a stream function and no query key for a `text/event-stream` operation (8.52), no TypeScript 6 under `@orval/zod` (8.49) |
| TanStack Query `QueryClient` reference | https://tanstack.com/query/latest/docs/reference/QueryClient | `query` and `infiniteQuery`, the deprecated `prefetchQuery` and `fetchQuery` |

## Forms

| Source | URL | Supports |
|---|---|---|
| Base UI forms handbook | https://base-ui.com/react/handbook/forms | TanStack Form with Base UI `Field` parts, no Base UI `Form` |

## Styling and CSP

| Source | URL | Supports |
|---|---|---|
| Tailwind CSS upgrade guide | https://tailwindcss.com/docs/upgrade-guide | Tailwind 4 CSS-first setup in one `src/styles.css` |
| Tailwind CSS theme variables | https://tailwindcss.com/docs/theme | semantic tokens through `@theme inline`, `--color-*: initial` |
| virtua 0.56.0 release | https://github.com/inokawa/virtua/releases/tag/0.56.0 | the add-on range `0.56`: its breaking change drops Solid v1 only |

## Testing

| Source | URL | Supports |
|---|---|---|
| MSW 3.0.0 release | https://github.com/mswjs/msw/releases/tag/v3.0.0 | MSW 3 as ESM-only, `onUnhandledFrame`, import paths |
| Vitest 5 migration guide | https://vitest.dev/guide/migration | `vi.mock` only at module top, Vitest 5 defaults |
| Vitest 4 migration guide | https://v4.vitest.dev/guide/migration | `projects` replacing `workspace` and the removed match-glob options |
| Vitest Browser Mode | https://vitest.dev/guide/browser/ | jsdom kept for route tests; the browser-mode row in `## Watch` (`vitest/browser` events, sealed-module mocking) |
| Announcing Vitest 4 | https://voidzero.dev/posts/announcing-vitest-4 | Browser Mode stable since 4.0 |
| Vitest reporters | https://vitest.dev/guide/reporters | no `reporters` key, so the agent reporter is picked automatically |
| InfoQ: Vitest 4.1 for AI agents | https://www.infoq.com/news/2026/05/vitest-4-1-ai-agents/ | the agent reporter |
| jest-dom 8.0.0 release | https://github.com/testing-library/jest-dom/releases/tag/v8.0.0 | jest-dom 8: drops Vitest below 5, no test changes |
| jsdom 31.0.0 release | https://github.com/jsdom/jsdom/releases/tag/v31.0.0 | jsdom 31: a native `reportError` that only logs, which the setup replaces; the new CSS engine in the jsdom `## Watch` row |
| jsdom 31.1.0 release | https://github.com/jsdom/jsdom/releases/tag/v31.1.0 | the native `matchMedia` answering for a fixed 1024 × 768 screen, which `stubMatchMedia` overrides |
| Playwright authentication | https://playwright.dev/docs/auth | storage-state files per account in end-to-end tests |

## Serving and security

| Source | URL | Supports |
|---|---|---|
| Cloudflare static assets binding | https://developers.cloudflare.com/workers/static-assets/binding/ | `wrangler.jsonc` with an `assets` block and no Worker script |
| Cloudflare static assets headers | https://developers.cloudflare.com/workers/static-assets/headers/ | the generated `_headers` file and detaching `Cache-Control` on `/assets/*` |
| Cloudflare static assets redirects | https://developers.cloudflare.com/workers/static-assets/redirects/ | no `_redirects` SPA rule: wrangler rejects `/* /index.html 200` as a loop |
| Cloudflare SPA routing | https://developers.cloudflare.com/workers/static-assets/routing/single-page-application/ | `not_found_handling: "single-page-application"` and its missing-asset limit; the `## Watch` row for a configuration-only 404 |
| Cloudflare HTML handling | https://developers.cloudflare.com/workers/static-assets/routing/advanced/html-handling/ | the default `html_handling` of the `assets` block |
| Cloudflare billing and limitations | https://developers.cloudflare.com/workers/static-assets/billing-and-limitations/ | static assets with no Worker script as the default deploy target |
| Cloudflare with GitLab CI/CD | https://developers.cloudflare.com/workers/ci-cd/external-cicd/gitlab-cicd/ | one `wrangler deploy --env <env>` per build from CI |
| Cloudflare version affinity | https://developers.cloudflare.com/workers/versions-and-deployments/gradual-deployments/version-affinity/ | no gradual deployments: a split rollout serves two versions at once |
| Cloudflare version skew | https://developers.cloudflare.com/workers/versions-and-deployments/version-skew/ | a deploy reaches every location within a few seconds, so new HTML can meet the previous asset set |
| nginx security advisories | https://nginx.org/en/security_advisories.html | nginx rejected for the container |
| Grafana Alloy `faro.receiver` | https://grafana.com/docs/alloy/latest/reference/components/faro/faro.receiver/ | optional Faro telemetry, receiver CORS and source-map settings |
| Grafana Alloy Faro exporters source | https://github.com/grafana/alloy/blob/main/internal/component/faro/receiver/exporters.go | source maps resolved by `meta.app.release`, hence `__RELEASE__` |
| Caddyfile concepts | https://caddyserver.com/docs/caddyfile/concepts | `{$VAR}` is substituted before the Caddyfile is parsed, so it cannot reach the bundle: configuration stays build-time |
| CSP `report-uri` | https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/report-uri | a browser that supports `report-to` ignores `report-uri`, which stays as the fallback |

## Auth

| Source | URL | Supports |
|---|---|---|
| RFC 10017 (BCP 212) | https://www.rfc-editor.org/rfc/rfc10017.txt | Authorization Code + PKCE, tokens in memory, refresh rotation; the stated deviation, quoted from §6.3.4.3 ("not recommended for business applications, sensitive applications, and applications that handle personal data"), §6.1.4.3 and §5.1.3 |
| IETF OAuth list message on RFC 10017 | https://mailarchive.ietf.org/arch/msg/oauth/VxtwQa4eBrl1Xt9AngohL3BYAFo/ | the same browser-client guidance |
| Keycloak JavaScript adapter | https://www.keycloak.org/securing-apps/javascript-adapter | tokens in memory, never persisted; silent check-sso falling back to a redirect |
| keycloak-js releases | https://github.com/keycloak/keycloak-js/releases | keycloak-js 26.2 behaviour (`updateToken`, `checkLoginIframe`) |
| oidc-client-ts | https://github.com/authts/oidc-client-ts | the pick for a non-Keycloak identity provider |
| Search Engine Land: Privacy Sandbox shut down | https://searchengineland.com/google-officially-shuts-down-privacy-sandbox-463561 | third-party-cookie behaviour behind `checkLoginIframe: false` and the silent-SSO limits |
| eMarketer: Privacy Sandbox elimination | https://www.emarketer.com/content/google-s-privacy-sandbox-elimination-ends-quest-cookieless-chrome | the same |

## i18n

| Source | URL | Supports |
|---|---|---|
| i18next changelog | https://raw.githubusercontent.com/i18next/i18next/master/CHANGELOG.md | i18next 27, `fallbackLng` defaulting to `false`; 27.2.3's nested `$t()` option-injection fix, taken in the 16 December 2026 audit |
| i18next advisory GHSA-8wxj-2q28-5gvw | https://github.com/i18next/i18next/security/advisories/GHSA-8wxj-2q28-5gvw | the nested-`$t()` guard test kept on 27.2.3 to 27.2.12, where a nested call with options can leave a `Trans` call's values unescaped |
| react-i18next v17 to v18 migration | https://react.i18next.com/latest/migrating-v17-to-v18 | react-i18next 18 API changes |

## Realtime

| Source | URL | Supports |
|---|---|---|
| MSW server-sent events | https://mswjs.io/docs/sse/ | SSE tests with MSW |

## Workspace

| Source | URL | Supports |
|---|---|---|
| pnpm workspaces | https://pnpm.io/workspaces | source-only packages, `catalog:` and `workspace:*` |
| pnpm versioning | https://pnpm.io/versioning | lockstep versions with `versioning.fixed` instead of changesets |
| pnpm change | https://pnpm.io/cli/change | `pnpm change` for release notes |
| pnpm settings | https://pnpm.io/settings | scoped registries and `minimumReleaseAgeExclude` for an own scope |

## Plugin authoring

| Source | URL | Supports |
|---|---|---|
| Claude Code skills | https://code.claude.com/docs/en/skills.md | frontmatter, compaction limits; the skill listing at 1 % of the context window, whole descriptions of the least-invoked skills dropped on overflow |
| Claude Code environment variables | https://code.claude.com/docs/en/env-vars | `SLASH_COMMAND_TOOL_CHAR_BUDGET`: the 8,000-character fallback for the whole session's listing |
| Codex: build skills | https://learn.chatgpt.com/docs/build-skills | Codex's listing budget (2 % of the context window, 8,000 characters when unknown); names and locations only by default since CLI 0.176 |
| Claude Code plugins reference | https://code.claude.com/docs/en/plugins-reference.md | `.claude-plugin/plugin.json` and how the `skills` key combines |
| Claude Code marketplace reference | https://code.claude.com/docs/en/plugins/marketplace-reference.md | `.claude-plugin/marketplace.json` |
| Claude Code plugin loading | https://code.claude.com/docs/en/plugins/loading.md | auto-update off for third-party marketplaces; a local-path plugin loads in place |
| Claude Code plugin dependencies | https://code.claude.com/docs/en/plugins/dependencies.md | third-party skills cannot be declared as dependencies |
| Claude Code publishing plugins | https://code.claude.com/docs/en/plugins/publish.md | version bumps and `claude plugin tag` |
| Claude Code measuring plugins | https://code.claude.com/docs/en/plugins/measure.md | token cost of the skill listing |
| Claude Code plugin CLI reference | https://code.claude.com/docs/en/plugins/cli-reference.md | install, update, validate commands |
| Claude Code plugin evals | https://code.claude.com/docs/en/plugin-evals.md | `make evals` through `claude plugin eval` |
| Claude Code settings reference | https://code.claude.com/docs/en/settings-reference.md | skill-listing budget settings |
| Agent Skills overview | https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview.md | skill shape and progressive loading |
| Agent Skills best practices | https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices.md | budgets, one-level references, descriptions; a baseline without the skill and every supported model, behind the next eval run in `pressure-tests.md` |
| Agent Skills specification | https://agentskills.io/specification.md | `name` rules shared by all harnesses |
| Optimizing skill descriptions | https://agentskills.io/skill-creation/optimizing-descriptions.md | trigger words first in descriptions |
| Agent Plugins manifest | https://agent-plugins.org/plugin-authors/manifest.md, https://agent-plugins.org/llms.txt | no root Agent Plugins manifest for now (the `## Watch` row) |
| Codex: build plugins | https://developers.openai.com/codex/plugins/build | the root `plugin.json` as Codex's primary manifest, `.codex-plugin/plugin.json` as its compatibility fallback; the Plugins Directory |
| OpenAI plugin build guide | https://developers.openai.com/plugins/build/plugins.md | `.codex-plugin/plugin.json` |
| OpenAI plugin submission | https://developers.openai.com/plugins/deploy/submission.md | the `skills` key in the Codex manifest |
| Codex skills | https://developers.openai.com/codex/skills.md | `agents/openai.yaml` per skill |
| Codex CLI reference | https://developers.openai.com/codex/cli/reference.md | Codex install commands |
| Grok Build (formerly Cursor) plugins | https://docs.grok.com/build/agents-window/plugins.md, https://docs.grok.com/build/agents-window/reference/plugins.md | `.cursor-plugin/plugin.json`, local plugin folder; `/add-plugin` is no longer described |
| Grok Build skills | https://docs.grok.com/build/agents-window/skills.md | skill frontmatter fields Grok Build reads |
