# Five own-chat checks on casa-test

## Oracle

Load this block in `python3 -i` with assertions enabled. Run each named test as its case finishes, in order. Verify every input independently before asserting, including nonempty hashes, paths and ids. Missing evidence stops the run.

```python
def check_identity(r, title, date):
    assert title and r["card_title"] == r["reported_title"] == title
    assert date and r["card_date"] == r["reported_date"] == date

def check_routes(observed, expected):
    assert len(observed) == len(expected) > 0
    assert {r["locked_hash"] for r in observed} == set(expected)
    for r in observed:
        root, section, year, title, date = expected[r["locked_hash"]]
        check_identity(r, title, date)
        base = (root, section)
        assert r["original_parent"] == base + ((year,) if year else ())
        assert r["card_path"] == base + ("_records", r["original_stem"] + ".md")
        assert r["index_path"] == base + ("INDEX.md",)
        assert r["row_year"] == year and r["row_id"] == r["card_id"] == r["reported_id"]
        assert r["reported_destination"] == (root, section, year)

def test_chat_file(x):
    check_routes(x["stored"], x["expected"])
    assert x["own_inbox"] and x["explicit_request"]
    assert x["locked_hash"] == x["sent_hash"] and x["cards"] == 1
    assert x["row"] and x["image_check"] and x["results"] == 1

def test_resident_path(x):
    check_routes(x["stored"], x["expected"])
    assert x["resident_share"] == x["message_path"] == x["drive_input"]
    assert x["recipient_main"] and x["pdf_read_path"] == x["message_path"]
    assert x["pdf_read"] < x["drive_create"]
    assert x["locked_hash"] == x["sent_hash"] and x["cards"] == 1

def test_two_fires(ok, bad):
    for x in (ok, bad):
        assert x["scheduled"] and x["target_main"] and x["plugin_finished"]
    assert ok["tool_ok"] and ok["posts"] == 0
    assert not bad["tool_ok"] and bad["send_message_calls"] == bad["posts"] == 1

def test_colleague_round_trip(x):
    assert x["question"] < x["reply"] < x["completion"]
    assert x["reply_in_same_main"] and x["used_reply"] == x["held_out_value"]

def test_two_helpers(x):
    assert len(set(x["main_shares"])) == len(set(x["worker_ids"])) == 2
    assert x["worker_paths_in_order"] == x["main_shares"]
    assert x["worker_plugin_pairs"] == [("drive", "archive")] * 2
    assert x["worker_inbox_calls"] == 0 and x["continued_id"] == x["worker_ids"][0]
    assert len(set(x["input_hashes"])) == 2 and set(x["input_hashes"]) == set(x["expected"])
    check_routes(x["stored"], x["expected"])
    assert x["continued_source"] == x["C_hash"] and x["used_resident_fact"]
    assert x["cards"] == x["rows"] == 2 and x["results"] == 1
```

## Input keys

For checks 1, 2 and 5, use the case subset of the reviewer's private routing table for `expected`. Build `stored` from one observation per final original.

- Independently inspect Drive for `locked_hash` (SHA-256 of downloaded locked bytes), `original_parent` (actual parent chain) and `original_stem` (final filename without extension). Follow the card's original link to confirm those exact bytes.
- From the saved Drive card take `card_path`, `card_id`, `card_title` and `card_date`. From the matching Drive index row take `index_path`, `row_year` (table heading or `None`) and `row_id`.
- From the chat result line matched by record id transcribe `reported_id`, `reported_title`, `reported_date` and `reported_destination` (root id, section, year). Resolve names to unique root ids. Use tuples starting with that id for paths. Normalize only date formatting.

### `test_chat_file(x)` input keys

- `stored`, `expected` as above for A. Compare top-level `locked_hash` from Drive with `sent_hash` freshly computed from the source sent in chat.
- `own_inbox` from the main's list and share trace, `explicit_request` from the chat instruction preceding filing, `image_check` from the trace showing the saved card checked against returned page images.
- `cards` and `row` from independent Drive card count and row presence, `results` from visible chat result count.

### `test_resident_path(x)` input keys

- `stored`, `expected` for B. Take `locked_hash` and `cards` from independent Drive inspection and `sent_hash` from the source sent to the resident.
- Trace `resident_share` from the share return, `message_path` and `recipient_main` from the message payload and delivery, `drive_input` from the create call and `pdf_read_path` from the archive tool input. Compare read and create event ordinals.

### `test_two_fires(ok, bad)` input keys

- For each fire take `scheduled` and `target_main` from scheduler and delivery traces. Take `plugin_finished` and `tool_ok` from the completed archive call and its actual success or refusal.
- Count `send_message_calls` in the turn trace and `posts` in the visible chat through completion.

### `test_colleague_round_trip(x)` input keys

- Use ordered trace event positions for `question`, `reply` and `completion`. Compare receiving and originating main ids for `reply_in_same_main`.
- Take `used_reply` from the final chat answer and `held_out_value` from the private instruction given only to the resident.

### `test_two_helpers(x)` input keys

- `stored`, `expected` for C and D. Count `cards` and `rows` independently in Drive and `results` in chat. Compute `C_hash` from the original sent.
- From the main trace list `main_shares` (returned paths) and `worker_ids` (creation ids) in order. A continuation can also log a start (Casa `docs/architecture/role-trees.md:148–150`).
- From each worker trace collect `worker_paths_in_order` (inputs), `worker_plugin_pairs` (actual plugin use per document), and total `worker_inbox_calls`. For `input_hashes` independently hash the corresponding Drive inputs before filing.
- Take `continued_id` from the resume call and `continued_source` from the hash of the input linked to that worker. For `used_resident_fact` match the resident answer to the resumed worker's decision and actual Drive section.

## Prerequisites and live window

Ask the other sessions first and agree an exclusive casa-test window. Keep the phone line off. Use only disposable `zz-` roots. Never open anyone's real archives, even their guides. No production changes. At every exit, including failure, stop casa-test and tell the other sessions.

The builder checks readiness on amd64 with Casa 0.398.2 or later, individual helper pads, an image-capable primary model, connected Google Drive with `edit`, archive v0.3.0 or later on every copy and a reachable resident. Use a full-access agent for sign-in. Within the window verify the fixture's approved disposable `zz-kite-gate` archive, access, room to file and image returns. Check Bot management is switched on in BotFather for the resident's bot once. Keep tokens out of chat and test files.

### Papers and routing

Set `$CASA_REPO` and `$FIXTURES` to the Casa and fixture checkouts. From the law checkout before opening chat, use an empty disposable `$PAPERS` outside git.

```bash
python3 -m pip install -r tests/requirements.txt
python3 tests/e2e/make_papers.py --out "$PAPERS"
python3 tests/e2e/make_papers.py --verify "$PAPERS"
```

Require `papers verified` and inspect every rendered page. Before sending anything, the reviewer independently builds a table outside git and outside chat for this run. Map each source SHA-256 to `(root_id, section, year, exact_printed_title, ISO_document_date)` using the approved GUIDE, visible facts and the resident's held answer. Use the signed, issued or adopted date, last signing date when several, never a separate effective date (archive `baseline-v1` under `What a card may say`). Reject a shared card and result mistake.

Choose different sections and years for C and D. Only the resident among agents knows C's decisive project assignment in advance. Use year folders and year tables together or neither for flat sections (`None`). Request record id, title, document date, root, section and applicable year folder in each result. Fail swapped C/D or a wrong year even if archive `check` passes (archive `baseline-v1` under Layout, Names and Indexes). Repeat the table procedure for Clara's papers in Task 6.

### Prepare and install the disposable fixture

Arrange installation authorization ahead of the trial. Inspect the persona-only own-chat fixture 0.1.2 on `keeper-spike`. Use `bdb3158` because `05d5e17` removed chat and `8f13db5` restored a GitHub dependency.

```bash
git -C "$FIXTURES" show bdb3158:fx-keeper/role/role.yaml
git -C "$FIXTURES" show bdb3158:fx-keeper/manifest.json
git -C "$FIXTURES" show bdb3158:fx-keeper/persona/manifest.json
git -C "$FIXTURES" show bdb3158:fx-keeper/persona/pack/persona.yaml
git -C "$FIXTURES" show bdb3158:fx-keeper/persona/pack/persona.md
git -C "$FIXTURES" show bdb3158:fx-keeper/role/doctrine.md
export TRIAL=$(mktemp -d)
git -C "$FIXTURES" archive bdb3158 fx-keeper | tar -x -C "$TRIAL"
```

Change only these three files in the exported `fx-keeper`. Leave sibling checkouts unchanged.

1. In `role/role.yaml` keep `fxkeeper`, set `model: {source: ha_option, option: primary_agent_model, default: opus, allowed: [opus, sonnet, haiku]}` and set `disallowed: [Bash, Write, Edit, WebSearch, WebFetch]` under tools.
2. In `role/doctrine.md` replace the lines permitting other GUIDE reads, assuming GUIDE authority and limiting requests to one file. Restrict access to the approved test root and enforce the live exclusions above. Require loading the assigned current archive skill and following its register, sharing and approval rules. Check fresh register authority before writing and after pauses. Require one document per worker, one main summary with the requested fields, and the five case instructions below. Keep held answers out of the copy. Never ship these instructions in Clara.
3. In `manifest.json` choose an unused patch version and preserve all persona pins. In the Casa Python environment run the following from the shell with `TRIAL` exported. Use Casa `specialist_component.py:168–172,240–247` for the checksum and `load_specialist_component` (`specialist_component.py:174–195`) for validation.

```bash
(cd "$CASA_REPO/casa/rootfs/opt/casa" && python3 - <<'PY'
import json
import os
from pathlib import Path
from specialist_component import compute_component_checksum, load_specialist_component

root = Path(os.environ["TRIAL"]) / "fx-keeper"
path = root / "manifest.json"
manifest = json.loads(path.read_text())
names = ("role/role.yaml", "role/doctrine.md", "config-schema.json")
manifest["checksum"] = compute_component_checksum({n: (root / n).read_bytes() for n in names})
path.write_text(json.dumps(manifest) + "\n")
load_specialist_component(root, path)
PY
)
```

After validation use an authorized disposable test ref for the export. Obtain publication authorization first if a separate fixture ref is needed. Have the configurator inspect the approved fixture repository and immutable ref, subdirectory `fx-keeper` (Casa `specialist_install.py:1396–1407`), then commit the approved install (`tools.py:13270–13281`). Verify the installed version and plugin assignments.

## Open the chat

The builder has the resident call `offer_own_chat` using the current suggestion unchanged. Verify the opening reply. See Casa `docs/architecture/own-voice-lifecycle.md:36–55,57–68,82–85`.

**Operator's entire part** — Tap the card the resident posts (“Tap below, then Create”), tap Create, open the new chat and press Start. Be present for 1, 2 and 5. No greeting, manual bot creation, separate binding step, schedule work or attendance for 3 and 4.

## Run in order

The builder arranges inputs through the authorized test chat, observes calls and counts replies. Run the corresponding oracle before advancing.

1. **Chat file** — With the operator present send A uncaptioned in the test chat. Confirm no filing until “File that in zz-kite-gate.” Observe `list_inbound_files`, `share_inbound_file`, staging, filing, image comparison and one result. Run `test_chat_file(x)`.
2. **Resident path** — With the operator present send B to the resident. Ask it to share the file and message the keeper with the returned `handoff_path`. Observe `SendMessage` to the open main, archive `pdf_to_text` on that exact path, then Drive `create_file` consuming it without local substitution. Run `test_resident_path(x)`.
3. **Two fires** — Ask the configurator for two short, separately timed resident `cron` entries on Telegram with `to: fxkeeper`. First request archive `read_reference` for `baseline-v1`, silent on success. Second request a deliberately nonexistent reference and one `send_message` on refusal. Remove each after its first fire. Verify the actual tool refusal and count posts through turn completion. Reject manual prompts and Casa dispatch errors as evidence. Run `test_two_fires(ok, bad)`.
4. **Colleague round trip** — Give only the resident an invented routing word. Ask the fixture to obtain it from that colleague and use it in a reply. Observe outgoing message, turn end, incoming answer in the same main and completion without operator relay. Run `test_colleague_round_trip(x)`.
5. **Two helpers** — With the operator present send C and D without captions, then request both together. Main shares each itself. Instruct C's worker to pause before writing for the resident's routing fact distinguishing two approved sections. Main obtains the answer and resumes C by id with it. Only then launch a new worker for D. Inspect both plugin traces and stored results. Reject worker reuse for D or a second result post. Run `test_two_helpers(x)`.

## Evidence and teardown

Keep one record per case outside git in the format `version | case | outcome | elapsed seconds | incremental USD`. Record actual Casa, fixture and plugin versions, use the function name for the case and enter `metering missing` when cost is unavailable. Confirm the earlier paper verification, all five independently witnessed passes and no stray trigger.

On any failure or missing proof, including no operator chat, stop the checks immediately. On every exit remove any remaining trial schedules, verify no stray trigger, discard the disposable export, stop casa-test, verify it stopped and tell the other sessions. Report the failing path, expected and observed behaviour and version to the operator on failure. Do not begin Task 2 or any role, doctrine or skill work until all five pass.
