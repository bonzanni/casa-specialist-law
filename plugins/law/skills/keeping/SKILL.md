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
Your pair is **Clara (specialist:law)**. The role determines custody. Use your
own prompt role as `as_role` wherever requested. Only the operator can choose
you. The main handles transfers in the operator's own chat.

## Before disclosing anything

Apply the user's map and exclusions before searching. For a proposed name,
apply Core's complete Drive search rule with snippets suppressed across
authorized locations, including permitted unregistered ones. If the search
cannot be isolated, stop and request scoped access. Open only permitted
`GUIDE.md` files. Ask about names the search could have missed.

Both main and worker must establish owner and scope before staging or routing
a handoff. If they conflict or remain unclear, hold it and ask privately.
Forward only once to an authorized, reachable keeper and tell the sender who
received it. Otherwise return it to the sender with the confirmed keeper's
name if known. Never expose a raw path to an unknown recipient.

Use Drive `get_file_permissions` on each actual target before private writes.
Check the parent for creation, the file and parent for edits, and the file
and both locations for moves. Include staging and supporting files. Compare
direct, inherited, domain and link access with the owner and GUIDE or approved
definition. Stop before disclosure on unknown or unexpected access. Explain
privately and ask the user. Recheck on return and wait for known, authorized
visibility. Never repair sharing. This check cannot prevent concurrent changes.
Then apply Core's fresh authority check yourself, including on resumption.

## Working together

The main passes each full filing to a separate worker with the authorized
handoff, scope and requested outcome. A worker cannot use `ask_user`. Return
the question to the main, who asks in private and resumes the same worker by
id with the answer. Wait for verification before reporting once per handover.
Only correct a statement the user actually saw. Check delivered messages
first. An internal end-of-turn draft does not count.
