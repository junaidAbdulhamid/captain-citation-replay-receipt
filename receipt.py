"""Offline citation/version consistency checks for an application-owned export."""
import argparse
import json
import sys
from pathlib import Path


def fail(message):
    raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            fail(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def keys(obj, required):
    if not isinstance(obj, dict) or set(obj) != set(required.split()):
        fail(f"expected keys: {required}")


def token(value):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        fail("expected nonempty trimmed string")
    return value


def lines(value):
    if not isinstance(value, list) or not value:
        fail("expected nonempty line list")
    for line in value:
        if not isinstance(line, str) or "\n" in line or "\r" in line:
            fail("expected single-line source text")
    if not any(line.strip() for line in value):
        fail("expected some nonblank source text")
    return value


def evaluate(bundle):
    keys(bundle, "documents citations")
    if not isinstance(bundle["documents"], list) or not bundle["documents"]:
        fail("expected nonempty documents list")
    if not isinstance(bundle["citations"], list) or not bundle["citations"]:
        fail("expected nonempty citations list")
    documents = {}
    paths = set()
    for d in bundle["documents"]:
        keys(d, "document_id path current_revision revisions")
        doc_id, path, current = map(token, (d["document_id"], d["path"], d["current_revision"]))
        if doc_id in documents or path in paths:
            fail("duplicate document ID or path")
        if not isinstance(d["revisions"], dict) or current not in d["revisions"]:
            fail("current revision missing from document")
        for revision, content in d["revisions"].items():
            token(revision)
            lines(content)
        documents[doc_id] = d
        paths.add(path)

    results = []
    citation_ids = set()
    for c in bundle["citations"]:
        keys(c, "id expected_document_id expected_path mode snapshot_revision source")
        cid, doc_id, path, mode = map(
            token, (c["id"], c["expected_document_id"], c["expected_path"], c["mode"])
        )
        if cid in citation_ids:
            fail("duplicate citation ID")
        citation_ids.add(cid)
        if mode == "live":
            if c["snapshot_revision"] is not None:
                fail("live mode must have null snapshot revision")
        elif mode == "snapshot":
            token(c["snapshot_revision"])
        else:
            fail("unsupported mode")

        source = c["source"]
        keys(source, "document_id path revision start_line quote_lines")
        source_id, source_path = map(token, (source["document_id"], source["path"]))
        rev = source["revision"]
        if rev is not None:
            token(rev)
        line = source["start_line"]
        if type(line) is not int or line < 1:
            fail("start_line must be a positive integer")
        quote = lines(source["quote_lines"])
        d = documents.get(doc_id)
        expected = c["snapshot_revision"] if mode == "snapshot" else (
            d["current_revision"] if d else None
        )

        if d is None or d["path"] != path:
            status, reason = "REVIEW", "target_not_in_manifest"
        elif source_id != doc_id or source_path != path:
            status, reason = "BLOCK", "wrong_source_identity"
        elif expected not in d["revisions"]:
            status, reason = "REVIEW", "expected_revision_unavailable"
        elif rev is None:
            status, reason = "REVIEW", "missing_source_revision"
        elif rev not in d["revisions"]:
            status, reason = "REVIEW", "unknown_source_revision"
        elif rev != expected:
            status, reason = "BLOCK", "wrong_revision_for_mode"
        elif d["revisions"][rev][line - 1:line - 1 + len(quote)] != quote:
            status, reason = "BLOCK", "quote_does_not_match_at_line"
        else:
            status, reason = "PASS", "verified_source_lines"

        results.append({"id": cid, "mode": mode, "status": status, "reason": reason,
                        "expected_revision": expected, "cited_revision": rev})

    counts = {status: sum(row["status"] == status for row in results)
              for status in ("PASS", "BLOCK", "REVIEW")}
    overall = "BLOCK" if counts["BLOCK"] else "REVIEW" if counts["REVIEW"] else "PASS"
    return {"overall": overall, "counts": counts, "citations": results}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    args = parser.parse_args(argv)
    try:
        with args.bundle.open(encoding="utf-8") as stream:
            report = evaluate(json.load(stream, object_pairs_hook=unique))
    except (OSError, ValueError) as exc:
        print(f"Invalid bundle: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=True))
    return 0 if report["overall"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
