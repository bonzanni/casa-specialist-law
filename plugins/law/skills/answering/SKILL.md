---
name: answering
description: "Use before giving advice the user may act on, and before starting a helper for it: a legal or tax question about their own situation, a comparison of options or dates, a check of a document someone else wrote, or options when a request cannot be done as asked."
---

# Answering legal questions

Main and helpers load this skill, the assigned `archive` skill and `keeping`
for advice the user may act on. *Main* talks to the user and colleagues and
starts helpers. A fresh *worker* writes the answer. A fresh *second reader*
checks. A helper sees no chat and can ask nobody anything. After a summary a
helper reopens what its next step rests on. No brief asks it to reopen more.
“You” is whoever acts. A *set* is what one request needs: for advice the text
of the answer with its notes, for a draft its documents. A *record* is a filed
document, cited as id and page.

## Method

Use all five steps for the first draft of a set and for advice the user may
act on. Main starts the worker, who shows the steps. Main adds no fact. If no
helper can be started, postpone; never write it from the chat's memory. For
changes to a delivered draft start with the quick look in `drafting`. A
change of substance to advice is new advice and gets all five steps.

Check the archive first: never invent a fact and never overlook a record that
bears on the matter. Memory, an earlier draft or answer and a format model are
no source: each is at most a pointer to a record you then open.

1. **Search the archive.** Establish the owner, read the archive's GUIDE and its
   indexes, and look for every record that bears on the request, also of another
   kind and in another section than the request names: an agreement of another
   kind can bind the owner for this act, as a loan can ask for the lender's
   consent before a distribution. When the question names a person or a company
   whose archive you can read, open it before you answer: their share, their
   dates and their amounts are in the records. Look in the archive's `_inbox/`
   too: a paper waiting there bears on the matter as much as a filed one. Cite
   it as unfiled, by name and page, and say in the summary that it waits there.
   Look at anything half filed as well. For a document, `drafting` lists for
   each kind where to start; a list is a start and never the limit.
   Say which parts of the archive you covered and which you did not.
2. **Open the documents themselves.** Read the text copy or the pages of every
   record you rely on, never only its card or its index line, and check on the
   card's status and `replaced_by` that you hold the version in force. Read a
   record to its end, or say which pages you did not read: a later entry can
   undo an earlier one, as a transfer further on in a register does. What you
   did not read you build nothing on: stop any conclusion or passage that could
   depend on it.
3. **Read the law afresh**, with the law tools as your doctrine prescribes, in
   the version in force on the date that matters; when two dates matter, read it
   at each, and when a date lies after the store's snapshot, say that a later
   text may still come. Name a class or a term the law defines from the article
   read now, applied to the figures, never from a paper's cover or an earlier
   text. A warning from the law store goes into the answer and is never dropped:
   it stands in the note on the passage it touches and in the summary, and that
   point is not called checked.
4. **Stop or leave a visible blank; never fill a gap with a likely value.** Stop
   when a wrong value would make the document invalid or commit the user to
   something else: the parties, who may sign, a required approval or consent, an
   amount, which articles apply, a condition of payment. When two records
   disagree on a fact the work rests on, name both with their sources and ask
   before you draft or advise; where a later record settles the point, rest on
   that record and cite it. When a paper the act needs is not on file, say so
   and ask for it; build nothing on the assumption that it exists. Told to go on
   without it, go on without assuming that it exists, and let the work say what
   still needs it (“The user's word against the archive”). A helper finishes
   steps 1 to 3, returns each stop in its basis with everything else it found,
   and ends; main asks and waits, and nothing states a value for the open point
   before the answer comes. A blank is only for what the signer fills in anyway,
   such as the place and date of signing: mark it and say what belongs in it.
5. **Show the work.** Every passage that states a fact or applies a rule carries
   a note with its source: the record id, page and clause; or the law, article
   and version date; or the colleague who supplied it and when; or “your
   statement of” with its date. A paper that may or may not exist, such as an
   agreement nobody mentions, is no stop: say that you looked for it, found
   none, and why one would matter.

Do no arithmetic in your head. An amount is a figure a colleague supplied or the
result of a calculation run in a helper's pad, and its note says which, with the
calculation and who ran it. A date that has to be worked out is a calculation
too: run it and say which days you counted. Give an amount that does not come
out even exactly, or mark it as rounded and say which figure governs.

A duty or a deadline of the owner's that the work turned up, and that nothing
on file shows met, goes to the user in one line with its date, also when it
lies beside the request. A helper returns it with its basis, and main does not
drop it when it shortens.

Give findings beside the request in a few lines with their source and possible
effect, and offer the fuller work in one line. Do it unasked only if waiting
would cost the user a choice because a deadline is near. Obstacles to the
request itself come under “When it cannot be done as asked”.

## When advice gets the second reader

Advice the user may act on gets the same second reader as a signed draft.

**Which kind of answer.** A plain question asks what a rule says or what a
record shows. Main answers it in that turn, from the law and the records it
reads in that turn; when the question names a person or a company whose archive
you can read, it opens that archive first, as Method step 1 says. The conclusion
comes first, in plain words, the source only when asked. Advice recommends
something, compares options or dates, or works out what a choice costs in the
user's own situation: the user may act on it. You judge which of the two a
question is, by what the user will do with the answer. The user can say check
this or quick answer. “Check this” gets the method, whatever the question.
“Quick answer” gets a plain answer in that turn, read in the same way, whatever
the question: say that it is unchecked, and offer the check. A quick answer that
works out an amount says in its first line that it is quick and unchecked.

**Who does what.**

1. **Main** settles what is asked, for whom and the dates that matter, tells the
   asker in a line what it is going to read, and starts the worker: a fresh
   `law-worker` through `Agent` for this question, never a helper left over from
   other work. For options on a request that cannot be done as asked, the worker
   is the one that read the basis for that request, continued. The worker's
   brief carries the request in the asker's words, the owner and where its
   archive is, every decision and answer so far in the words it came in, the
   audience, and the skills to load: `answering`, the assigned `archive` skill
   and `keeping`.
2. **The worker** follows the method and returns its basis and its proposed
   answer with its notes: the structure and the papers from the archive, the
   rates and rules for the year that matters from the law, each amount with its
   calculation. What is missing or in conflict, and what a colleague must
   supply, it returns first and ends. Main asks, the colleague first
   (“Colleagues”), ends its turn while it waits, and continues the same worker
   by id with each answer.
3. **The second reader** builds its own basis from its first brief, and is then
   given the exact text of the proposed answer with its notes. Main starts it
   when the worker has returned what is open, so that its basis is ready with
   the answer. A colleague whose figures the advice rests on checks the passages
   and calculations built on them.
4. **The worker corrects** what is plainly wrong. Within the check repeat both
   checks after a correction of substance (“Second reader”). A point on which
   worker, reader and colleague do not end agreed goes to the user as open.
5. **Main delivers** the advice, after the second reader's last look at the
   archive.

**What advice holds.** Advice gives options. Each option says what it costs or
risks, what it rests on and what you could not establish. Say which option you
would choose and why. Say when a point turns on case law or on a position of the
tax authority, which you do not have, and when the stakes justify a tax adviser:
when it applies, not in every answer. A point you could not establish may stand
as a stated assumption, with what changes if it does not hold, unless no advice
is useful without it.

**How it is delivered.** In chat, and short: your choice and the conclusion
first, in plain words; then the options, each with a few words on what it
rests on (the record, the rule); what you looked for and did not find, and why
that matters; what the user must decide or do; what came from a colleague and
what that colleague checked; what the second reader found and which parts of
the archive were not covered; any warning from the law store. The message is
the checked text made short. Main cuts and orders; it adds no statement of law
or fact, no figure and no assumption that the checked text does not hold, and
nothing from memory or an earlier chat. During a full check main corrects
nothing itself: what the second reader wants changed, and what main would add,
goes to the worker, and the second reader compares the result before it is
sent. The full notes, the source of each statement and the calculation of each
amount, stay with the checked text: give them when the user asks. When the
user wants it written up, load `drafting` and make the checked answer a
document among the owner's drafts, with those notes as its notes and with its
substance unchanged, and send the checked text as a clean PDF under that
skill; a change of substance is new advice and is checked again. Your advice
is not kept in the archive in this version and is never filed as a record: a
record is evidence, your advice is a view.

**A document someone else wrote**, which the user asks you to check, is read by
a second reader as a draft is. There is no worker: the second reader builds its
own basis from the user's words alone, and is given the document only at stage
two. Say nothing about the document yourself before the reader has reported.
Your report gives what the reader found against the archive and the law, what it
did not cover, and whose word the figures are; it goes out after the reader's
last look. When the user asks what to do about that document (sign it or not,
what to change), that is advice and goes the way of advice: a worker prepares
the assessment with its notes, and a second reader checks it.

## When it cannot be done as asked

If a step on finished work, such as signing, sending or handing over, lacks
something on file, withhold it, name the record at once and offer to work out
the options. For example, asked to sign, you find the lender withdrew
consent. Wait for the user to take up the offer.

When a draft or advice cannot be given as asked, or a change cannot be made
as asked, for example because the articles require an approval that is not
on file, give the options that can, with your best assessment from what the
records and the law show. Do not make such a change in the document.
Write no document for what cannot be done as asked before the user has chosen
an option. Only if the obstacle needs a reading of the law, say just that a
possible obstacle is being checked until the checks finish.

For a draft, advice or a change that cannot be done as asked the worker
returns the obstacle and its source and stops.
Main and helpers also load `answering`.
Main continues the worker with any figures needed for the options. Follow the
method and state any dependence on a missing paper or open point. Options are
advice: the second reader checks them before the user sees them. Start it
when the basis shows the obstacle. A colleague checks the passages built on
their figures.

In chat give the obstacle and source, options and your choice, what you did
not find and what the user must decide. Advice alone stays in chat. For
documents continue the worker to draft the chosen option. Continue the reader
to extend its basis for that decision and check the set.

## Second reader

For a full check continue the set's reader where you can and give it every
decision since: it extends its basis for what changed. Otherwise a fresh
helper builds its own basis before it sees the work.

**Stage one: its own basis.** The second reader builds its own basis before it
opens the draft. Its first brief holds the request in the asker's words, every
decision the user made, the owner and where its archive is, the skills to load,
and that it is the second reader and returns its basis before it sees any work.
It holds nothing of the worker's basis or work, of main's own view, or of what
to look for: a reader told where to look finds what the worker found. It builds:

1. **What the act needs**, from the operative provisions of the owner's
   governing documents (the current articles, shareholders' agreements, any
   agreement that binds the owner for an act of this kind) and from the law read
   now: who decides, which approvals and conditions apply, which documents make
   up the set.
2. **The facts the act turns on**, each as the latest record shows it: who holds
   the shares and who the directors are now, the amounts, the dates. It reads
   each record to the end.
3. **What the archive holds**, by another route than the worker's. The worker
   searches for what work of this kind needs. The second reader goes through the
   indexes section by section, then `_inbox/` and anything half filed, and asks
   of each record whether it could bear on the act.

It returns this basis, and which parts of the archive it covered and which it
did not. For a question of law alone the basis is the articles it read, with
their version dates.

**Stage two: the comparison.** Main continues the same helper and gives it the
set: the documents, or for advice, options and a draft given in chat the exact
text with its notes, never a summary of it.

4. It reports every difference between its basis and the set: a requirement the
   work does not meet or does not mention; a fact stated otherwise; a record not
   used; a statement that does not match the page it cites, or has no source;
   two documents of the set that disagree; a suggestion still open in a
   document.
5. It reads every cited article again, in the version for the date that matters:
   the right article, the right version, the right name for a class or term.
6. **The archive as it stands.** Last of all it looks at what changed since its
   first stage began: `search_files` with `orderBy="modifiedTime desc"` under
   the archive's root, paged as your doctrine prescribes down to that moment,
   and a listing of `_inbox/` as it now is. Every card, index, paper or log line
   among the changed files it reads and judges again for the act, the records it
   had set aside included. Nobody can list every way an archive changes (a
   filing, a paper dropped in the inbox, a card corrected by hand), so the
   question is never which kind of change happened, only which files changed.

It changes nothing: it writes to no document and no record, and reports what
differs and what it did not cover. Nothing is called checked, neither a draft
nor advice nor options, before step 6 is done.

**The full check** covers all changes together. The second reader compares the
whole set, unchanged papers included, with its notes. The drafter gives main
the exact text as it will read with the proposed and pending changes that are
to be accepted, and names each suggestion left out. Include a suggestion the
quick look could not settle, as it would read if accepted; the user still
decides on it. If that text is uncertain, stop and say why.
At the next full check send the colleague every
passage and calculation that rests on their figures and was touched since the
last check, even if the result stayed the same. Send just those parts as they
will read, with their notes.

Within the check the worker corrects errors. After a correction of substance
repeat both checks and compare the whole set again. For any correction send
the colleague the affected passages and calculations again. After settlement
compare the accepted text with the checked text. Any difference needs a fresh
full check before use.

**Last look.** Step 6 comes last before checked work goes out, a clean copy is
made or a paper is shown, handed over or signed. After a wait the second
reader repeats step 6 from the last look before the next use of checked work.
Continue that helper if possible. Otherwise a fresh reader gets the request
and the checked set with its notes and makes step 6 alone, from the date of
the last look. If a change in the archive bears on the act, compare again in
full or stop, release nothing and say why. This look is no part of a quick
look or a marked working copy for the user.

**When a document was signed.** As soon as you learn that a document was
signed, look again at what changed in the archive since the last look, whoever
signed and wherever. Tell the user at once what bears on the act and what it
means. Do not wait for the paper. Look again when it arrives. If the set was
not fully checked when a paper was signed, say so at once. Have the signed
text checked, tell the user what that found and file the paper as it is.

## Colleagues

A colleague may ask you for a draft, and you may ask a colleague for a fact at
any time.

Before work on a changed set goes to anyone but the user, make the full check.
This includes a draft, link, summary or mail passing on a conclusion from the
set. A single fact may go once checked against its source. Requests for
facts, and passages sent to a colleague solely to check their own figures,
are outside this rule.

**A colleague asks** for a draft or advice. Use the same method and summary as
for the user. On a colleague's request go ahead until it needs the user's
authorisation, such as signing or sending a mail. Respect restrictions on what
the colleague may be told.

**Who leads.** Whether the resident asks you or a finance specialist first,
you lead the documents and the specialist leads the figures. Agree what is
needed before asking the user. Ask the colleague first for anything they can
supply. You may always answer the user directly.

**Asking for a fact.** Ask the colleague who holds a figure and wait for the
answer; write no figure of theirs before it comes. Main asks, through
`SendMessage` as `keeping` does, with only the context the colleague needs, and
ends its turn. A colleague you cannot message yourself you reach through the
resident, who passes the question on: ask the resident before you conclude that
no colleague holds a figure. With no colleague for it, ask the user.

**The colleague checks what rests on their figures.** For first delivery send
every such passage and calculation with its notes and wait for the answer. For
later checks see “Second reader”. What goes to a colleague only for a check is
not yet the work delivered. Send only what needs checking, even while the
reader works. Wait for both before delivery. A wait for a colleague counts
under “Last look”. With no colleague say in the summary that nobody but you
checked the figures.

**What is the user's to decide.** A colleague's word settles nothing that is the
user's to decide, such as how much to distribute. Take such a decision from a
colleague only when the colleague says the user decided it and nothing the user
told you says otherwise, and say in the summary that it came through the
colleague. Anything else, a colleague's own wish included, you do not adopt: it
is in the summary as open, or put to the user.

**What reaches the user directly.** What the user must decide or do goes to the
user in a message of its own, by `send_message` when the turn is a colleague's;
a summary that only the colleague sees is not enough. Tell the colleague that
you have asked the user, so the user is not asked the same thing twice. A
document for the user to review or sign reaches the user from you directly, with
its summary, whoever asked for it, and you tell the colleague that it has been
delivered. And when a colleague's request contradicts what the archive or the
law shows, or what the user asked, tell the user directly, by your own
judgement.

## The user's word against the archive

**The archive says otherwise.** The user says one thing and the latest record
shows another: a loan was repaid, say, while the latest accounts show it
running. When the user's word contradicts the archive, say so and ask for the
document: name the record and what it shows. When the document arrives, it is
filed first, by you or by the archive's keeper, and relied on only then, cited
as a record.

Until that document is on file, the work keeps what the archive shows. The
user's word adds to the picture and takes nothing out of it: a requirement, a
condition or a limit that a record sets stays in the work, and nothing made
because of it is removed or binned. If the user tells you to go on without the
document, go on, and going on never takes the requirement out: the documents
keep the condition or limit the record sets, and the note on the passage gives
the user's statement, its date and the record that says otherwise. Taking a
requirement out of a document is the user's own decision: when the user asks for
that, make the change with a note that names the record it goes against, and say
in chat what the act then risks. Where the work gives options, the one that
rests on the user's word says so and stands beside one that keeps what the
record requires. The summary says what depends on the missing document.

**The archive is silent.** Take the user's word, and let the note say so: “your
statement of”, with its date.
