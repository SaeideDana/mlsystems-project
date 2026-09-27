# How this repository gets new lab material

Your repository is a **fork** of the course template. At the start of every lab we publish a new release of the template
(git tag `lab1`, `lab2`, ...). You merge that release into your project; your own work stays untouched.

```mermaid
flowchart LR
    T1[template: lab1] --> T2[template: lab2] --> T3[template: lab3]
    T1 -->|fork| P1[your project]
    P1 --> P2[your work in lab 1]
    T2 -->|git merge lab2| P3[your project + lab 2 material]
    P2 --> P3
    P3 --> P4[your work in lab 2]
    T3 -->|git merge lab3| P5[...]
    P4 --> P5
```

## Once, after cloning your fork

```bash
git remote add upstream ssh://git@gitlab.hochschule-stralsund.de:2224/kurse-soelter/mlsystems-project-template.git
git fetch upstream --tags
```

## At the start of each lab (example: lab 2)

```bash
git fetch upstream --tags
git merge lab2 -m "Merge course material for lab 2"
git push
```

Then read `labs/lab2.md`. If a lab needs new Python packages, its instructions tell you which `uv add` to run.

## Who owns which file

A release only **adds new files** or changes files owned by the course, so merges should not conflict.

| Owned by the course (do not edit) | Owned by you |
|---|---|
| `AGENTS.md`, `COURSE.md` | `README.md`, `pyproject.toml`, `uv.lock`, `profiles.yml` |
| `labs/` | `src/`, `sql/`, `notebooks/`, `tests/` |
| `seeds/` | `docs/architecture.md`, `docs/prompts.md` |
| `docs/design/lab1.md` (provided design) | `docs/design/lab2.md`, ... (your own designs) |
| — | `reports/` (we add an empty `reports/labN.md` per lab; you fill it in) |

Want to give the agent project-specific rules? Put them in `docs/team-rules.md` and tell the agent to read it. Do not edit `AGENTS.md`.

If a merge does conflict anyway (you edited a course file): keep the course version with
`git checkout --theirs <file>` and move your change elsewhere, then `git add <file> && git commit`.
