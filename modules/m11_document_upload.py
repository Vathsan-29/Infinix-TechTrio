"""Module 11: Document Upload (Phase 6: required-documents checklist & server-side enforcement).

Students upload only documents required by open scholarships they are eligible for
or active (non-final) applications. Replacing an already uploaded document stays allowed.
"""
import os
import sqlite3
import uuid
from flask import Blueprint, request, jsonify, current_app, send_file
from werkzeug.utils import secure_filename
from common.auth_utils import login_required, current_user, current_user_id
from common.constants import DOC_TYPES, DOC_LABELS
from common.db import get_db
from common.eligibility import match_all
from common.logger import log_event
from common.workflow import now_iso, document_checklist, can_delete_document, ACTIVE_STATUSES

bp = Blueprint("upload", __name__, url_prefix="/api/documents")

# extension -> (mime, accepted file signatures)
FILE_TYPES = {
    "pdf": ("application/pdf", (b"%PDF",)),
    "png": ("image/png", (b"\x89PNG\r\n\x1a\n",)),
    "jpg": ("image/jpeg", (b"\xff\xd8\xff",)),
    "jpeg": ("image/jpeg", (b"\xff\xd8\xff",)),
}
INLINE_SAFE_MIMES = {"application/pdf", "image/png", "image/jpeg"}


def _friendly_label(doc_type):
    return DOC_LABELS.get(doc_type, doc_type.replace("_", " ").title())


def serialize_doc(d, db=None):
    can_del, del_reason = (can_delete_document(db, d["user_id"], d) if db is not None
                           else (d["status"] != "Verified", None))
    return {
        "id": d["id"], "doc_type": d["doc_type"], "label": _friendly_label(d["doc_type"]),
        "filename": d["original_name"], "mime_type": d["mime_type"], "size_bytes": d["size_bytes"],
        "status": d["status"], "remarks": d["remarks"] or "", "uploaded_at": d["uploaded_at"],
        "can_delete": can_del, "delete_blocked_reason": del_reason,
    }


def doc_path(row):
    return os.path.join(current_app.config["UPLOAD_FOLDER"], str(row["user_id"]), row["stored_name"])


def remove_file(row):
    try:
        os.remove(doc_path(row))
    except FileNotFoundError:
        pass


def compute_student_requirements(db, uid):
    """Union of required doc_types across open eligible scholarships or non-final applications."""
    matches = match_all(db, uid)
    needed_map = {}  # doc_type -> set of scholarship names

    # 1. Open active scholarships where student is eligible
    eligible_sids = {m["scholarship_id"]: m["name"] for m in matches if m["eligible"]}
    # 2. Scholarships where student has a non-final application (Submitted / Under Review)
    active_apps = db.execute(
        """SELECT a.scholarship_id, s.name
           FROM applications a JOIN scholarships s ON s.id=a.scholarship_id
           WHERE a.user_id=? AND a.status IN (?,?)""",
        (uid, *ACTIVE_STATUSES),
    ).fetchall()
    for r in active_apps:
        eligible_sids[r["scholarship_id"]] = r["name"]

    if eligible_sids:
        placeholders = ",".join("?" for _ in eligible_sids)
        rows = db.execute(
            f"SELECT scholarship_id, doc_type FROM scholarship_documents WHERE scholarship_id IN ({placeholders}) ORDER BY doc_type",
            list(eligible_sids.keys()),
        ).fetchall()
        for r in rows:
            needed_map.setdefault(r["doc_type"], set()).add(eligible_sids[r["scholarship_id"]])

    # Load student's existing uploaded docs
    existing_docs = {
        r["doc_type"]: r for r in db.execute("SELECT * FROM documents WHERE user_id=?", (uid,)).fetchall()
    }

    items = []
    for doc_type in sorted(needed_map.keys()):
        d = existing_docs.get(doc_type)
        if d:
            can_del, del_reason = can_delete_document(db, uid, d)
            items.append({
                "doc_type": doc_type,
                "label": _friendly_label(doc_type),
                "needed_for": sorted(needed_map[doc_type]),
                "uploaded": True,
                "document_id": d["id"],
                "filename": d["original_name"],
                "mime_type": d["mime_type"],
                "size_bytes": d["size_bytes"],
                "status": d["status"],
                "remarks": d["remarks"] or "",
                "uploaded_at": d["uploaded_at"],
                "can_delete": can_del,
                "delete_blocked_reason": del_reason,
            })
        else:
            items.append({
                "doc_type": doc_type,
                "label": _friendly_label(doc_type),
                "needed_for": sorted(needed_map[doc_type]),
                "uploaded": False,
                "document_id": None,
                "filename": None,
                "mime_type": None,
                "size_bytes": None,
                "status": "Missing",
                "remarks": "",
                "uploaded_at": None,
                "can_delete": False,
                "delete_blocked_reason": None,
            })
    return items, set(needed_map.keys())


@bp.get("/requirements")
@login_required
def document_requirements():
    db = get_db()
    items, _ = compute_student_requirements(db, current_user_id())
    return jsonify(items)


@bp.post("")
@login_required
def upload_document():
    """multipart/form-data: doc_type (text) + file."""
    uid = current_user_id()
    doc_type = (request.form.get("doc_type") or "").strip().lower().replace(" ", "_")
    f = request.files.get("file")
    if not doc_type:
        return jsonify(error="doc_type is required (e.g. marksheet)"), 400
    if doc_type not in DOC_TYPES:
        return jsonify(error=f"doc_type must be one of {sorted(DOC_TYPES)}"), 400

    db = get_db()
    old = db.execute("SELECT * FROM documents WHERE user_id=? AND doc_type=?", (uid, doc_type)).fetchone()
    # Phase 6 (R9): reject non-required doc_type unless replacing an already uploaded document
    if not old:
        _, required_set = compute_student_requirements(db, uid)
        if doc_type not in required_set:
            return jsonify(
                error=f"'{_friendly_label(doc_type)}' is not required by any scholarship you qualify for or have applied to.",
                code="doc_type_not_required",
            ), 403

    if f is None or not f.filename:
        return jsonify(error="No file provided"), 400
    original = secure_filename(f.filename) or "document"
    ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if ext not in FILE_TYPES:
        return jsonify(error=f"Only {', '.join(sorted(FILE_TYPES))} files are allowed"), 400
    limit = current_app.config["MAX_DOCUMENT_BYTES"]
    data = f.read(limit + 1)
    if not data:
        return jsonify(error="File is empty"), 400
    if len(data) > limit:
        return jsonify(error=f"File exceeds the {limit // (1024 * 1024)} MB limit"), 400
    mime, sigs = FILE_TYPES[ext]
    if not any(data.startswith(s) for s in sigs):
        return jsonify(error=f"Content does not look like a real .{ext} file"), 400

    folder = os.path.join(current_app.config["UPLOAD_FOLDER"], str(uid))
    os.makedirs(folder, exist_ok=True)
    stored = f"{doc_type}_{uuid.uuid4().hex[:8]}.{ext}"
    full = os.path.join(folder, stored)
    with open(full, "wb") as fh:
        fh.write(data)

    try:
        now = now_iso()
        if old:
            db.execute("""UPDATE documents SET original_name=?, stored_name=?, mime_type=?, size_bytes=?,
                          status='Pending', remarks=NULL, uploaded_at=?, reviewed_by=NULL, reviewed_at=NULL
                          WHERE id=?""", (original, stored, mime, len(data), now, old["id"]))
            did = old["id"]
            log_event(db, "document_replaced", "document", did, f"Replaced {doc_type} ({original})")
        else:
            did = db.execute("""INSERT INTO documents(user_id,doc_type,original_name,stored_name,mime_type,size_bytes,uploaded_at)
                                VALUES (?,?,?,?,?,?,?)""", (uid, doc_type, original, stored, mime, len(data), now)).lastrowid
            log_event(db, "document_uploaded", "document", did, f"Uploaded {doc_type} ({original})")
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        if os.path.exists(full):
            os.remove(full)
        return jsonify(error="A document of this type is already being uploaded; please retry"), 409
    except Exception:
        db.rollback()
        if os.path.exists(full):
            os.remove(full)
        raise

    if old:
        remove_file(old)         # only after the DB points at the new file
    row = db.execute("SELECT * FROM documents WHERE id=?", (did,)).fetchone()
    return jsonify(message="Uploaded - awaiting verification", document=serialize_doc(row, db)), 201


@bp.get("")
@login_required
def my_documents():
    db = get_db()
    rows = db.execute("SELECT * FROM documents WHERE user_id=? ORDER BY doc_type",
                      (current_user_id(),)).fetchall()
    return jsonify([serialize_doc(r, db) for r in rows])


@bp.get("/types")
@login_required
def doc_types():
    return jsonify(sorted(DOC_TYPES))


@bp.get("/checklist/<int:sid>")
@login_required
def checklist(sid):
    """Documents a scholarship needs and this student's status for each (BUG-8 aware)."""
    db = get_db()
    user = current_user()
    s = db.execute("SELECT id, is_active FROM scholarships WHERE id=?", (sid,)).fetchone()
    if not s:
        return jsonify(error="Scholarship not found"), 404
    if not s["is_active"] and user["role"] != "admin":
        has_app = db.execute(
            "SELECT 1 FROM applications WHERE user_id=? AND scholarship_id=? LIMIT 1",
            (user["id"], sid),
        ).fetchone()
        if not has_app:
            return jsonify(error="Scholarship not found"), 404
    return jsonify(document_checklist(db, user["id"], sid))


def _serve_upload(row, force_attachment=False):
    as_att = force_attachment or (row["mime_type"] not in INLINE_SAFE_MIMES)
    resp = send_file(
        doc_path(row),
        mimetype=row["mime_type"],
        as_attachment=as_att,
        download_name=row["original_name"],
    )
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


@bp.get("/<int:did>/download")
@login_required
def download_own(did):
    row = get_db().execute("SELECT * FROM documents WHERE id=? AND user_id=?", (did, current_user_id())).fetchone()
    if row is None or not os.path.exists(doc_path(row)):
        return jsonify(error="Document not found"), 404
    return _serve_upload(row, force_attachment=True)


@bp.get("/<int:did>/view")
@login_required
def view_own(did):
    row = get_db().execute("SELECT * FROM documents WHERE id=? AND user_id=?", (did, current_user_id())).fetchone()
    if row is None or not os.path.exists(doc_path(row)):
        return jsonify(error="Document not found"), 404
    return _serve_upload(row, force_attachment=False)


@bp.delete("/<int:did>")
@login_required
def delete_document(did):
    uid = current_user_id()
    db = get_db()
    row = db.execute("SELECT * FROM documents WHERE id=? AND user_id=?", (did, uid)).fetchone()
    if row is None:
        return jsonify(error="Document not found"), 404
    allowed, reason = can_delete_document(db, uid, row)
    if not allowed:
        code = 400 if row["status"] == "Verified" else 409
        return jsonify(error=reason), code
    db.execute("DELETE FROM documents WHERE id=?", (did,))
    log_event(db, "document_deleted", "document", did, f"Deleted {row['doc_type']} ({row['original_name']})")
    db.commit()
    remove_file(row)
    return jsonify(message="Deleted")
