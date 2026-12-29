---
name: empirical-research
description: "Test an idea against a project's principles and goals with real evidence before adopting it. Use for \"should we\" questions, new tools or approaches, and uncertain feature ideas."
---

# Empirical Research

Turn "should we do this?" into a tested answer. Skip it for simple lookups, small
edits, and work the owner has already decided on.

1. **Frame it.** State the idea, the problem it solves, and what happens if we do
   nothing. Read the project's principles and goals (see `design-principles` and
   `project-goals`). If there are none, use the owner's request and the repo's
   rules, and say which criteria you assumed.
2. **Say what would change your mind.** Before testing, write down the result that
   would rule the idea out and the result that would support it.
3. **Look at what exists.** Check the project's history for earlier attempts, then
   primary sources. Someone recommending it is a lead to follow up.
4. **Run the cheapest check that could prove it wrong.** Use a real case from the
   project and compare with what we do now, on the same input. Work in a scratch
   copy. Repeat noisy results. Don't install, publish or spend without permission.
5. **Attack the answer.** Try the strongest case against your conclusion.
6. **Decide.** Adopt, adapt, reject, or not enough evidence.

Report the decision first, then:

- what you tested and saw, with the command or link
- which principle or goal decided it
- what you're inferring and what you couldn't check
- what result would reverse the decision

A failed or skipped check is unknown. It never counts for or against. Ask the
owner only when the evidence leaves a tradeoff that is theirs to make. If their
answer would settle future choices too, propose it as a principle.

A verdict isn't permission to build. Carry on only if the request included that.
