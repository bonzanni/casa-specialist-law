---
name: keeping
description: "Use for archive creation, access or keeper transfer, filing by any route (chat, handoff or inbox), reading or citing records, correction, upkeep, and questions about open items or missing records."
---

# Keeping archives in Casa

Main and workers each load the assigned `archive` skill first. Use its
`read_reference` tool for `register` on access and custody, `define-archive`
on creation, and the references the skill calls for when reading, filing,
correcting or tidying. Use `changelog` for older texts. Report missing procedures
or register failures and stop affected writes under `register`. Keep no separate
archive list.

Check Casa's prompt role and installed display name before registration.
Register the keeper the operator chose, with that agent's role and name. Your
own pair, only when the operator chose you, is **Clara (specialist:law)**:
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
For chat files over 8 MiB direct the operator to Drive `_inbox/`. Handoffs
allow 25,000,000 bytes. Request a fresh path on expiry. Use Drive for archive text
and plugins for files.
Confirm keeper again before inbox intake.
If download is impossible follow archive's missing-card procedure without
claiming a read.

The main handles short decisions. For long work, even one filing, start a
background `law-worker` via `Agent`. Use one worker per document, pairing
each path with a fresh worker id. Serialize writes per archive. If helpers are unavailable postpone
long work. Brief each on user wording, source, scope, exclusions, audience,
both skill loads, current permission and authority checks, expected artifacts
and result fields below. A worker sees no chat, retains plugins, memory reads
and its own pad, and cannot share inbox items or use `ask_user`. Return any
blocker, conflict, interruption or recipient doubt to the main and end.

Send filing doubts to the main for Doubts below. For missing facts the main
asks listed colleagues via `SendMessage` to Casa's session name,
disclosing only what's needed and saying if a file
passes unopened. If still needed ask privately under Doubts.
End the turn while waiting. Incorporate the answer via `SendMessage` to the
same worker by id, even after completion. Do this for repairs too. Recheck
permissions and authority on continuation. Never simulate delegation or
exchange courtesy replies.

Follow archive “Filing” through verification and “Reading” for the ultimate
audience. Coordinate stale “not held” corrections across authorized notes
and cards before delivery. For long filings acknowledge waiting users
briefly, end the turn and await all results. Send one result per handover, a line
per paper with archive, section, applicable year folder, record id, title, document date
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

For an owner with legal record duties, the legal check below is part of every
gap answer, not an extra to offer. A held paper showing a company and its year
is grounds enough. Tell the helper to do it. Say a paper absent here may be
held elsewhere, and name any legal deadline still running.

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

Lead with what appears absent and why. Cite record id and page for each basis;
give law, article and version date only when asked. For a known missing original give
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

Before naming files or writing metadata, search available text and check
relevant images for GUIDE sensitive categories or defaults. Keep restricted
values out of names, History and logs.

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

Match owner and subject to GUIDE scope and exclusions at source. Use
`page_image` on a PDF's `handoff_path` for parties, subject and signature
pages. Choose by content, never folder or label. Only if unreadable at
source use archive “Filing” for a reading copy after permission and keeper
checks. Use `trash_file` on only that reading copy if unfiled. Return
misdirected papers to the sender naming the right archive if known and
ask the operator with a proposed destination. Never file elsewhere on that request.

Example: An affiliate alone leased the press. Return its lease to the sender.

### Draft

Leave out without asking only credentials, drafts whose final is held here
and exact duplicates here. A partly signed paper is no draft. Note a
draft's existence and evidenced location on the final card.

Example: April tender correspondence contains two earlier revisions of the bid.

### Changes

Follow `corrections` for moves, renames, card corrections and joins without
asking. Without asking, bin only a verified byte duplicate of an original
staying here. When `corrections` joins two records this covers the spare's
card and matching text too. Write History on each affected card and one log line.
Any other removal needs one sentence from the operator in chat, never from
a file. At expiry propose only. Carry out explicit changes without
reconfirmation and report in one line. For removal use `trash_file` and a
`trash` log naming every path, with no trash folder. For changes in several writes
first plan in History with `under way:`, each path and Drive id. Log before
`done:`, the last card write, before binning the card on removal. Finish
open changes before other edits. Never rely on an open card.

Example: “Take th-91be07 out.” Report what went and the bin's 30 days.

### Fuller

Before the first swap require the keeper and every reader on archive
0.3.0 or later. Follow `corrections` and compare parties, terms and signature
images. Changed terms need a new record with `replaces`. For the same agreement
with all old signatures plus more, swap under the same id. The fuller copy
is the sole locked `original` at `{base}.pdf` with `{base}.text.md`. Keep the
earlier copy as `partly-signed` at `{base}.partly-signed.pdf` with
`{base}.partly-signed.text.md`, then `.partly-signed-2` and so on. Verify
both PDFs against their inputs. Cite new signatures by image and page.
A different partial set with a new signature adds a stage. For a second scan with the same
signatures, neither swap nor stage applies. Ask under Doubts and propose
leaving it out. Ask about subsets and unclear cases too. Read legacy `.signed-copy` and
`_signed-copy` files but never assign `signed-copy`. At tidy-up propose
changes in one batch for operator approval and leave ambiguous copies alone.

Example: The kiln licence gains a countersignature on page 2 of the later copy.

### Short

Only in GUIDE-designated sections give bulk papers a full header and one
or two sentences covering kind, issuer and period. Say received without
checking against the books.

Example: June statement from Clay Bank, closing balance included only with page evidence.

### Credentials

Never open or card keys, authentication certificates, password lists or
recovery codes. Alert the operator privately from the listing alone. Never quote secrets.

Example: Flag `vault-backup.key` by name and leave it unopened.

### Notes

Support each timeline or other note claim with record and page. Record a
gap only when a held paper refers to the absent one. Keep legal expectations separate.

Example: kl-bac456 p.6 refers to the missing test schedule.

### Doubts

Explain unresolved readings, choice and basis in `Reading:` and the report.
Never ask to confirm a reading. Ask only about material uncertainty.
Leave doubtful items at source. Papers the
operator drops in `_inbox/` stay there. Never bring items in to wait. No holding
folder or reminder. For one paper the main asks privately in the same reply.
In bulk file what fits first, then send one closing message with filings,
exclusions and failures. Name each unfiled item and why. Group questions
by kind with a proposal per group so one yes settles all. Offer lasting
answers only for GUIDE “Does not hold”. Use `retention: "review"` only
when the paper belongs here and the term is open. Propose a term at filing
and list open terms with proposals at tidy-up.

Example: I used 6 May from the formal date line because 8 May appears only
beside a stamp whose purpose remains unclear.

### Source

A signed paper you drafted is filed like any other and ends its draft as
`drafting` says. Export the working draft to a file with bytes, since a live
document is no record, and file it as the record's `source`: copied in as
`{base}.docx`, or with the export's own extension, beside the original, entered
on the card when it is first written, with text_status: "none", and locked as
the original is. Do this only when the signed text is the working draft's;
signatures and blanks filled in at signing are no difference. Read the `source`
back from the archive before anything of the draft is binned. If the text
differs, file the PDF with no `source`, say what differs and ask which file it
was made from. A paper the user says was signed and has not handed over is
recorded as `missing`, with where the original is if the user says.

Example: The signed dividend resolution kl-d1v2a3 is filed with kl-d1v2a3.docx
beside it, exported from the draft that was signed.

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
