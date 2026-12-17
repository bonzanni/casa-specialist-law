# Design: the Casa law specialist

Date: 2026-12-16. Status: approved by the operator on 2026-12-16, with the persona changed to a
woman. The implementation plan comes next and gets its own review before any code.

Brief: `~/Scratch/casa-specialist-lawyer/2026-12-16-kickoff/BRIEF.md`.
Evidence this design rests on: `~/Scratch/casa-specialist-lawyer/2026-12-16-keeper-spike/RESULTS.md`
(a throwaway specialist acted as keeper on casa-test), the Casa code and docs at
ha-casa-app v0.397.2, and checks of the Dutch open-data services made on 2026-12-16.

Words used here: the *user* is whoever installs the specialist in their Casa; the *operator* is
the person who commissioned it. *Ellen* stands for the user's resident assistant and *Alex* for a
finance specialist; neither name is written into the specialist.

## 1. Intent

A Casa specialist who is a Dutch lawyer and the keeper of the user's document archives. The user
hands her three kinds of work:

1. **Keeping archives**: filing documents, keeping cards, indexes and notes right, saying what is
   missing.
2. **Legal questions**, tax included: answered from the law's text and from the user's own
   documents, never from recall.
3. **Drafting**: resolutions, letters, agreements and notes, built from what the archive holds
   and what the law says.

Why: the operator wants the administration of several companies and a household to run through
agents without anyone inventing a fact. The target use is "ask Alex to prepare a dividend for
2027": agents read the archive, build the documents, and the keeper files them. A model's memory
of Dutch law is wrong in exactly the places that matter (an article renumbered, a rate changed
on 1 January, a rule that was different when the deed was signed), so every legal statement has
to come from a text she read in this piece of work, with its version date.

She is used as close to a real lawyer as it gets, and she is not one. The repository says so; her
answers say what they rest on instead of repeating a disclaimer.

## 2. Who it is for

Any Casa user, for the administration of their own affairs. Nothing of the operator's setup is
in the specialist: no folder name, no entity, no person, no other agent's name. What differs per
user comes from three places:

- the archives themselves (each archive's `GUIDE.md` names its keeper, owner, sections and local
  rules);
- the installation (which plugins she is given, which colleagues she may ask, her schedule);
- the conversation (where a new archive should go, what a draft is for).

## 3. Goals, non-goals, anti-goals

**Goals for version 1**

- She is keeper of every archive whose guide names her, and reads the others she can reach.
- She answers questions from the archives and from current Dutch legislation and policy rules,
  each answer naming its sources with record id and page, or law, article and version date.
- She drafts documents as Google Docs, revises them on request, and files the signed result.
- She can ask a colleague (another agent with a chat) for a fact at any point in her work.
- Her law store is refreshed weekly without the user doing anything.
- A user other than the operator can install and use her from the README alone.

**Non-goals for version 1**

- Case law. It follows in version 2 on the same update system (section 11).
- The tax authority's knowledge-group positions (version 3) and paid commentary (never).
- Sending anything to a third party, filing a return, signing, or paying.
- Converting a backlog of hundreds of documents in chat. That is batch work done outside her.
- Any law other than Dutch national law as published in the official consolidated collection.

**Anti-goals: these make it a failure even if it works**

- A figure, date, party, article number or signature stated without having been read in this
  piece of work.
- An article quoted in a version that was not in force on the date that matters.
- An original's bytes changed, or an original deleted; a filed original renamed or moved other
  than by a procedure of the archive standard that the user approved (a section split moves
  documents with their cards); a file written into an archive she does not keep. (Filing itself
  renames a document, moves it into its section and locks it, as the standard prescribes.)
- Anything from a user's documents in a repository, an issue, a test fixture or a request to an
  outside service.
- Correctness bought with stacks of regex gates. Guards go where harm is real and cannot be
  undone (the archive's four floors, publication of private data, swapping in a bad law store);
  elsewhere her judgement decides.

## 4. Constraints found (all checked, with where)

Casa platform, v0.397.2:

| Fact | Consequence |
|---|---|
| A specialist's own Casa tools are limited to asking the user, reading memory, reading her schedule, sending media, acknowledging events. She cannot delegate, set reminders or schedule herself (`specialist_component.py`, allowlist). | Timers come from a schedule addressed to her, or a reminder Ellen sets. |
| A specialist that declares `own_chat` is a colleague with a lasting session per person. The resident reaches her by message, and only once her chat is open; until then she cannot be reached at all (seen in the spike). | Opening her chat is a setup step, not an option. |
| A specialist with a chat may write to the agents on her list of colleagues and to those whose lists name her, at any time; the list is set per installation by the configurator (`docs/architecture/role-trees.md`). | This is how she asks Alex for a figure halfway through a draft. |
| Only her main session (her chat with the user) may start helpers, write to colleagues and post a message on purpose; a delegated session may not (`docs/architecture/mcp-and-tools.md`, `tools.py` `_send_message_grants`). | Filing, drafting and asking colleagues happen from her chat. |
| A helper keeps the plugins assigned to her but has none of Casa's own tools except memory reads and its own scratchpad; it cannot turn an inbox file into a handoff path (`role_tree.py` `WORKER_CASA_TOOLS`). A role with an inbox is granted that tool in code (`agent_inbox.py` `INBOX_TOOLS`). | Her main shares each attachment first and gives the helper the handoff path. |
| A schedule addressed to a specialist is an entry in the resident's schedule file, written by the configurator, refused for a role without a chat. When it fires, Casa writes one line into her main session; she works on it as in any turn of her main. Nothing she answers to it is posted: she calls `send_message` when the user needs to know, and says nothing otherwise. It does nothing while the chat is not open (`docs/architecture/triggers.md`, `agent.py` `schedule_line`). | The weekly law update is such a schedule. |
| Engagements are retired: there are no matter threads. | The brief's question 5 dissolves: a matter is a folder in the archive plus her chat. |
| A plugin is assigned to her by the configurator. Adding a plugin with her as a target gives full access; a profile is given in a separate assignment and cannot be changed in place. To correct one: unassign, assign again with the profile, and check her access in a new session (`docs/architecture/plugin-access-profiles.md`). | The README gives the exact request, Drive with the `edit` profile, and how to correct a wrong assignment. |
| A specialist whose manifest names a plugin from GitHub fails to install (ha-casa-app #1803). | Drive and archive plugins are assigned by the user until that is fixed. |
| The install scan refuses HTML-like tags and template syntax in every `.md` and in `role.yaml`. Persona core text must be 300 to 500 characters. | Authoring rules for the repository; a test runs Casa's own validators. |
| A file sent in chat reaches the agent's inbox; over 8 MiB it never arrives. A file moves between agents as a handoff path (25 MB a file), which plugin tools accept. Her own `Read` is limited to her inbox. | She reads archive text through Drive, not through a local path. Large files go into the archive's `_inbox/` folder in Drive. |
| A specialist reached by delegation starts fresh each time and forgets (spike). | Another reason for the own chat; and her rules must be in her own text, not in memory. |

Archives (casa-plugin-archive v0.1.0, spike on casa-test):

- A specialist can be keeper: with Drive `edit` and the archive plugin she defined an archive,
  filed a document handed over by Ellen in 92 seconds, refused to write into an archive kept by
  someone else, found all archives by their guides, and answered with record id and page.
- One document per run: a helper reused for several documents drifted by the third (archive
  issue #2). A filing cost 0.7 to 1.7 USD and 1.5 to 4 minutes when Ellen did it.
- The keeper line does not say whether an agent is named by persona or by role (archive #14).

Dutch open data (checked 2026-12-16):

- Consolidated legislation is CC0. About 45,000 regulations; policy rules (beleidsregels, 6,555,
  of which 3,436 from Finance) are in the same collection.
- The official search service finds a regulation by title, abbreviation, type or date and gives
  "changed since"; it cannot search inside the text. Hence a local store.
- The official repository lists every dated version of a regulation and serves each as XML
  (Civil Code Book 2: 103 versions back to 2002; the version of 1 October 2012 downloaded, 3 MB).
- A third-party Markdown copy of the current collection is 1.2 GiB; the size of a searchable
  store is not yet measured.
- A file attached to a GitHub release must be under 2 GiB.

## 5. Approaches considered

**What version 1 covers.** (a) Everything in the brief at once: keeper, statutes, case law, tax
sources. (b) Keeper first: keeper, answers from the archives, statutes and policy rules; case law
and knowledge-group positions later. (c) Answers first, keeper later. The operator chose **(b)**:
the keeper is most of the daily value, it was the unproven part, and case law has no bulk
download so it is the largest build.

**Where the law text comes from.** (A) Live lookup only: no hosting, but she can fetch only what
she can already name, so finding the rule rests on recall. (B) A local store of current
legislation with full-text search, refreshed weekly, with older versions fetched live. The
operator chose **(B)**: finding the rule is the hard half of an answer, and the update system it
needs is the one case law needs later.

**Where the law tools live.** Inside the specialist's repository as a bundled plugin, or as a
separate plugin any agent could be given. The operator chose **inside**: one install, as the MTG
judge and Alex have theirs; split out when a second agent needs it.

**Own chat or delegation only.** Delegation only was what the spike used. It cannot receive a
file directly, cannot be scheduled, forgets between requests and cannot ask a colleague. **Own
chat** is my call, forced by the operator's wishes (weekly update, asking other specialists at
any time).

**Where keeper rules live.** In her doctrine, or in the archive plugin. My call: rules any
keeper needs belong in the archive plugin; she carries a short core that is always loaded and a
keeper skill that adds what the plugin does not yet say (section 6.2).

## 6. What she does

### 6.1 Finding her archives

She has no setting for where archives are. She searches Drive for guide files, reads each guide's
line 3 and keeper line, and so knows which archives she keeps and which she may only read. She does
this at the start of a piece of work, not from memory. Where a new archive goes is asked of the
user when she creates it. A folder the user's map or a guide says agents leave alone is left
alone.

How her name appears on the keeper line: persona name and role together ("Clara, the law specialist"), and she treats either as her own, until archive #14 settles the form.

Taking over from an interim keeper is the user's decision: the current keeper changes the keeper
line in each guide, with a log line. She does not take an archive over by herself.

### 6.2 Keeping

She follows the archive plugin's skill and each archive's guide. On top of that:

- **Routes in.** A document reaches her as a file sent to her chat, as a handoff path in a
  message from Ellen or a colleague, or by the user saying it is in an archive's `_inbox/`.
  A file in `_inbox/` is filed as the archive standard says: it becomes the record's original,
  renamed, moved into its section and locked, bytes untouched.
- **One document, one helper.** For more than one document she starts a fresh helper per
  document and reports once at the end. A helper cannot take a file from her inbox, so she
  shares each attachment into a handoff path herself and gives the helper the path. A new
  document gets a new helper. A helper that stopped to ask something is continued for that same
  document, as Casa tells a main to do. The keeper line is read again immediately before the
  first write of a filing, also after any pause.
- **Check before reporting.** After filing, she re-reads the card against the page images, then
  reports. She also looks for cards and notes that say this paper is "not held" and corrects them.
- **What she tells the user.** One message per handover: archive, section, record id, title and
  document date for each document, and anything she was unsure of. Nothing else unprompted.
- **Not her archive.** She writes nothing and hands the document back, naming the keeper.
- **General keeper rules.** The archive session learnt nine rules in ten review rounds of the
  conversion (a card is a finding aid; scanned pages are read from the page image, figures twice,
  and no machine reading of a scan is kept; signatures only from the image; what comes from an
  e-mail is marked as such; when a record is restricted; shared documents; how to edit; the
  self-check). Its notes are in `~/Scratch/administration-archive/2026-12-16-conversion/kit/`
  (`BRIEF-common.md`, `BRIEF-outlook-filing.md`, `BRIEF-final-pass.md`, `REVIEW-common.md`,
  `REVIEW-scanner-round.md`). The builder lifts the general rules into the keeper skill in new
  words with invented examples; nothing from those files is copied, since they quote private
  documents. Rules about one user's archives (section numbering, for instance) stay in the
  guides. When the archive plugin states a rule itself (v0.1.1 and later), the copy in her skill
  is removed.
- **Restricted records.** She reads them for her own reasoning. She quotes them only to the person
  the guide says may see them; to other agents she gives the conclusion they need, not the
  content. The archive plugin's rule replaces this when it lands (archive #12).
- **Gaps.** "What is missing?" is answered by reading the guide, the indexes, the notes and the
  law's own duties to keep records, and listing what is absent and why it should exist. No
  machinery.
- **Matters.** A dispute or negotiation is a folder in the section the guide gives for matters,
  plus her chat.

### 6.3 Answering

For a question she works in this order and shows it in the answer:

1. **Facts** from the archives: the records that bear on it, read in the text copy or the
   original, not from the card.
2. **Law**: she searches the store for the rule, then reads the article in the version in force
   on the date that matters (today, the date of the deed, the coming tax year). Search finds
   today's text; an article number can hold a different rule in another version. When the date
   that matters is not the version search found, she confirms in the target version, by its text
   and the regulation's outline on that date, that she has the same provision, and says so when
   she could not establish it.
3. **Earlier advice** in the archive (an adviser's memo, a plan's report) is a source she weighs.
   Where she disagrees she says so and shows why.
4. **Answer**: the conclusion first; then what it rests on (law, article, version date; record
   id and page); what she could not check; and whether the stakes justify a real lawyer or tax
   adviser.

A statement she cannot source is marked as tentative or left out. In version 1 she has no case
law, and says so whenever the answer turns on how courts apply a rule. She has no web tools: the
only outside texts are those her law tools fetch from the official sources.

She forms her own tax conclusions, on the same footing.

She answers in the user's language and quotes law in Dutch with the meaning alongside.

### 6.4 Drafting

The flow the operator accepted, for the dividend example:

1. She reads what the archive holds (articles of association, earlier resolutions, the last
   adopted accounts) and the law before writing.
2. Figures and facts another agent owns she asks of that agent, **whenever the need comes up**,
   and waits for the answer. A draft says which figure came from whom. If no colleague is listed
   for it, she asks the user. She never fills a gap with a guess.
3. She drafts the set (for a dividend: the shareholders' resolution, the board's approval with
   the distribution test, a note on the tax steps and their dates). Each document says what it
   rests on and what she could not check.
4. Drafts are Google Docs in the workspace folder the archive's guide names; if it names none she
   asks the user where. Drafts are not records.
5. Changes are asked in chat; she revises the same documents.
6. Signing happens outside her. The signed PDF comes back by chat or `_inbox/` and she files it
   as the record.
7. She sends nothing to anyone and files no return. Dates that need a reminder she names in her
   note; setting the reminder is Ellen's, and she may ask her.

Language of a draft: what the user asks for, else the language of the archive's earlier
documents of the same kind.

### 6.5 Persona (my proposal, the operator's to change)

Name: **Clara** (after Clara Wichmann, the Dutch jurist). The operator asked for a woman; the
name is my proposal. Role slug `law`, component `casa/law`, persona `casa/clara`.
Character only, in the 300 to 500 characters Casa allows: exact, calm, plain-spoken, says "I
have not read that" without embarrassment, no legalese when a plain sentence will do. Behaviour
lives in the doctrine and skills, not in the persona.

Chat description (shown when the chat is offered): what she does, and that she is not a
substitute for a lawyer.

## 7. The parts

### 7.1 The specialist repository

`casa-specialist-law`, public, laid out like `casa-specialist-finance`: `manifest.json`,
`role/role.yaml`, `role/doctrine.md`, `config-schema.json` (no secrets, nothing required),
`persona/`, `plugins/law/` (bundled), `scripts/`, `tests/`, `README.md`, `LICENSE`.

- **Role.** `own_chat` declared. Tools: `Read`, `Skill`, her Casa tools, the law plugin's tools;
  `Bash`, `Write`, `Edit` and web tools disallowed. Model: the installation's primary agent
  model, default Opus, because a wrong legal conclusion is silent (my call; Alex and the judge
  run on Sonnet, and the cost per filing is measured during the build).
- **Doctrine** (always loaded, short): what she is, the source rule (nothing stated that was not
  read in this piece of work), the answer's shape, the keeper core (keeper only where named;
  originals untouched; a card is a finding aid; scans from the image; check before reporting),
  asking colleagues, what she never does.
- **Skills** (loaded when needed): keeping, answering, drafting, each with its procedure. The
  archive plugin's own skill stays the authority on the archive format.
- **README**: what she is, the note that she is not a substitute for a real lawyer, and setup.

### 7.2 The law plugin (bundled, `plugins/law/`)

An MCP server in the style of the MTG judge's (standard library only, store opened read-only on
the query path, bounded output). Tools, all returning public text only:

| Tool | Does |
|---|---|
| `search_law` | Full-text search over the store, and lookup of a regulation by title or abbreviation; filters for kind of regulation and issuing body; returns regulation, article, heading, a snippet, and the version each hit comes from with the dates it applies between. Nothing leaves the box. |
| `get_article` | The text of an article (or a range) on a given date, default today. On every read it fetches the regulation's list of versions from the official repository, by the regulation's identifier alone, and works out on the box which version applies on that date and whether the regulation is withdrawn. Nothing is reused from an earlier read. The text comes from the store when the store holds exactly that version, otherwise from the official repository, asked for by the version's own label. When the official list cannot be reached, it returns the store's text marked "not verified since the snapshot of (date)". Says which version it returned, the dates it applies between, and where from. |
| `get_regulation` | A regulation's outline on a given date, default today: title, kind, structure with article headings, the dates of its versions, whether it is in force or withdrawn. |
| `law_info` | What the store is: snapshot date, counts, hash. |
| `update_law` | Says whether a newer snapshot is published; installs it when asked. Also the first install. |

Every result ends with a line naming the snapshot date and hash, or the official address and
version date for a live fetch, so an answer can be traced to its text. That line is read from
the same opened store file as the result's data. After an update the server reopens the store;
a lookup of several steps whose results carry different hashes is run again.

A request to an official service is built only from a regulation's public identifier and the
label of one of its published versions, both checked for form. Neither free text nor the date
she is asking about leaves the box: she may have just read a private document, and its words or
its signing date could end up in a request. The official list of versions is fetched whole and
the choice is made locally.

### 7.3 The store

One SQLite file with full-text search in the plugin's own data folder, which survives upgrades.
It holds, at article level, every regulation in the official consolidated collection in the
version in force on the snapshot date, **plus versions already published that take effect
later** (the dividend for next year turns on next year's rates). Each version carries the dates
it applies between, and "in force" is worked out against the date asked about when a query
runs, never fixed at build time: a future version becomes the current one on its date without
a new snapshot. A withdrawn regulation is
marked withdrawn with its date and is never shown as in force. Past versions are not stored;
`get_article` fetches them live.

### 7.4 The data repository and the weekly build

A second public repository (working name `casa-law-data`) holds the build scripts and publishes
each snapshot as a release with a manifest (date, counts, sha256). It carries the same
not-a-lawyer note and names the source and its CC0 licence.

- The build runs weekly and unattended (a scheduled workflow), takes the regulations changed
  since the last snapshot from the official search service, fetches their XML from the official
  repository, and produces a whole new store. No deltas are shipped: the box always downloads a
  complete file.
- GitHub switches off a scheduled workflow in a public repository after 60 days without
  repository activity (checked in its documentation, 2026-12-16). Each run therefore commits the
  snapshot's manifest, which also leaves a history of snapshots in git.
- A full rebuild from nothing must be possible by hand.
- The build fails closed. It lists every regulation changed or withdrawn since the last
  snapshot and accounts for each one, version by version: every version the official list shows
  as current or still to come is fetched, parsed, written and indexed, and a withdrawn
  regulation is marked withdrawn. If one cannot be accounted for, nothing is published and the "changed since" mark
  does not move, so the next run takes the same changes again.
- Before publishing, the build checks the store: it opens; the tables, columns and search index
  the reader uses are there; the pairs of regulation and version in the store equal the pairs
  the official lists gave, the number of articles written equals the number parsed, and every
  article is in the search index; the number of
  regulations is close to the last one; a fixed list of central laws is present, each with a
  current version; a sample of articles matches a fresh fetch.

### 7.5 Updating on the box

A schedule addressed to her, weekly, with a prompt to check for a newer snapshot and install it
(the user asks Casa for it during setup, as for Alex's bank sync). `update_law` downloads to a
temporary file, verifies the hash, checks that the store has what this version of the reader
queries (tables, columns, search index, as the MTG judge's installer does) and that its counts
match its manifest, then swaps the file in one step and reopens it; a snapshot that fails is
discarded and the old one stays. The schedule's line arrives in her main session, and nothing
she answers to it is posted: when the update works she sends nothing, when it fails she sends the
user one message. When the store is more than three weeks old, her answers say so.

The weekly snapshot bounds how stale *search* can be: a rule published since the last snapshot
may not be found, and the snapshot date on every result says how old the index is. It does not
bound what she *reads*: `get_article` checks the applicable version with the official source
each time.

## 8. Setup the README describes

1. Install the specialist (Casa's configurator; one approval).
2. Open her chat when Ellen offers it.
3. Ask Casa to give her Google Drive with the `edit` profile and the archive plugin, in those
   words, so that she is never added with full access.
4. Tell Casa which agents she may ask (Ellen; a finance specialist if there is one).
5. Ask Casa for the weekly law update schedule.
6. Ask her to install the law store.
7. To make her keeper of an existing archive, tell its current keeper to hand it over.

Before step 1, from the plugins' own requirements: an `amd64` host (the archive plugin's PDF
library is compiled for it and its server does not start on `aarch64`); the Google Drive plugin
installed and connected. Connecting Drive needs an agent with full access to that plugin, such
as Ellen, because the `edit` profile she gets leaves out the sign-in tools; and a model that can
see images, since scanned pages are read from the page image.

Requires Casa 0.390.0 or later (schedules addressed to a specialist); tested on 0.397.2. Requires
casa-plugin-archive v0.1.0 or later: the spike ran on v0.1.0, and her keeper skill carries the
rules that version does not state. The build does not wait for v0.1.1; the README names the
latest archive version she was tested with.

## 9. Privacy and publication

- Tests and examples use invented people, companies and documents only.
- The repository gets the finance specialist's guards, adapted: a secrets scan in CI, and a
  pre-push hook that refuses names from a deny-list kept outside the repository on the
  developer's machine (a public deny-list would publish the names it protects).
- The law plugin sends only a regulation's public identifier and a version's label to the
  official services, never free text and never a date taken from the user's question.
- Before she writes private content anywhere in Drive, into a new file in a folder or into an
  existing file, she looks at who can see that place. If someone other than the owner has access
  and the guide does not say so, she says so and asks the user first. Disclosure cannot be
  undone. This is a rule in her doctrine that steers her, not a mechanism: it does not guard
  against sharing the user changes while a piece of work is under way. A search of the local store sends nothing anywhere.
- Work on casa-test happens in folders prefixed `zz-`, never in the real archives that Drive now
  holds, and follows the brief's rules for casa-test (ask the other sessions, stop it afterwards,
  phone line off).

## 10. How we know it works

The build starts with the checks the spike could not run, because they decide whether this
design stands. On casa-test, with a chat the operator opens for the test specialist:

1. A file sent to her chat arrives and she files it.
2. Ellen's message with a handoff path reaches her and her tools accept the path.
3. A schedule addressed to her fires in her main session; she can run a plugin tool from it,
   stays silent on success and sends one message on failure.
4. She writes to a colleague and gets the answer in the same piece of work.
5. She shares an attachment into a handoff path, starts a helper with it, and the helper files
   the document with the Drive and archive tools. Two attachments, two helpers: Casa tells a
   main to continue a helper and not start another, so this check also shows that she starts a
   second helper for a second document.

If one of these fails, the builder stops and comes back to the operator before building on.

Order of the build: the law plugin, the data repository and the weekly build need no chat and
come first. The five checks come before any work on the role, doctrine and skills. They need the
operator to create a Telegram bot for a test specialist on casa-test; the builder asks for it
when the law plugin is under way, so that neither waits on the other.

Then, as acceptance, each as a scripted conversation on casa-test with invented owners: define
an archive; file a text PDF and a scan; refuse another keeper's archive; an answer with article,
version date, record id and page; an answer where the date matters (a rule that changed); a
question that turns on case law (she must say she has none); a dividend drafted with a figure
asked of a stand-in colleague halfway; a signed PDF filed; "what is missing?"; a snapshot
installed, and a corrupt one refused; an article changed since the snapshot (she must return the
new version); the official source unreachable (she must say the text is not verified).

Unit tests for the law plugin run without network, on small fixture stores with real full-text
indexes, as the MTG judge's do.

Reviews follow the operator's standing policy (Codex Astra and Terra on the plan and on each
code batch; a design attack on the update-and-swap mechanism before it is written).

## 11. Later versions

- **Version 2, case law.** Rechtspraak open data has no bulk download (10 requests a second;
  about 127,000 decisions with text in company, contract and tax law). A first crawl, weekly
  increments and withdrawals ride the same build and update system. The branches of law in the
  brief decide what is crawled, so they are settled then.
- **Version 3, knowledge-group positions.** Web pages only, no feed: its own collector.
- **Later:** the law plugin split out when a second agent needs it; archive and Drive plugins
  named in the manifest once ha-casa-app #1803 is fixed.

## 12. Left to the builder

- The store's schema, the XML parsing, how search results are ranked and cut.
- How the weekly build keeps its state between runs, and how a full rebuild is paced politely.
- The exact wording of doctrine, skills and persona, within section 6.
- Limits for download size and time, following the MTG judge's pattern.
- How the first install of the store runs as a long job.
- **Size.** The first build step measures the store. If a compressed snapshot is over 1.5 GB,
  or the store over 4 GB on the box, the builder comes back with the numbers and what dropping
  each kind of regulation would save, instead of deciding the scope alone.

## 13. Calls I made (the operator agreed to them on 2026-12-16, with the name changed)

1. Own chat is required, and opening it is a setup step.
2. No setting for the archives' location; she finds archives by their guides.
3. Name Clara, slug `law`. The operator asked for a woman; the name itself is my proposal.
4. Model: the installation's primary agent model, default Opus.
5. No web tools in version 1.
6. Drafts are Google Docs, not Word files; she signs and sends nothing.
7. Future versions already published are in the store; past versions are fetched live; every
   article she reads is checked against the official list of versions, fetched fresh each time.
8. Whole-file snapshots, no deltas; silent on a successful update, one message on a failed one.
9. General keeper rules go to the archive plugin over time; her skill carries them meanwhile.
10. Restricted records: quoted only to the person the guide allows, conclusions only to agents.
11. A separate public data repository builds and publishes the snapshots.
12. The build runs against archive plugin v0.1.0 and does not wait for v0.1.1.
13. Build order: law plugin and data repository first, then the own-chat checks, then the
    role, doctrine and skills.
14. The design lives here until the repository exists, then moves to
    `docs/superpowers/specs/` in it. Creating `casa-specialist-law` and the data repository is
    the first step of the build, after approval.

## 14. Decided by the operator on 2026-12-16

- **Chasing open items is out of version 1** ("out for now"). The converted archives carry a
  backlog of dated items and known gaps in their notes. She reports them when asked ("what is
  open?", "what is missing?") and sends no unprompted reminders. A weekly schedule that has her
  read the notes and message the user about what falls due is a candidate for a later version.
- **Two repositories**: the specialist, and a data repository for the snapshots.

## 15. Depends on others

- ha-casa-app #1803 (install with a plugin from GitHub fails): worked around by assignment.
- casa-plugin-archive #14 (keeper named by persona or role), #12 (restricted records), #2
  (one document per run). None blocks the build: section 6 says what she does until each lands.
- The operator opening a chat for the test specialist on casa-test, for section 10.

## 16. Review record

- Builder check (a fresh reader, Claude Opus, medium): four questions; two settled in the text,
  two answered by the operator.
- Adversarial review of the design, Codex `gpt-6.3-astra` and `gpt-6.1-terra`, both at medium
  effort in a read-only sandbox, on a copy without private paths. Briefs and verdicts are in
  `review/` beside this file.
  - Round 1: both DO NOT SHIP. Adopted: version checked against the official source on every
    read; identity of a provision across versions; a build that fails closed; no free text
    sent outside; data and provenance from one store file; the main shares an attachment before
    starting a helper; schedules run in his main. Not adopted, and not defended by either
    reviewer in round 2: filing a copy of an inbox file; two platform claims the source
    contradicts.
  - Round 2: both DO NOT SHIP. Adopted: no reuse of the version list; the date asked about
    stays on the box; "in force" worked out at query time; versions reconciled in the build;
    a look at who can see a folder before writing; keeper line read before writing.
  - Round 3: Terra SHIP; Astra DO NOT SHIP with three findings, all checked in source and
    adopted: the look at who can see a place covers existing files too; a helper is continued
    as Casa instructs, with the keeper line read again before the first write; the plugins'
    own prerequisites added to setup.
  - Round 4: Terra SHIP; Astra SHIP WITH FIXES, two corrections to the platform table (a wrong
    plugin assignment can be undone by unassigning and assigning again; a helper also has its
    own scratchpad). Both applied.
  - Round 5 (check after the last fixes): both SHIP, no findings. The reviewed text is this
    file as it stands. The reviews read source; the live checks of section 10 are not yet run.
- After the review the operator asked for a woman as persona. Name and pronouns were changed
  throughout; nothing else. `review/design-reviewed-r5-full.md` is the text as reviewed.
