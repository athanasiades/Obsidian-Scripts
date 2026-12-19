"""
export_reader.py
================
Reads a NetSuite "Export - Microsoft Excel" file in whatever form it arrives:
SpreadsheetML XML, a genuine .xlsx, a binary .xls, an HTML table saved as .xls,
UTF-16 text, or delimited text. Shared by Step 4 (forecast export) and the
Work Orders logic (PO monitoring export).

    rows, fmt = read_rows(path)       # list of lists, header row included
"""

import re
import xml.etree.ElementTree as ET   # built-in - lxml is not available on Windows here
from io import StringIO

import pandas as pd

OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

_NS  = "urn:schemas-microsoft-com:office:spreadsheet"
_ROW = f"{{{_NS}}}Row"
_CEL = f"{{{_NS}}}Cell"
_DAT = f"{{{_NS}}}Data"
_IDX = f"{{{_NS}}}Index"


def decode_bytes(data):
    """Decode export bytes, honouring BOMs and UTF-16 without one."""
    if data[:3] == b"\xef\xbb\xbf":
        return data[3:].decode("utf-8", "replace")
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    if len(data) > 4 and data[1:2] == b"\x00" and data[3:4] == b"\x00":
        return data.decode("utf-16-le", "replace")
    if len(data) > 4 and data[0:1] == b"\x00" and data[2:3] == b"\x00":
        return data.decode("utf-16-be", "replace")
    return data.decode("utf-8", "replace")


def sniff_format(data):
    """Return one of: xls-binary, xlsx, spreadsheetml, html, delimited, unknown."""
    if data[:8] == OLE2_MAGIC:
        return "xls-binary"
    if data[:2] == b"PK":
        return "xlsx"

    text  = decode_bytes(data[:8192])
    head  = text.lstrip()
    lower = head[:2048].lower()

    if "urn:schemas-microsoft-com:office:spreadsheet" in lower:
        return "spreadsheetml"
    if lower.startswith("<?xml") and "<workbook" in lower:
        return "spreadsheetml"
    if (lower.startswith("<!doctype html") or lower.startswith("<html")
            or "<table" in lower):
        return "html"
    if lower.startswith("<?xml") or lower.startswith("<"):
        return "spreadsheetml"

    first = head.split("\n", 1)[0]
    if "\t" in first or "," in first:
        return "delimited"
    return "unknown"


def _rows_from_spreadsheetml(data):
    text = decode_bytes(data).lstrip()
    text = re.sub(r"^<\?xml[^>]*\?>", "", text, count=1).lstrip()
    root = ET.fromstring(text.encode("utf-8"))

    rows = []
    for row in root.findall(f".//{_ROW}"):
        cells = {}
        col = 1
        for c in row.findall(_CEL):
            idx = c.get(_IDX)
            if idx:
                col = int(idx)
            d = c.find(_DAT)
            cells[col] = d.text if d is not None else None
            col += 1
        width = max(cells) if cells else 0
        rows.append([cells.get(i) for i in range(1, width + 1)])
    return rows


def _rows_from_html(data):
    tables = pd.read_html(StringIO(decode_bytes(data)))
    if not tables:
        raise ValueError("HTML export contained no tables.")
    table = max(tables, key=lambda t: t.shape[0] * t.shape[1])
    rows  = [list(table.columns)]
    rows += table.astype(object).where(pd.notna(table), None).values.tolist()
    return rows


def _rows_from_workbook(path, engine=None):
    frame = pd.read_excel(path, sheet_name=0, header=None, engine=engine)
    return frame.astype(object).where(pd.notna(frame), None).values.tolist()


def _rows_from_delimited(data):
    text = decode_bytes(data)
    sep  = "\t" if "\t" in text.split("\n", 1)[0] else ","
    frame = pd.read_csv(StringIO(text), sep=sep, header=None, dtype=object)
    return frame.where(pd.notna(frame), None).values.tolist()


def read_rows(filepath, min_width=0):
    """
    Return (rows, format_name). Rows are padded to a common width (never
    truncated); row 0 is whatever the file starts with.
    """
    with open(filepath, "rb") as fh:
        data = fh.read()
    if not data:
        raise ValueError("File is empty - the export did not download.")

    fmt = sniff_format(data)
    if fmt == "spreadsheetml":
        rows = _rows_from_spreadsheetml(data)
    elif fmt == "html":
        rows = _rows_from_html(data)
    elif fmt == "xlsx":
        rows = _rows_from_workbook(filepath, engine="openpyxl")
    elif fmt == "xls-binary":
        last = None
        for engine in ("calamine", "xlrd", None):
            try:
                rows = _rows_from_workbook(filepath, engine=engine)
                break
            except Exception as exc:                          # noqa: BLE001
                last = exc
        else:
            raise ValueError(
                "This is a real binary .xls. Install a reader with "
                f"'pip install python-calamine' and retry. ({last})"
            )
    elif fmt == "delimited":
        rows = _rows_from_delimited(data)
    else:
        preview = decode_bytes(data[:200]).replace("\n", " ")[:160]
        raise ValueError(f"Unrecognised export format. First bytes: {preview!r}")

    width = max(min_width, max((len(r) for r in rows), default=0))
    out = []
    for row in rows:
        row = list(row)
        row += [None] * (width - len(row))
        out.append(row)
    return out, fmt


def normalise_header(value):
    """'Project #' -> 'project';  'Baseline Hrs.' -> 'baselinehrs'."""
    if value is None:
        return ""
    return re.sub(r"[^a-z0-9]", "", str(value).strip().lower())
