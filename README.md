# bonzanni/casa-specialist-law

Clara is a Casa specialist who keeps your Google Drive archives, looks up
Dutch law, answers legal questions and drafts documents from your records.
Send her a paper, ask her to open a matter, ask which records appear to be
missing or ask for a draft. She reports open items on request and tidies her
own drafts on a schedule. She does no automatic sweeps of your archives,
chasing or backlog conversion in chat.

A second reader checks resolutions, agreements and advice you may act on
before you first see them. Later changes are not fully checked until the full
check on request, on acceptance or before use. The reader checks a mail or a
letter only when you ask, with the two exceptions under “Drafts”. Clara flags
quick answers as unchecked.

Clara is not a substitute for a real lawyer. She reads published law and your
own documents and says what she rests on; for a decision that matters, ask one.

## Before you install

- Use Casa 0.401.1 or later on **amd64**. Clara's helpers need separate
  scratchpads, and earlier versions cut her instructions short in a long piece
  of drafting. The archive plugin's PDF library requires amd64.
- Use archive v0.3.0 or later on **every** copy, including the resident's.
  Upgrade every keeper and reader before Clara's first swap of a fuller signed
  copy. Older readers can mistake the incoming PDF for the previous one.
  Stop if versions are incompatible or the register is lost.
- Install Google Drive and connect it through an agent with full Drive access.
  Keep that agent available for sign-in. Clara only needs the `edit` profile.
- Clara uses your primary agent model (Opus by default). Choose an
  image-capable model and check that it actually sees images returned by
  tools. Try a harmless scan with a handwritten mark absent from the text
  layer and ask her to describe the mark.

The earlier design trial used Casa 0.397.2 and archive v0.1.0. That archive
version predates the register and cannot be used for keeping today.

**Tested with:** Casa 0.398.2, `casa-plugin-google-drive` v0.7.0 with the
`edit` profile, archive v0.3.0 and the law snapshot of 18 December 2026
(live, 21 and 22 December 2026). Questions and filing also with Drive v0.7.1
and archive v0.3.1 (live, 22 December 2026).

## Set up Clara

Start in your resident assistant's Telegram chat. Ask the resident to involve
Casa's configurator for installation, access and scheduling.

1. **Install the component.** “Install the law specialist from
   bonzanni/casa-specialist-law.” Review and approve `casa/law`, its default
   persona `casa/clara` and the bundled law plugin together. Ask for `latest`
   to select a published release and check the resolved tag. If none exists,
   wait for a release. For pre-release testing give the approved candidate
   commit explicitly. Later ask “Upgrade my installed law specialist from
   the same repository to the latest release.” Review the new approval.

   **Upgrading from v0.1.0.** The upgrade keeps your setup, so four things
   stay as they were until you change them. The weekly schedule still asks
   only for the law update: say step 5's sentence again. The Drive plugin
   needs v0.8.0 or later for tracked changes and comments; Clara's `edit`
   assignment carries over. If a colleague holds a mailbox or a signing
   tool, name that in their `purpose` (step 4), or she will not find it.
   And she has no drafts folder yet: see “Drafts”.

2. **Open Clara's chat.** Once, enable **Bot management** in BotFather for
   the resident's bot. Tap the resident's offer card, tap **Create**, open
   Clara's own Telegram chat and press **Start**. Ask the resident to offer
   the chat again if needed. Confirm Clara answers. Work addressed to her
   cannot run until her chat is open.

3. **Assign the plugins.** “Give Clara Google Drive with the `edit` profile
   and the archive plugin.” When adding Drive, leave Clara off the full-access
   target list. Have the configurator assign `specialist:law` separately with
   `edit` and confirm effective access excludes sign-in. If the profile is
   wrong, unassign Drive from Clara, assign it again with `edit` and check
   in a new session. Repeating an existing assignment leaves it unchanged.
   Give the resident and Clara access to the same installed archive plugin.

4. **Connect colleagues.** “Let Clara ask my resident assistant and, if
   installed, my finance specialist for facts.” Choose only agents with open
   chats. Ask the configurator to set delegates for both sides, preserving
   intended entries. Each list replaces the whole previous list and needs
   `agent`, `purpose` and `when` for every colleague. A link in either
   direction allows contact both ways. Test with a harmless question.
   If Clara lacks a mailbox or a signing tool, connect a colleague who has
   one so she can send mail or have a paper signed through them, and name
   that ability in the colleague's `purpose`: that is how she finds them.

5. **Schedule updates.** “Set a weekly Telegram schedule for Clara to check
   for a newer law snapshot and install it, and to tidy her drafts. Say
   nothing when the update succeeds, send me one message if it fails, and
   tell me in one line which drafts went or what she needs to ask.”
   Choose a day and time. Check `get_schedule`
   for a resident-owned `cron` entry with `to: law` and a single prompt
   specifying `update_law` with `install: true`, the drafts tidy-up and those
   reporting rules.
   Avoid dated reminders and omit `managed_by` and `clearance`.

6. **Check the law store.** In Clara's chat ask “Install the law store and
   tell me its snapshot date.” Ask her to run `setup_law` and `law_info`
   even if setup ran automatically. Expect `installed the snapshot of` or
   `kept the snapshot of` followed by the date. Check the date, build time
   and counts. See [Law updates](#law-updates) below for retries.

7. **Choose the keeper.** Answer which archives each agent may use and
   which it should keep. Give the exact Drive folder and any exclusions.
   Choose the path that fits your archive.

   - **Existing keeper.** In that keeper's chat say “Hand over Kiln Papers
     to Clara (specialist:law).” Check the exact archive and new keeper on
     the `change_keeper` card before approving. Decline if either is wrong.
   - **Unregistered archive.** Tell the resident “Register this Kiln Papers
     folder with Clara (specialist:law) as its first keeper.” This first
     appointment uses `register_archive` without a card. A name in a GUIDE
     is only a suggestion. Changing a recorded keeper requires the card.
   - **New archive.** Ask Clara “Define Kiln Papers here for Kite Lantern BV
     with you as keeper. Show me the README and GUIDE first.” Agree on the
     owner, scope, exclusions, readers, sections and prefix. Review both
     files and approve them before creation and registration.

   Ask both agents to check `archives` for the same active folder and keeper.
   Clara should see `yours="keeper"`. Have her finish open changes first,
   then check unfinished filings, orphans, duplicate ids, two cards for one
   original and the inbox.
   Resolve findings first. The full tidy-up with index rebuild comes at the
   start of the next session in that archive.

## Try a filing

- Caption a PDF “File this kiln lease in Kiln Papers.”
- After an uncaptioned upload, follow up with “File that receipt in Kiln Papers.”
- Ask the resident “Pass this inspection report to Clara for filing in Kiln Papers.”
- For files over 8 MiB, upload directly to the archive's `_inbox/` in Drive
  and ask Clara to file the waiting scan.
- Ask “What is missing from Kiln Papers for 2025, what is still open, and why?”
  Check the record ids and page references. A legal duty to retain evidence
  alone does not prove that a particular document is missing.

Originals, page text, record cards, indexes and logs stay in Drive. Filing
moves, renames and locks the same original without changing its bytes.
The register governs who files. Drive permissions govern who can see files.
Check folder and file sharing yourself, including links and inherited access.
Clara checks before private writes and asks about unexpected viewers. A sharing
change during filing can still expose information. Only share papers you
intend Casa, its model and the authorized recipients to process.

## Drafts

Ask in Clara's chat, or let a colleague ask her:

- “Prepare the papers for a dividend, including the tax steps and dates.”
- “Draft a shareholders' resolution to adopt last year's accounts.”
- “What are our options if we can't pay the full dividend now?”
- “Draft a mail to my accountant asking for the latest figures.”

For advice, Clara gives her choice and reasons first, then the options and
their costs or risks. For a draft, you get a short summary of what it
rests on and what's missing, with a link or a file. Notes on passages
point to the records and the law. Ask for a “quick answer” and she tells you
it is unchecked.

The second reader also checks a mail or a letter that belongs to a checked
set, such as a notice to a lender, and every letter before its copy for
signing is made.

Clara builds every document the same way: one look (page, type, numbered
clauses, page numbers) and, for each kind, one structure that follows good
practice. An earlier paper of yours gives the facts, not the format, unless
you tell her to follow it this time. To use a house style of your own, keep
a Word file with that look and have its place recorded in the archive's
GUIDE. With a plugin that builds Word files she builds the first draft on
her base file; without one she uses the document tool she has, with that
tool's own look. A working draft says DRAFT or CONCEPT with its date at
the top of every page; the copy for signing does not.

The working draft is one document in the drafts folder that holds Clara's
notes. She keeps the Word file itself as the working draft when the
installed plugins together let her do all of this with it: write her notes
on its passages, read and answer what you write in it, show and settle
tracked changes, set and remove the draft mark, make a PDF of it, and put a
changed file back under the same link. Otherwise the working draft is a
document in your editor, such as a Google Doc made from the Word file. She
judges this by what the plugins can do, so it changes when a plugin gains an
ability; a draft under way stays where it began. When the Word file serves
and you also have an editor plugin, she tells you once and asks whether you
want the editor's documents instead. With no document that can hold her
notes she keeps no draft: she gives you the text in chat with the notes
below it, and the file where she can build one.

In chat, ask for changes or point Clara to your comments and suggestions.
In Google Docs, with Drive plugin v0.8.0 or later, she shows revisions as
tracked changes and explains passages in comments. If her tool cannot make
tracked changes, she changes the text and lists each change in chat, old
wording against new. If it cannot add comments, her notes are footnotes.
Any question that needs you to act comes in chat.

Clara takes a quick look at what each change affects. After any change the
whole set is “not fully checked” until Clara makes the full check. She checks
all changes together when you ask or accept, and before signing, a clean copy
or sharing the work with anyone else. That includes preparing any paper for
signature and sending you a clean PDF. You can get a working copy marked “not
fully checked” at once. “Check it” leaves tracked changes for you to accept.
Where others can open the document, Clara shows you the wording in chat and
checks the set before putting it in the document.

Once you accept and all suggestions are settled, Clara checks the copy for
signing against the draft and sends you a PDF without notes or marks. Signing
needs your own yes in chat for that paper after you see the PDF. Sending mail
needs your own yes for that mail after you see it. Clara uses her own signing
tool or mailbox if she has one, or goes through a colleague who does. If a
colleague's signing tool has an approval of its own, it asks you for that too.
In our test it did not show the paper again first, so look at the PDF Clara
sent you before you approve.

Choose a drafts folder outside the archive. Approve a line in the archive's
GUIDE naming the folder and how long to keep unsigned sets (60 days unless
you choose another number). Without that line she asks before binning anything.

Clara tidies when she starts work in the folder and weekly for folders
listed in a GUIDE. She bins her unsigned sets after the agreed time has
passed since the last change anywhere in the set. Only the signed paper
goes into the archive. Once it is filed and its text is that of the draft and
of the copy you got for signing, she reads the draft once more and, if nothing
holds them back, bins the copy for signing, then the draft. A difference
between the two, a record that is gone or replaced, or a look she cannot make
holds both back, and she asks. A note or written advice that is never signed
ends with its set: ask for the PDF first if you want to keep it. She keeps
papers awaiting a signature, answer or check, and drafts with your unresolved
comments or suggestions. A paper signed by some but not all is filed as
partly signed; if another keeper must file it and she cannot pass it on, she
gives it back to you and says so. Its drafts stay until everyone has signed,
unless you tell her to drop them. Direct edits and formatting-only
suggestions can't protect a draft. Binned files stay in Drive's bin for 30
days, and only you can restore them.

A set of papers takes several hundred Drive requests. If Google's daily limit
for your Drive connection is reached, Clara tells you what she could not read
and waits. She does not start again by herself: ask her to go on after the
limit resets.

## Law updates

The bundled plugin downloads a whole local snapshot from
[bonzanni/casa-law-data releases](https://github.com/bonzanni/casa-law-data/releases).
Weekly updates verify the download before replacing the store. Without
`install: true`, `update_law` only checks. It may say `up to date` or
`a newer snapshot is published:` followed by the date.

If you see `could not check for a newer snapshot:` or an installation
refusal, ask for the reason and the last confirmed usable snapshot, if known.
A refused swap leaves the previous store in place. Warnings after
`installed the snapshot of` about saving the digest or syncing the folder
mean the replacement already happened. Check `law_info` and a local search.
After resolving the cause, retry `update_law` with `install: true` or ask
for `setup_law` if the store is missing or damaged.

`search_law` searches locally and can miss later publications. Watch for
`OLDER THAN THREE WEEKS`. The store includes published future versions.
`get_regulation` and `get_article` check versions against official sources
on each read and can fetch past texts. Only public regulation identifiers
and version labels go to those services. Your search text and requested date
stay out of those requests. Treat `NOT VERIFIED` as a warning that the
official check failed.

Clara covers Dutch national legislation and policy rules. Case law,
knowledge-group positions and paid commentary are outside her sources.
She does not pay or file returns. She sends mail or has a paper signed only
on your own yes for that mail or paper.

## Development

Run `scripts/setup-dev.sh` to install the repository's Git hooks. The hooks require `gitleaks` and a denylist at `~/.config/casa-law/denylist.txt`, or the path set in `CASA_LAW_DENYLIST`.
