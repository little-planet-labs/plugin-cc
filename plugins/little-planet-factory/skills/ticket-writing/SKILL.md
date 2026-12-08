---
name: ticket-writing
description: Draft, rewrite, or refine work tickets, issues, feature requests, and bug reports for any tracker or as standalone Markdown. Write a clear outcome and testable acceptance criteria, and resolve how much implementation detail to include from the user's request and project or user CLAUDE.md settings. Use for ticket descriptions, not progress comments or implementing a ticket.
---

# Ticket writing

Write a ticket another person can pick up without reading this conversation. Say what needs to change, why it matters if that isn't obvious, and what would prove it's done. This skill governs the title and description, not where the ticket goes, who owns it, or whether it gets filed.

## Choose the contents mode

Use the first valid setting, in this order:

1. An explicit instruction from the user for this draft or batch (for example, "include the approach for this one"). It doesn't change their saved preference.
2. The project `CLAUDE.md` for the work the ticket describes. Use the project-root `CLAUDE.md` first, then `.claude/CLAUDE.md` at that root if the first doesn't set a valid mode. Don't use the settings of a different repo just because the session started there. If there is no known project, skip this level.
3. The user `~/.claude/CLAUDE.md` on this machine.
4. `outcome-only` if no preference is set.

Both project and user files use the same block:

```markdown
## Ticket writing

contents: outcome-only
```

Use the instructions Claude Code already loaded when the source is clear. If the source is unclear, check the applicable files rather than guessing which setting is the project's. A missing block or key is unset. If the block has an unknown value or conflicting entries, mention the file and valid values outside the draft, then fall through to the next source. Don't ask just to pick a default, and don't change either file unless asked.

| Mode | What belongs in the ticket |
|---|---|
| `outcome-only` | The problem or requested change, the intended outcome, and observable acceptance criteria. For a bug, give the shortest known repro and actual vs. expected behavior. Include genuine scope boundaries, externally visible constraints, and input/output examples when they define the contract. Leave out proposed fixes, root-cause analysis, internal file paths, and implementation steps. |
| `approach-included` | Everything in `outcome-only`, plus a brief **Approach** section when there is a known or proposed direction. Give the direction and any constraint or tradeoff that explains it. Mark suggestions as proposed, not required. Skip the section if there's no grounded approach. |
| `verbose` | Everything relevant from the other modes, plus details that help someone deliver the work: affected areas, implementation steps, dependencies, edge cases, risks, or a verification plan. Include concrete references when known and separate confirmed decisions from proposals and open questions. Don't fill sections just to make the ticket longer. |

An externally visible API, emitted artifact, or exact error message can be an outcome. An internal helper or a choice of storage mechanism usually isn't. Keep proposed mechanics out of acceptance criteria in every mode; keep supporting verification steps separate from what must be true.

## Write the draft

1. **Title.** Name the change or symptom in plain language. Add the affected area if it helps the reader recognize the work. Avoid vague titles like "Improve exports."
2. **Problem or goal.** Lead with the concrete pain point or desired change. Give only the context the reader needs. For bugs, distinguish what was observed from what was expected, and include the environment, inputs, or repro steps when they matter and are known. Don't imply a wider impact than the evidence supports.
3. **Acceptance criteria.** State each distinct, observable condition for success. Name relevant actors, inputs, states, and expected results; use concrete examples and backtick literal values. List steps in order when order matters. For a simple bug, a precise expected-behavior statement can do the work of a separate criteria section. If an agreed spec is authoritative, link it rather than inventing or duplicating a competing checklist.
4. **Add only what the chosen mode calls for.** Use required project templates and terminology, but don't pad optional sections or turn a template heading into permission to guess. Write directly, without filler or narration about how the ticket was written.

Don't invent requirements, estimates, root causes, links, attachments, or test results. Ask about missing decisions that change scope or what counts as done; keep unresolved facts explicit instead of presenting them as settled. When refining an existing ticket, preserve agreed requirements, links, and template structure. Only rewrite what the user or the tracker workflow authorizes; a contents setting doesn't justify stripping someone else's text.

Return the title and body as a draft unless the user asked to create or update a ticket. For authorized writes, follow the applicable tracker instructions. Using this skill doesn't require a tracker or authorize a write.

## Example: the same scope at three levels

**Title:** Export filtered orders as CSV

**`outcome-only` body:**

> Support staff need to share the orders they're looking at without removing unrelated rows in a spreadsheet.
>
> **Acceptance criteria**
> 1. With the status filter set to `Refunded`, the CSV includes every matching order, including matches beyond the current page, and no orders of other statuses.
> 2. If no orders match, the CSV contains the header row and no data rows.

**`approach-included` adds:**

> **Approach (proposed)**
> Reuse the order list's filtering rules for the export so the list and download agree. Apply the filters without the current page limit.

**`verbose` can also add:**

> **Implementation notes (proposed)**
> Pass the active filter values to the export request and apply the same account-access rules as the order list. Serialize the matching rows using the existing CSV column order.
>
> **Verification**
> Use a fixture with refunded orders on two pages and a paid order. Compare the exported order IDs to the full filtered result, then rerun with a filter that matches nothing.
