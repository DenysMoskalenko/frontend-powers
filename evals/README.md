# Evaluation Scenarios

One file per skill: `evals/<skill>.md`. These are the acceptance tests for skill behaviour.
A change that alters what a good agent response looks like updates the matching file in the
same commit.

## Format

`scripts/validate_skills.py` parses every file, so the headings and labels below are exact:
the same characters, the same case, a plain hyphen in `Eval N - name`, a colon after each
bold label, and `-> ` followed by a backticked skill name on every should-not-load line.

```markdown
# <skill-name>

### Triggering

**Should load**

1. <prompt a user would actually type>
2. ... (five or more, including the package and API names a reader arrives with)

**Should not load**

1. <prompt> -> `<skill-that-should-win>`
2. ... (five or more, each naming the owning skill)

### Eval 1 - <short name>

**Prompt**: <what the user asks>

**Fixture**: <scaffold, empty or backend-repo>

**Must produce**:

- <observable, checkable property of a good answer>

**Must not produce**:

- <the specific wrong pattern this eval exists to catch>

### Probe 1 - <short name>

**Prompt**: <a realistic request that tempts the one mistake this probe exists to catch>

**Fixture**: scaffold

**Wrong answer**: `<JavaScript regex matching the mistake in code, never in a warning about it>`

**Right answer**: `<optional JavaScript regex that a correct answer contains>`
```

What the validator checks: one `### Triggering` heading; a `**Should load**` block with at
least five `N. ` lines; a `**Should not load**` block with at least five `N. ` lines, each
containing `` -> `skill` ``, where the skill is another of the fourteen skills or one of the
third-party skills listed in AGENTS.md; at least three `### Eval N - <name>` headings, all above
the first probe, each followed by the three labelled lines `**Prompt**:`, `**Must produce**:`,
`**Must not produce**:`; every `### Probe N - <name>` block has `**Prompt**:` and a
backticked `**Wrong answer**:`; a `**Fixture**:` line, where present, is `scaffold`, `empty` or `backend-repo`.

`**Note**:` is optional and written for maintainers. The prompt ends at the next `**` label, so a
note placed after `**Prompt**:` never reaches the model under test: put there what a reader of the
eval needs to know and the model must not be told.

`**Fixture**:` is optional. It says what the working directory holds when the case runs:
`scaffold` (the default) is a copy of `skills/frontend-scaffolding/assets/app/` without
`node_modules/` or build output, whose `package.json` holds the package versions, so prompts do not
name them; `empty` is an empty directory, the default for
frontend-scaffolding; `backend-repo` is a git repository with one commit holding `backend/`
(an OpenAPI 3.1 `backend/openapi.json` with list, get and create on `orders`, and a FastAPI
`backend/main.py`) and one uncommitted change to `backend/main.py`.

Rules:

- Should-not-load prompts must name the skill that should win instead. That is how
  ownership boundaries get tested, not just asserted. A third-party winner is not loaded during
  a run, so its case checks only that this skill did not fire.
- "Must produce" items are observable in the answer: a named API, a file path, a specific
  rule being applied. Not "is helpful".
- "Must not produce" is the point of the eval. Write the failure you actually saw or
  expect, not a generic warning.
- An eval never contradicts its skill or a sibling skill. The status an error maps to, the
  file a rule lives in, and the skill that owns a topic are read from the skills, not
  remembered.
- Should-load prompts use the words a user types, not phrases copied from the description.
  Should-not-load prompts are near misses: a request a sibling owns that shares words with
  this skill.
- A probe tests one rule from `## Important` or a Red Flags table. Its wrong-answer regex
  matches the mistake in code (`useEffect\(\s*\(\)\s*=>\s*\{[^}]*fetch\(`), so an answer that
  warns against the mistake still passes.

## Running the suite

`make evals` turns these files into cases for `claude plugin eval` and runs them. Every run is
a billed model call on your account, so the suite is not part of `make check` or CI. After the
approval AGENTS.md requires, run:

- when a new model ships, the core probes: those the arm without the plugin failed in the latest
  record under `maintenance/`;
- after a skill's description changes, its trigger cases;
- before a release that rewrites skills, the full suite.

`scripts/build_eval_cases.py` writes a clean copy of the plugin to the gitignored
`evals/.run/` (or `--out DIR`), with one case per prompt under `evals/.run/cases/<skill>/`. It
regenerates only a directory that is empty or carries its `.generated-by-build-eval-cases`
marker, and refuses the repository and its ancestors:

- every should-load prompt checks that the skill fired;
- every should-not-load prompt checks that it did not fire and, when the winner is one of the
  fourteen, that the winner did;
- every eval gets one judged grader per `Must produce` and `Must not produce` line, run with and
  without the plugin, so the score difference shows what the skill adds;
- every probe gets a regex grader, run with and without the plugin.

Pass options through `EVAL_ARGS`, for example
`make evals EVAL_ARGS="--tag frontend-forms --max-cost-usd 20"`, or `--case <glob>` for single
cases. Each case is tagged with its
skill and one of `trigger`, `eval` or `probe`. Results land in `evals/.run/cases/results/`;
`python3 scripts/summarize_evals.py <result.json>...` turns `--json` output into the per-case
summary kept in `maintenance/`.

Costs and limits, measured on 23 December 2026 in this repository's first runs of the generated
cases (about 1,560 runs, one per case, model and arm; API-price equivalent, not what a subscription
bills):

| Agent cost per run | Opus 5.6 | Sonnet 5.6 |
|---|---|---|
| eval, with the plugin / without | $0.54 / $0.42 | $0.23 / $0.16 |
| probe, with the plugin / without | $0.33 / $0.24 | $0.15 / $0.10 |
| trigger, with the plugin only | $0.28 | $0.15 |

- One run of every case is then about $250 on Opus 5.6 and $110 on Sonnet 5.6, judge excluded.
  `claude plugin eval` makes three runs per case unless `--runs 1` is passed.
- The judge votes three times on every `Must` line of an eval: about $0.45 more per eval run with
  `claude-sonnet-5-6` as `--judge-model`, $0.02 with the default Haiku.
- `--max-cost-usd` is checked before each run starts, so runs already in flight can pass it: set it
  lower than the budget.
- The judge fails some lines that a long reply plainly satisfies: with `claude-sonnet-5-6` judging,
  9 of the 30 lines that both models failed were of this kind. Read the answer before you act on a
  failed line, and keep each Must line a single requirement that can be checked on its own.
- Trigger cases don't need a baseline arm: pass `--ablation none --tag trigger`.
