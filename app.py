import os
import uuid
import json
import hashlib
from datetime import datetime
from functools import wraps

from flask import (
    Flask, render_template, request, redirect, url_for,
    jsonify, send_from_directory, session, abort
)
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__, template_folder=".", static_folder=".", static_url_path="/static")
app.secret_key = os.environ.get("SECRET_KEY", "docvault-dev-secret-2024")

# ── Config ──────────────────────────────────────────────────────────────────
BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
DATA_FILE  = os.path.join(BASE_DIR, "data.json")
MAX_FILES  = 20
MAX_SIZE   = 200 * 1024 * 1024   # 200 MB per bundle

ALLOWED_EXT = set()   # empty = all types accepted

os.makedirs(UPLOAD_DIR, exist_ok=True)

# ── Helpers: persistent JSON store ─────────────────────────────────────────
def load_data():
    if not os.path.exists(DATA_FILE):
        return {"authors": {}, "bundles": {}}
    with open(DATA_FILE, "r") as f:
        return json.load(f)

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)

def hash_passkey(pk):
    return hashlib.sha256(pk.encode()).hexdigest()

def get_author_id_by_bundle(bundle_id):
    data = load_data()
    for aid, author in data["authors"].items():
        if bundle_id in author.get("bundles", []):
            return aid
    return None

# ── Routes: public / user side ──────────────────────────────────────────────
@app.route("/")
def index():
    data = load_data()
    authors = []
    for aid, a in data["authors"].items():
        bundle_count = len(a.get("bundles", []))
        authors.append({
            "id": aid,
            "name": a["name"],
            "bio": a.get("bio", ""),
            "bundle_count": bundle_count,
            "created": a.get("created", "")
        })
    authors.sort(key=lambda x: x["created"], reverse=True)
    return render_template("index.html", authors=authors)

@app.route("/author/<author_id>")
def author_page(author_id):
    data = load_data()
    author = data["authors"].get(author_id)
    if not author:
        abort(404)

    bundles = []
    for bid in author.get("bundles", []):
        b = data["bundles"].get(bid)
        if b:
            bundles.append({
                "id": bid,
                "title": b["title"],
                "description": b.get("description", ""),
                "file_count": len(b.get("files", [])),
                "created": b.get("created", ""),
                "size_label": b.get("size_label", "")
            })
    bundles.sort(key=lambda x: x["created"], reverse=True)
    return render_template("author.html", author=author, author_id=author_id, bundles=bundles)

@app.route("/bundle/<bundle_id>")
def bundle_page(bundle_id):
    data = load_data()
    bundle = data["bundles"].get(bundle_id)
    if not bundle:
        abort(404)
    author_id = get_author_id_by_bundle(bundle_id)
    author = data["authors"].get(author_id, {})
    return render_template("bundle.html", bundle=bundle, bundle_id=bundle_id,
                           author=author, author_id=author_id)

@app.route("/api/verify-passkey", methods=["POST"])
def verify_passkey():
    payload = request.get_json()
    bundle_id = payload.get("bundle_id")
    passkey   = payload.get("passkey", "")

    data   = load_data()
    bundle = data["bundles"].get(bundle_id)
    if not bundle:
        return jsonify({"ok": False, "msg": "Bundle not found"}), 404

    if bundle.get("passkey_hash") and \
       hash_passkey(passkey) != bundle["passkey_hash"]:
        return jsonify({"ok": False, "msg": "Incorrect passkey"}), 403

    # Store unlock in session
    session.setdefault("unlocked", [])
    if bundle_id not in session["unlocked"]:
        session["unlocked"] = session["unlocked"] + [bundle_id]

    files = [{"name": f["original_name"], "id": f["id"]} for f in bundle.get("files", [])]
    return jsonify({"ok": True, "files": files})

@app.route("/download/<bundle_id>/<file_id>")
def download_file(bundle_id, file_id):
    unlocked = session.get("unlocked", [])
    data     = load_data()
    bundle   = data["bundles"].get(bundle_id)
    if not bundle:
        abort(404)

    # If bundle has passkey, must be unlocked
    if bundle.get("passkey_hash") and bundle_id not in unlocked:
        abort(403)

    for f in bundle.get("files", []):
        if f["id"] == file_id:
            bundle_dir = os.path.join(UPLOAD_DIR, bundle_id)
            return send_from_directory(bundle_dir, f["stored_name"],
                                       as_attachment=True,
                                       download_name=f["original_name"])
    abort(404)

# ── Routes: author / upload side ────────────────────────────────────────────
@app.route("/upload", methods=["GET"])
def upload_page():
    return render_template("upload.html")

@app.route("/upload", methods=["POST"])
def do_upload():
    data = load_data()

    # ── Author info ──
    author_name = request.form.get("author_name", "").strip()
    author_bio  = request.form.get("author_bio", "").strip()
    author_id   = request.form.get("author_id", "").strip()  # existing author

    if not author_name:
        return jsonify({"ok": False, "msg": "Author name is required"}), 400

    # Resolve or create author
    if not author_id:
        # Check if name already exists
        for aid, a in data["authors"].items():
            if a["name"].lower() == author_name.lower():
                author_id = aid
                break
        if not author_id:
            author_id = str(uuid.uuid4())[:8]
            data["authors"][author_id] = {
                "name": author_name,
                "bio": author_bio,
                "bundles": [],
                "created": datetime.utcnow().isoformat()
            }

    # ── Bundle info ──
    title       = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    passkey     = request.form.get("passkey", "").strip()

    if not title:
        return jsonify({"ok": False, "msg": "Bundle title is required"}), 400

    files = request.files.getlist("files")
    if not files or all(f.filename == "" for f in files):
        return jsonify({"ok": False, "msg": "No files uploaded"}), 400

    if len(files) > MAX_FILES:
        return jsonify({"ok": False, "msg": f"Max {MAX_FILES} files allowed"}), 400

    # ── Save files ──
    bundle_id  = str(uuid.uuid4())[:10]
    bundle_dir = os.path.join(UPLOAD_DIR, bundle_id)
    os.makedirs(bundle_dir, exist_ok=True)

    saved_files = []
    total_size  = 0

    for f in files:
        if f.filename == "":
            continue
        original_name = secure_filename(f.filename)
        file_id       = str(uuid.uuid4())[:8]
        ext           = os.path.splitext(original_name)[1]
        stored_name   = f"{file_id}{ext}"
        save_path     = os.path.join(bundle_dir, stored_name)
        f.save(save_path)
        size = os.path.getsize(save_path)
        total_size += size
        saved_files.append({
            "id": file_id,
            "original_name": original_name,
            "stored_name": stored_name,
            "size": size
        })

    def fmt_size(b):
        if b < 1024: return f"{b} B"
        if b < 1024**2: return f"{b/1024:.1f} KB"
        return f"{b/1024**2:.1f} MB"

    bundle = {
        "title": title,
        "description": description,
        "passkey_hash": hash_passkey(passkey) if passkey else "",
        "files": saved_files,
        "created": datetime.utcnow().isoformat(),
        "size_label": fmt_size(total_size)
    }

    data["bundles"][bundle_id] = bundle
    data["authors"][author_id]["bundles"].append(bundle_id)
    save_data(data)

    author_url = url_for("author_page", author_id=author_id, _external=True)
    return jsonify({
        "ok": True,
        "author_id": author_id,
        "bundle_id": bundle_id,
        "author_url": author_url,
        "file_count": len(saved_files)
    })

@app.route("/api/authors")
def api_authors():
    data = load_data()
    result = []
    for aid, a in data["authors"].items():
        result.append({"id": aid, "name": a["name"]})
    return jsonify(result)

# ── 404 ──────────────────────────────────────────────────────────────────────
@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
