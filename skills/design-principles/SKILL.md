---
name: design-principles
description: "Write, update or apply a project's design principles. Use when making a design choice with real tradeoffs, or when the owner's feedback reveals a lasting preference."
---

# Design Principles

Principles let an agent make the choice the owner would have made. They belong to
the project, so keep them in the project.

## Find them

Use the project's existing principles, wherever they live (`docs/principles.md`,
`AGENTS.md`, a style or writing guide). Create `docs/principles.md` only if there
are none and the owner asked for them. Don't copy shared rules into it.

## Apply them

1. Name the choice and the options that are really available.
2. Find the principles that separate those options. Ignore the rest.
3. Choose, and cite the principle in one line. If two conflict, use their stated
   order. If there's no order, make the easily undone choice and say so. Ask when
   it can't be undone.
4. If no principle helps, decide from the project's goals and report the gap.

## Write or change them

Draw on evidence: the owner's words, corrections, and choices they kept or
reversed. Never invent a preference. Mark anything you inferred as proposed until
the owner agrees.

```markdown
## Prefer <this> over <that>
Why: <what goes wrong otherwise>
Example: <a real choice from this project, with a link or date>
Except: <when the other option wins, or "none known">
```

- A principle must rule out something a sensible person might do. "Write good
  code" rules out nothing.
- Order them by which wins in a conflict. Around ten is plenty. Merge or sharpen
  one before adding another.
- If a test or lint rule can enforce it, write that instead.
- Before saving, try it on two past choices: one it should settle and one it
  should leave alone. Fix the wording if either comes out wrong.
