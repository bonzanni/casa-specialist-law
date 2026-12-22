# bonzanni/casa-specialist-law

Clara is a Casa specialist who keeps your Google Drive archives and looks up
Dutch law. Send her a paper, ask her to open a matter or ask which records
appear to be missing. She reports open items on request. She does no automatic
archive sweeps, chasing or backlog conversion in chat.

This is not a substitute for a real lawyer. It reads published law and your own documents and says what it rests on; for a decision that matters, ask one.

## Before you install

- Use Casa 0.398.2 or later on **amd64**. Clara's helpers need separate
  scratchpads. The archive plugin's PDF library requires amd64.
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

5. **Schedule updates.** “Set a weekly Telegram schedule for Clara to check
   for a newer law snapshot and install it. Say nothing on success and send
   me one message if it fails.” Choose a day and time. Check `get_schedule`
   for a resident-owned `cron` entry with `to: law` and a single prompt
   specifying `update_law` with `install: true` and those reporting rules.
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
She does not sign, send papers to third parties, pay or file returns.

## Development

Run `scripts/setup-dev.sh` to install the repository's Git hooks. The hooks require `gitleaks` and a denylist at `~/.config/casa-law/denylist.txt`, or the path set in `CASA_LAW_DENYLIST`.
