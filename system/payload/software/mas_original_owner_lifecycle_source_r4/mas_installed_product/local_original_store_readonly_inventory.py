"""Full readonly SQLite inventory mechanics. SOURCE_PROPOSED; no opening/adoption.

The original Source11 acquisition/readback method is the sole caller. It must
have already passed the independent before-resources checkpoint gate and hold
the same original DB, mutex and owner-lock. This function does not open files,
connect SQLite, invent table semantics, run recovery, DDL or DML. The original
owner retains/closes its resources; parser/hash observations grant nothing.
"""
import re
import struct
import sys
import types

__all__ = ("read_original_existing_store_full_inventory_source_v1",)

def _need(ok, code):
    if not ok:
        raise ValueError(code)

def _quote(name):
    _need(type(name) is str and bool(name), "INVENTORY_ACTUAL_IDENTIFIER")
    return '"' + name.replace('"', '""') + '"'

def _cell(value):
    # Preserve the SQLite API storage-class value; no business interpretation.
    if value is None:
        return ("null", b"")
    if type(value) is int:
        return ("integer", str(value).encode("ascii"))
    if type(value) is float:
        return ("real_ieee754_binary64", struct.pack(">d", value))
    if type(value) is str:
        return ("text_sqlite_decoded_utf8", value.encode("utf-8"))
    if type(value) is bytes:
        return ("blob", value)
    raise ValueError("INVENTORY_UNEXPECTED_SQLITE_VALUE_TYPE")

def _row_key(row):
    pieces = []
    for kind, raw in row:
        encoded_kind = kind.encode("ascii")
        pieces += [len(encoded_kind).to_bytes(4, "big"), encoded_kind,
                   len(raw).to_bytes(8, "big"), raw]
    return b"".join(pieces)

def read_original_existing_store_full_inventory_source_v1(*, original_store):
    module = sys.modules.get("mas_installed_product.backend.application")
    _need(type(module) is types.ModuleType, "INVENTORY_ORIGINAL_SOURCE11_MODULE")
    cls = vars(module).get("Store")
    _need(type(cls) is type and type(original_store) is cls, "INVENTORY_ORIGINAL_STORE_CLASS")
    caller = sys._getframe(1)
    method = vars(cls).get("_closed_existing_read_layout_and_checkpoint")
    opening = vars(cls).get("_open_closed_existing_no_ddl")
    constructor = vars(cls).get("__init__")
    _need(all(type(fn) is types.FunctionType and fn.__globals__ is vars(module)
              for fn in (method, opening, constructor))
          and caller.f_code is method.__code__ and caller.f_globals is vars(module)
          and caller.f_locals.get("self") is original_store
          and caller.f_back is not None and caller.f_back.f_code is opening.__code__
          and caller.f_back.f_globals is vars(module)
          and caller.f_back.f_back is not None
          and caller.f_back.f_back.f_code is constructor.__code__
          and caller.f_back.f_back.f_globals is vars(module),
          "INVENTORY_FIXED_ORIGINAL_CONSTRUCTOR_READ_CHAIN")
    values = vars(original_store)
    db, mutex, lock = values.get("_db"), values.get("_mutex"), values.get("_lock")
    ledger = values.get("_owned_resource_closes")
    _need(db is not None and mutex is not None and lock is not None
          and type(ledger) is list and len(ledger) == 2
          and ledger[0]["resource"] is db and ledger[1]["resource"] is lock
          and values.get("_close_consumed") is False,
          "INVENTORY_SAME_ORIGINAL_OPEN_RESOURCES")
    with mutex:
        _need(db.in_transaction is False, "INVENTORY_NO_BORROWED_INFLIGHT_TRANSACTION")
        begin_returned, end_returned, first, secondary = False, False, None, []
        try:
            before = (db.execute("PRAGMA data_version").fetchone()[0],
                      db.execute("PRAGMA schema_version").fetchone()[0])
            db.execute("BEGIN")
            begin_returned = True
            schema = db.execute("SELECT type,name,tbl_name,sql FROM sqlite_master "
                                "ORDER BY type,name").fetchall()
            _need(type(schema) is list and all(type(row) is tuple and len(row) == 4
                  and all(type(row[index]) is str for index in (0, 1, 2))
                  and (row[3] is None or type(row[3]) is str) for row in schema),
                  "INVENTORY_ACTUAL_SCHEMA_ROWS")
            tables = []
            for kind, name, table, sql in schema:
                if kind != "table":
                    continue
                _need(type(sql) is str and re.match(r"CREATE\s+TABLE\b", sql, re.IGNORECASE) is not None,
                      "INVENTORY_VIRTUAL_OR_UNKNOWN_TABLE_IMPLEMENTATION_NOT_QUALIFIED")
                columns = db.execute("PRAGMA table_info(" + _quote(name) + ")").fetchall()
                _need(type(columns) is list and bool(columns)
                      and all(type(row) is tuple and len(row) == 6
                              and type(row[1]) is str for row in columns),
                      "INVENTORY_ACTUAL_COLUMN_METADATA")
                names = tuple(row[1] for row in columns)
                _need(len(set(names)) == len(names), "INVENTORY_DISTINCT_ACTUAL_COLUMNS")
                rows = db.execute("SELECT " + ",".join(_quote(column) for column in names)
                                  + " FROM " + _quote(name)).fetchall()
                _need(type(rows) is list and all(type(row) is tuple and len(row) == len(names)
                                               for row in rows), "INVENTORY_COMPLETE_ACTUAL_ROWS")
                typed = tuple(sorted((tuple(_cell(cell) for cell in row) for row in rows), key=_row_key))
                tables.append((name, tuple(columns), typed))
            after = (db.execute("PRAGMA data_version").fetchone()[0],
                     db.execute("PRAGMA schema_version").fetchone()[0])
            _need(before == after, "INVENTORY_READ_SNAPSHOT_VERSION_DRIFT")
            db.execute("ROLLBACK")
            end_returned = True
        except BaseException as error:
            first = error
        finally:
            if begin_returned and not end_returned:
                try:
                    db.execute("ROLLBACK")
                    end_returned = True
                except BaseException as cleanup:
                    secondary.append(cleanup)
        if first is not None:
            values.setdefault("_closed_existing_inventory_failures", []).append(
                (first, tuple(secondary), begin_returned, end_returned))
            raise first
        _need(values.get("_db") is db and values.get("_mutex") is mutex and values.get("_lock") is lock,
              "INVENTORY_ORIGINAL_RESOURCE_REPLACEMENT")
        return (tuple(schema), tuple(tables), (begin_returned, end_returned, before, after))