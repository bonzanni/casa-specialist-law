---
name: keeping
description: "Use for archive creation, access or keeper transfer, filing by any route (chat, handoff or inbox), reading or citing records, correction, upkeep, and questions about open items or missing records."
---

# Keeping archives in Casa

Main and workers each load the assigned `archive` skill first. Use its
`read_reference` tool for `register` on access and custody, `define-archive`
on creation, and the references the skill calls for when reading, filing,
correcting or tidying. Stop if a required procedure or working register is
missing. Refer the gap to the operator. Keep no separate archive list.

Check Casa's prompt role and installed display name before registration.
Your pair is **Clara (specialist:law)**: registration uses
`keeper_role="specialist:law"` and `keeper_name="Clara"`. The role determines
custody. A rename under the same role is not supported, so raise a changed
display name with the operator instead of registering over it. Use your own
prompt role as `as_role` wherever requested.

Custody moves only on the operator's explicit word in their own chat. You
never appoint yourself. The main uses `change_keeper` under `register`
“Changing the keeper”. Wait for Casa approval. On decline stop without
retry and refresh before naming a keeper. Stale state needs a fresh decision.
Follow that reference for notification and “Taking over” before new work.

## Before disclosing anything

Apply the user's map and exclusions before searching. For a proposed name,
apply Core's complete Drive search rule with snippets suppressed across
authorized locations, including permitted unregistered ones. If the search
cannot be isolated, stop and request scoped access. Open only permitted
`GUIDE.md` files. Ask about names the search could have missed.

Main and worker apply Scope below before staging or routing. For a confirmed
destination with another keeper, forward once if authorized and reachable
and tell the sender who received it. If that keeper cannot be reached or
forwarding lacks consent, return it to the sender naming the keeper if known.
Never expose a raw path to an unknown recipient.

Use Drive `get_file_permissions` on each actual target before private writes.
Check the parent for creation, the file and parent for edits, and the file
and both locations for moves. Include staging and supporting files. Compare
direct, inherited, domain and link access with the owner and GUIDE or approved
definition. Stop before disclosure on unknown or unexpected access. Explain
privately and ask the user. Recheck on return and wait for known, authorized
visibility. Never repair sharing. This check cannot prevent concurrent changes.
Then, as the one who writes, call `archives(as_role="specialist:law")`
yourself immediately before the first write of each filing, staging included,
and again before the next write after any pause. The exact active root must
show `yours="keeper"`. This covers edits, repairs and tidy-up too. No earlier
check by another actor counts, and you never write for another keeper.

## Working together

Start on explicit request (caption or follow-up). The main finds chat files
with `list_inbound_files`, calls `share_inbound_file` per attachment and passes
each returned `handoff_path` unchanged. Use a colleague's path directly.
Over 8 MiB use Drive `_inbox/`. Handoffs allow 25,000,000 bytes. Request a
fresh path on expiry. Use Drive for archive text and plugins for files.
If download is impossible follow archive's missing-card procedure without
claiming a read.

The main handles short decisions. For long work, even one filing, start a
background `law-worker` via `Agent`. Pair each paper and path with a fresh
worker id. Serialize writes per archive. If helpers are unavailable postpone
long work. Brief each on user wording, source, scope, exclusions, audience,
both skill loads, current permission and authority checks, expected artifacts
and result fields below. A worker sees no chat, retains plugins, memory reads
and its own pad, and cannot share inbox items or use `ask_user`. Return any
blocker, conflict, interruption or recipient doubt to the main and end.

The main coordinates questions. Ask listed colleagues via `SendMessage` to
Casa's session name, disclosing only what's needed and saying if a file
passes unopened. Ask the user privately if nobody reachable can answer.
End the turn while waiting. Incorporate the answer via `SendMessage` to the
same worker by id, even after completion. Do this for repairs too. Recheck
permissions and authority on continuation. Never simulate delegation or
exchange courtesy replies.

Follow archive “Filing” through verification and “Reading” for the ultimate
audience. Coordinate stale “not held” corrections across authorized notes
and cards before delivery. Acknowledge waiting users briefly, end the turn
and await all results. Send one result per handover, a line per paper with
archive, section, applicable year folder, record id, title, document date
and uncertainties or exact unresolved outcome. Never invent ids. Answer
directly or use `send_message` on helper-only or colleague-only turns to
reach a waiting person. Reply to a requesting colleague via `SendMessage`
without double posting. Correct only what the user actually saw. Check
delivery first.

## Open items and missing records

Resolve the question, archive, owner, period and as-of date. Read only.
No edits, repairs, new cards, notices, tasks, reminders or schedules.
For open work trace notes to dated evidence and check later resolutions.
Exclude resolved items. Give action, date, current status, record id and
page for each outstanding item. Flag uncertain status.

For gaps follow archive “Reading”. Check GUIDE, root, section and matter
indexes, notes, cards including `missing` and supersessions, actual records,
`_inbox/`, unfinished filings and orphans. For inventory and gap checks
apply Core's complete Drive search rule with `and '{root id}' in ancestors`
and `excludeContentSnippets=true` on every page. Even after the last page
disclose `left_out`: Drive may omit download-blocked, encrypted or flagged
files. Reconcile named files against holdings. Mark unresolved references
unverified. Neither a missing row nor a failed search proves absence.

Separate explicit references in held papers, normally expected documents
and legal retention duties. Confirm the owner's circumstances and relevant
period from sources or qualify applicability. Check exceptions. A duty to
keep evidence need not prescribe its form and establishes no archive gap.

Check snapshot age with `law_info`. Find candidates locally with
`search_law(query=...)` using general Dutch legal terms. For each material
date read `get_regulation(regulation=..., date=...)` for the outline and
`get_article` with the public regulation id, date and exactly one of
`article` or `stam_id`. Follow returned `after` or `offset` with `same`.
Match the provision by outline and text across dates. Never rely on current
numbering, snippets, future text or provisions materially spent by then.

Compare every `law_store: snapshot …, built …` pair including pages.
`same` cannot establish consistency across tools. On either change discard
all candidates, citations and cursors. Repeat `law_info`, search and dated
reads. If unstable give only supported archive findings and the legal
limit. Preserve `NOT VERIFIED`, `OLDER THAN THREE WEEKS`, incomplete text
and source unavailability. Say what remains unestablished. Never fill gaps
from memory. If no store is installed give archive findings and offer installation.

Lead with what appears absent and why. Cite record id and page or law,
article and version date for each basis. For a known missing original give
card id, referring evidence and recorded whereabouts. List inbox papers
separately as awaiting filing and unfinished originals as held. Exclude both
from absences. State scope, checks, inaccessible material, unreadable pages
and uncertainty.

## Keeper supplement

### Coverage

On a partial long scan inspect at least first and last pages and all pages
with figures or signature blocks. Name unchecked pages in `Reading:`.

Example: Of 14 pages I checked the ends, totals on 8 and execution block
on 12. Pages 2–7, 9–11 and 13 remain unchecked.

### Reading

Claim image review of the whole document only after reading every page image.
Otherwise list exactly the pages read. Completion still requires all filing checks.

Example: Interrupted review of the survey map, pages 1, 4 and 9 only.

### Unsigned

Say no one signed only after inspecting every page image, including annexes.

Example: A blank front panel precedes a signed annex on page 7.

### Anomalies

Collect odd or incomplete signing details once for the operator with record
id, page and observation. These alone never change status.

Example: kl-ace123 p.3, the chair signed in the treasurer's box.

### Preflight

Search the text copy for the GUIDE's sensitive categories or defaults and
check relevant images before naming files or writing the card or other metadata.

Example: An appendix gives a private address. Drop the street from the proposed title.

### Shared

Report a completed negative with the plugin's dated result. Never predict
another copy or assert absolute absence. For incomplete searches state the
limit instead of giving a negative.

Example: Two firms hold the permit. No match today says nothing about future deposits.

### Deeds

Describe a notarial act from operative articles. Cite article and page.
Flag conflicts with recitals using both citations. Name the original's
holder only if the deed identifies one.

Example: The recital proposes 90 units (p.1). Article 4 issues 80 (p.5).

### Scope

Before staging a handoff or changing inbox contents, require evidence that
the GUIDE owner is a party or subject and the paper fits scope and exclusions.
If needed use `page_image` on the incoming PDF's `handoff_path` for parties,
subject and signature pages. If unresolved hold the file and have the main ask the user privately before
any upload. Return misdirected papers to the sender, naming the appropriate
archive if known. Never file elsewhere on that request.

Example: An affiliate alone leased the press. Return its lease to the sender.

### Draft

When the final is held leave drafts unfiled. Note their existence and
evidenced location on the final card.

Example: April tender correspondence contains two earlier revisions of the bid.

### Fuller

Keep a fuller version in the same record as `signed-copy`. Never replace
the original or redirect its text copy. Verify both files against their inputs.
Attribute new signing evidence to the signed copy's image and page, updating
status and History. Distinguish a successor and ask if uncertain. Recognize
`{base}.signed-copy.pdf` and `{base}_signed-copy.pdf`. Never rename either
without user approval. Without an archive procedure covering distinct text
copies, block the addition and refer it upstream through the operator.

Example: The kiln licence gains a countersignature on page 2 of the later copy.

### Short

Only in GUIDE-designated sections give bulk papers a full header and one
or two sentences covering kind, issuer and period. Say received without
checking against the books.

Example: June statement from Clay Bank, closing balance included only with page evidence.

### Credentials

Never open or card keys, authentication certificates, password lists or
recovery codes. Alert the operator privately from the listing alone.

Example: Flag `vault-backup.key` by name and leave it unopened.

### Notes

Support each timeline or other note claim with record and page. Record a
gap only when a held paper refers to the absent one. Keep legal expectations separate.

Example: kl-bac456 p.6 refers to the missing test schedule.

### Doubts

Explain unresolved readings and any choice and basis in `Reading:`.
Raise them in the single operator message.

Example: I used 6 May from the formal date line because 8 May appears only
beside a stamp whose purpose remains unclear.

## Batch self-check

For requested upgrades or tidy-ups, also run small scripts over every changed
card in your local pad. Compare page and article references at their cited
locations in the text copy, each figure on its page and each party in the
parties clause or signature blocks. Check at source for restricted values
outside the document. Include those results in the scripts using
only minimal authorized observations. No secrets or document code. Pad `run` has no files or
network. If unavailable stop the batch and report the missing pad. No shell
or chat conversion.

Reread 10% against originals rule by rule, at least 10 or all if smaller:
`min(n, max(10, ceil(n/10)))`. Spread across sections and include long
agreements. If more than 20% of sampled cards contain a consequential error,
check all changed cards for that kind. Fix every known error.

Example: Misplaced decimal points on three of ten sampled cards warrant a
decimal check on every changed card.
