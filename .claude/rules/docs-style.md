# Writing docs

- English, short sentences, tables for comparisons.
- Never use long dashes (em dash or en dash). Use commas, colons, parentheses or a plain hyphen. A hook and CI enforce this.
- Milestones live in docs/ROADMAP.md and always have acceptance criteria as checkboxes. Tick them in the PR that delivers them.
- Significant decisions get an ADR in `docs/adr/NNNN-title.md` (Status, Context, Decision, Consequences) and a row in `docs/adr/README.md`.
- Learning notes: `docs/learning/Mn.md` from the template. Lessons worth showing in an interview go to the "What I learned" table in README.md with a link to the commit or PR.
- Link to official docs (o3de.org, docs.aws.amazon.com) rather than blog posts.

## Minimum docs

Written for a person who has never seen the project. They read the README, then the architecture doc, and can find their way around. CLAUDE.md and `.claude/rules/` are for the agent and do not count.

| Doc | When | Contents |
|---|---|---|
| `README.md` | Always | What it is and who it is for, requirements, quick start (install, run, test), folder layout, links to the docs below |
| `docs/architecture.md` | Once the code has more than one module | Components and what each does, how data flows between them, where each part lives in the tree, external services and contracts |
| `docs/adr/NNNN-title.md` | A decision someone could reasonably question (a library, a layer, a data format, a trade-off) | Status, Context, Decision, Consequences |
| `docs/api.md` | The run payload and leaderboard contract | Versioned contract shared by the game and the backend |

- A change that adds a module, a component, an external service or a data format updates `docs/architecture.md` in the same change.
- When a doc from this table is missing, say so in the PR or review instead of skipping it silently. Write it when the task touches that area.
- Describe what the code does today. No plans, no features that do not exist yet (plans belong in docs/ROADMAP.md).

## Keeping docs findable

Agents find docs by file name, the index and search, so the structure matters more than any tooling.

- Once `docs/` holds more than three files, `docs/README.md` is the index: one line per doc saying what it covers. Every new doc is added there in the same change.
- One topic, one file, one source of truth. Link to it instead of repeating its content elsewhere.
- Clear file names that say the topic (`combat.md`, not `notes2.md`). Split a doc past ~300 lines by topic.
- Delete or merge stale docs instead of leaving several versions side by side.
- Once the index passes ~15 docs, generate it with a script from each doc's title and first line instead of editing it by hand, so it cannot drift.
- Walk test: a new session with no memory, given only the repo, can say what the project is, where the code for a feature lives and how to run the checks. When it cannot, the docs have a gap.
