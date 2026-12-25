#!/usr/bin/env python3
"""Law tools served over stdio JSON-RPC."""
import importlib
import json
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import casa_handoff
import read
import store
from lawcore import bwbxml, official, schema, versions
from lawcore.reasons import reason

SEARCH_NOTE = "Search reads the local snapshot: nothing here is checked against the official list today, and what is missing here may still exist. Read a provision with get_article or get_regulation to check it."


def _today():
    return date.today()


def _source(db):
    if db is None:
        return 'law_store: not installed'
    info = db.info
    line = f'law_store: snapshot {info.snapshot_date}, built {info.built_at}'
    if info.parser_revision != bwbxml.parser_revision():
        line += '; rendered by an earlier version of the specialist: run update_law'
    try:
        snapshot = date.fromisoformat(info.snapshot_date)
    except (TypeError, ValueError) as exc:
        raise schema.StoreError('invalid snapshot date') from exc
    if (_today() - snapshot).days > 21:
        line += '; OLDER THAN THREE WEEKS'
    return line


_STORE_ERRORS = (schema.StoreNewer, schema.StoreUnreadable, schema.StoreError, sqlite3.DatabaseError)


def _store_state(failure=None):
    if failure is None:
        try:
            db = store.current()
            return db, _source(db), None
        except _STORE_ERRORS as exc:
            failure = exc
    if isinstance(failure, schema.StoreNewer):
        return (None, 'law_store: written by a newer version of the specialist',
                'the installed law store was written by a newer version of the specialist; update the specialist')
    if isinstance(failure, schema.StoreUnreadable):
        return None, 'law_store: could not be read', f'the law store could not be read: {reason(failure)}'
    return None, 'law_store: damaged; ask for setup_law', 'the installed law store is damaged; ask for setup_law'


def _search(db, args, on):
    lines = ['Regulations by name:']
    filters = {k: args[k] for k in ('kind', 'authority') if k in args}
    for row in db.find_regulations(args['query'], **filters):
        parts = [row.bwb_id, row.title, row.kind, ', '.join(row.abbreviations)]
        if row.ended_on:
            parts.append(f"{'ended by' if row.ended_on < on else 'ends'} {row.ended_on}")
        if row.spent_on:
            parts.append(f"materially spent {'since' if row.spent_on <= on else 'from'} {row.spent_on}")
        if db.nothing_in_force(row.bwb_id, on):
            parts.append(f'no provision in force on {on}')
        lines.append(' | '.join(parts))
    lines.append('Provisions:')
    for hit in db.search(args['query'], on=on, upcoming=args.get('upcoming', False), limit=args.get('limit', 8), **filters):
        parts = [hit.bwb_id, hit.title, hit.unit_label]
        if hit.heading:
            parts.append(hit.heading)
        end = 'open' if hit.valid_to == versions.OPEN_END else str(hit.valid_to)
        parts.extend([f'stam {hit.stam_id}', f'version {hit.label}, applies {hit.valid_from} to {end}'])
        if hit.images:
            parts.append('HAS AN IMAGE: TEXT INCOMPLETE')
        if hit.inside:
            parts.append(f'STANDS INSIDE ANOTHER PROVISION (stam {hit.inside}): READ THAT ONE FIRST')
        if hit.spent_on:
            parts.append(f"REGULATION MATERIALLY SPENT {'SINCE' if hit.spent_on <= on else 'FROM'} {hit.spent_on}")
        standing = bwbxml.standing(hit.status, hit.in_force_from, on)
        if standing == 'nogniet':
            parts.append('NOT YET IN FORCE' + (f', STARTS {hit.in_force_from}' if hit.in_force_from else ''))
        elif standing == 'started':
            parts.append(f'MARKED NOT YET IN FORCE IN THIS TEXT, WHICH GIVES {hit.in_force_from} AS ITS START')
        if hit.valid_from > on:
            parts.append(f'APPLIES FROM {hit.valid_from}')
        parts.append(hit.snippet)
        lines.append(' | '.join(parts))
    return '\n'.join(lines)


def _install(name, args):
    try:
        install = importlib.import_module('install')
    except ModuleNotFoundError as exc:
        if exc.name != 'install':
            raise
        return 'the law installer is not installed yet'
    action = install.setup if name == 'setup_law' else install.update
    result = action(args, store.data_dir())
    store.reset()
    return result


def _base_document():
    base = Path(__file__).resolve().parents[1] / 'base' / 'base.docx'
    try:
        published = casa_handoff.publish('law', 'base.docx', src=str(base))
    except casa_handoff.HandoffError as exc:
        return f'Not done: {exc}'
    return (f"{published['path']}\n"
            "Give this path to a Word-file tool as its base file for an empty body, page layout, "
            "styles, numbering lists named clauses and recitals, a footer with page number and page count, "
            "and an empty header line.")


def _execute(name, args, db, on, today):
    if db is None and name in ('law_info', 'search_law'):
        return 'the law store is not installed; ask for setup_law'
    if name == 'law_info':
        info = db.info
        return (f'snapshot {info.snapshot_date}, built {info.built_at}; {info.regulations} regulations, '
                f'{info.versions} versions, {info.units} units; official texts checked against {official.HOST}')
    if name == 'search_law':
        return _search(db, args, on)
    common = dict(regulation=args['regulation'], on=on, today=today, now=datetime.now(timezone.utc))
    if name == 'get_article':
        return read.get_article(db, **common, article=args.get('article'), stam_id=args.get('stam_id'),
                                through=args.get('through'), offset=args.get('offset', 0), same=args.get('same'))
    return read.get_regulation(db, **common, part=args.get('part'), after=args.get('after'), same=args.get('same'))


def _spec(properties, required=()):
    return {'type': 'object', 'properties': properties, 'required': list(required)}

S = {'type': 'string'}
TOOLS = {
    'base_document': _spec({}),
    'search_law': _spec({'query': S, 'kind': S, 'authority': S, 'date': S, 'upcoming': {'type': 'boolean'}, 'limit': {'type': 'integer', 'minimum': 1, 'maximum': 8}}, ['query']),
    'get_article': _spec({'regulation': S, 'article': S, 'stam_id': S, 'through': S, 'date': S, 'offset': {'type': 'integer', 'minimum': 0}, 'same': S}, ['regulation']),
    'get_regulation': _spec({'regulation': S, 'date': S, 'part': S, 'after': S, 'same': S}, ['regulation']),
    'law_info': _spec({}), 'update_law': _spec({'install': {'type': 'boolean'}}), 'setup_law': _spec({}),
}


def _tool_defs():
    return [{'name': name, 'description': f'Law: {name}', 'inputSchema': spec} for name, spec in TOOLS.items()]


def _valid_arguments(spec, args):
    if not isinstance(args, dict) or any(k not in args for k in spec['required']):
        return False
    types = {'string': str, 'boolean': bool, 'integer': int}
    for key, value in args.items():
        prop = spec['properties'].get(key)
        if prop is None or type(value) is not types[prop['type']]:
            return False
        if isinstance(value, str) and key != 'date' and not value.strip():
            return False
        if 'minimum' in prop and value < prop['minimum']:
            return False
        if 'maximum' in prop and value > prop['maximum']:
            return False
    return True


def _tool_call_result(params):
    name = params.get('name', '')
    args = params.get('arguments', {})
    source = 'law_store: not used' if name == 'base_document' else None

    def finish(message, error=False):
        if name == 'search_law':
            message += '\n' + SEARCH_NOTE
        line = source if source is not None else _store_state()[1]
        return f'{message}\n{line}', error

    try:
        if not isinstance(name, str) or name not in TOOLS:
            return finish(f'unknown tool {str(name)[:120]!r}', True)
        if not _valid_arguments(TOOLS[name], args):
            return finish(f'invalid arguments for {name!r}', True)
        if name == 'base_document':
            return finish(_base_document())
        today = on = _today()
        if 'date' in args:
            try:
                on = date.fromisoformat(args['date'])
            except ValueError:
                return finish('date must be YYYY-MM-DD')
            if on.isoformat() != args['date']:
                return finish('date must be YYYY-MM-DD')

        if name == 'search_law' and not any(c.isalnum() for c in args['query']):
            return finish('the query holds no word to search for')
        if name in ('setup_law', 'update_law'):
            # Setup must be able to replace a damaged store. Report the resulting snapshot.
            message = _install(name, args)
        else:
            db, source, failure = _store_state()
            message = failure or _execute(name, args, db, on, today)
    except _STORE_ERRORS as exc:
        _, source, message = _store_state(exc)
    except RecursionError:
        raise
    except Exception as exc:
        return finish(f'tool error: {reason(exc)}', True)
    return finish(message)


def _handle(req) -> dict | None:
    # Valid JSON that isn't an object (null, [], "x", 5, ...) is an
    # invalid request; id is unknowable, so it is reported as null.
    if not isinstance(req, dict):
        return {"jsonrpc": "2.0", "id": None,
                "error": {"code": -32600, "message": "invalid request"}}

    has_id = "id" in req
    rid = req.get("id")

    # Validate the request shape BEFORE the notification check. A
    # request with a missing or non-string "method" is malformed — not a
    # notification, even if it also happens to lack an "id" — so it always
    # gets a response (id=null when the id is unknowable/absent).
    method = req.get("method")
    if not isinstance(method, str):
        return {"jsonrpc": "2.0", "id": rid if has_id else None,
                "error": {"code": -32600, "message": "invalid request"}}

    # A JSON-RPC notification is a well-formed request object without an
    # "id" member — it must never receive a response, no matter the method.
    version = req.get("jsonrpc")
    if version != "2.0":
        if not has_id:
            return None  # notification with a bad version: ignore silently
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": -32600, "message": "invalid jsonrpc version"}}

    params = req.get("params")
    if not isinstance(params, dict):  # params:null (or any non-object) -> {}
        params = {}

    if method == "initialize":
        if not has_id:
            return None
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersion": params.get("protocolVersion", "2025-06-18"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "law", "version": "1.0.0"}}}
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        if not has_id:
            return None
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": _tool_defs()}}
    if method == "tools/call":
        text, is_error = _tool_call_result(params)
        if not has_id:
            return None
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "content": [{"type": "text", "text": text}], "isError": is_error}}
    if has_id:
        return {"jsonrpc": "2.0", "id": rid, "error": {
            "code": -32601,
            "message": f"unknown method {str(method)[:120]}"}}
    return None


def _reject_json_constant(name: str):
    """json.loads accepts the non-standard JSON extension constants
    NaN/Infinity/-Infinity by default; reject them as a parse error instead
    of silently admitting non-standard JSON."""
    raise ValueError(f"non-standard JSON constant: {name}")


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            parsed = json.loads(line, parse_constant=_reject_json_constant)
            resp = _handle(parsed)
            if resp is None:
                continue
            output = json.dumps(resp)
        except (ValueError, RecursionError) as exc:
            output = json.dumps({"jsonrpc": "2.0", "id": None,
                                 "error": {"code": -32700, "message": reason(exc)}})
        except Exception as exc:  # noqa: BLE001 -- never crash the stdio loop
            output = json.dumps({"jsonrpc": "2.0", "id": None,
                                 "error": {"code": -32603, "message": reason(exc)}})
        sys.stdout.write(output + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
