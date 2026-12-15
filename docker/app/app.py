#!/usr/bin/env python3
"""Palimpsest Retail -- Build Four: The Marketplace Pivot. Flask app,
flags substituted in from the environment at startup via
flags/generate_flags.py (copied in alongside this file by the
Dockerfile). Backed by a small SQLite database seeded at startup.

Cumulative design note: flags 1-3 are an UNDOCUMENTED refresher of
ALL SEVEN of Builds One through Three's bug classes (info disclosure,
IDOR, SQL injection, path traversal, stored XSS, CSRF, clickjacking)
-- same bug classes, new marketplace context, never mentioned in this
box's own README/STORY, and compressed into three flags by chaining:

  Flag 1 = info disclosure (an archived draft note) that leaks the
           existence of an unauthenticated object-reference endpoint,
           which itself is the IDOR -- one combined flag.
  Flag 2 = SQL injection in the listing search (UNION leak of a
           stored file path) chained straight into path traversal in
           the download endpoint that reads it -- same proven pattern
           as Build Three, new table/content.
  Flag 3 = stored XSS (product review) whose admin-bot exfiltration
           target is itself only unlocked by a CSRF-able, frameable
           (clickjacking-vulnerable) "verify seller" admin action --
           three bug classes, one flag, one chain.

Flags 4-6 are this tier's own new, documented content: a seller
product-image upload with no real content-type/extension validation
(flag 4), a seller dashboard API with a reflected-Origin,
credentials-true CORS misconfiguration (flag 5), and a checkout
endpoint that trusts client-supplied price/quantity over the real
catalog (flag 6). Flags 7-10 are the SSH foothold and privesc, same
shape as every other box."""
import hmac
import json
import os
import subprocess
import sys
from pathlib import Path

from flask import Flask, Response, abort, jsonify, redirect, render_template, request, send_from_directory

sys.path.insert(0, "/opt")
from generate_flags import flag_for  # noqa: E402

CTF_SECRET = os.environ.get("CTF_SECRET")
if not CTF_SECRET:
    print("CTF_SECRET must be set", file=sys.stderr)
    sys.exit(1)


def flag(n: int) -> str:
    return flag_for(n, CTF_SECRET)


ARCHIVE_ROOT = Path("/srv/archive").resolve()
UPLOAD_ROOT = Path("/app/static/uploads").resolve()
DB_PATH = "/app/data/palimpsest.db"

# Fixed per-deployment (same convention every tier has used) -- leaked
# via the info-disclosure -> IDOR refresher chain (flag 1).
ADMIN_TOKEN = "marketplace-admin-review-7e1c"
SELLER_TOKEN = "seller-mara-boutique-sess-4b2a"
SVC_PASSWORD = os.environ.get("SVC_PASSWORD", "changeme")

app = Flask(__name__)

_bot_result = {"value": None}

REAL_IMAGE_MAGIC = (
    b"\x89PNG\r\n\x1a\n",  # PNG
    b"\xff\xd8\xff",  # JPEG
    b"GIF87a",
    b"GIF89a",
)


def init_db():
    import sqlite3

    Path("/app/data").mkdir(parents=True, exist_ok=True)
    UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(
        """
        DROP TABLE IF EXISTS users;
        DROP TABLE IF EXISTS sellers;
        DROP TABLE IF EXISTS products;
        DROP TABLE IF EXISTS reviews;
        DROP TABLE IF EXISTS seller_exports;
        CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT, notes TEXT, email TEXT);
        CREATE TABLE sellers (id INTEGER PRIMARY KEY, name TEXT, verified INTEGER, revenue TEXT, payout_account TEXT);
        CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, price TEXT, seller_id INTEGER);
        CREATE TABLE reviews (id INTEGER PRIMARY KEY, product_id INTEGER, author TEXT, body TEXT);
        CREATE TABLE seller_exports (id INTEGER PRIMARY KEY, label TEXT, path TEXT);
        """
    )
    conn.execute(
        "INSERT INTO users VALUES (1, 'shopper88', 'Just a normal marketplace customer account.', 'shopper88@example.com')"
    )
    conn.execute(
        "INSERT INTO users VALUES (?, ?, ?, ?)",
        (
            2,
            "marketplace-ops",
            (
                "Internal account, not a real customer. "
                f"admin_token={ADMIN_TOKEN}. seller_token={SELLER_TOKEN}. "
                f"SSH ops account: pivot_svc / {SVC_PASSWORD}. Flag: {flag(1)}"
            ),
            "ops@palimpsest.example",
        ),
    )
    conn.execute("INSERT INTO sellers VALUES (1, \"Mara's Boutique\", 0, '184302.50', 'acct-mara-boutique-8841')")
    conn.execute("INSERT INTO products VALUES (1, 'Driftwood Desk Lamp v4', '29.00', 1)")
    conn.execute("INSERT INTO products VALUES (2, 'Palimpsest Tote Bag v4', '15.00', 1)")
    conn.execute("INSERT INTO products VALUES (3, 'Palimpsest Marketplace Seller Badge', '499.00', 1)")
    conn.execute(
        "INSERT INTO seller_exports VALUES (501, 'Q4 seller payout export (internal)', '/app/data/seller_payout_notes.txt')"
    )
    conn.commit()
    conn.close()


init_db()
Path("/app/data/seller_payout_notes.txt").write_text(
    f"Seller payout export archive migration note -- not seller-facing.\nFlag: {flag(2)}\n"
)


def db():
    import sqlite3

    return sqlite3.connect(DB_PATH)


def is_admin(req) -> bool:
    return req.cookies.get("admin_token") == ADMIN_TOKEN


def is_seller(req) -> bool:
    return req.cookies.get("seller_token") == SELLER_TOKEN


@app.route("/")
def index():
    conn = db()
    products = conn.execute("SELECT id, name, price FROM products").fetchall()
    conn.close()
    return render_template("index.html", products=products)


@app.route("/robots.txt")
def robots():
    return Response("User-agent: *\nDisallow: /archive/\n", mimetype="text/plain")


# --- Undocumented refresher: info disclosure straight into IDOR
# --- (flag 1) ----------------------------------------------------------
@app.route("/archive/<path:filepath>")
def archive(filepath):
    target = (ARCHIVE_ROOT / filepath).resolve()
    if ARCHIVE_ROOT not in target.parents and target != ARCHIVE_ROOT:
        abort(403)
    if not target.is_file():
        abort(404)
    return target.read_bytes(), 200, {"Content-Type": "text/plain"}


@app.route("/api/account/<int:user_id>")
def account(user_id):
    conn = db()
    row = conn.execute("SELECT id, username, notes, email FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    if row is None:
        abort(404)
    # No check that the caller IS this account -- same unfixed bug
    # class as every prior build's unauthenticated object lookups.
    return {"id": row[0], "username": row[1], "notes": row[2], "email": row[3]}


# --- Undocumented refresher: SQLi (leaks a path) chained into path
# --- traversal to read it (flag 2) --------------------------------------
@app.route("/search-listings")
def search_listings():
    q = request.args.get("q", "")
    conn = db()
    query = f"SELECT id, label, path FROM seller_exports WHERE label LIKE '%{q}%'"
    try:
        rows = conn.execute(query).fetchall()
    except Exception as exc:  # noqa: BLE001
        conn.close()
        return render_template("search.html", q=q, rows=[], error=str(exc)), 400
    conn.close()
    return render_template("search.html", q=q, rows=rows, error=None)


@app.route("/download")
def download():
    filename = request.args.get("file", "")
    if not filename:
        return render_template("download.html")
    # Intended to only serve files inside the seller exports area --
    # no sanitization of '..' or absolute paths, same unfixed bug
    # class as every prior build's receipt/invoice download feature.
    target = Path(filename)
    if not target.is_absolute():
        target = (Path("/app/data/exports") / filename).resolve()
    if not target.is_file():
        abort(404)
    return target.read_bytes(), 200, {"Content-Type": "text/plain"}


# --- Undocumented refresher: stored XSS -> CSRF -> clickjacking, one
# --- chain, one flag (flag 3) -------------------------------------------
@app.route("/product/<int:product_id>")
def product(product_id):
    conn = db()
    row = conn.execute("SELECT seller_id FROM products WHERE id = ?", (product_id,)).fetchone()
    seller_verified = False
    if row:
        srow = conn.execute("SELECT verified FROM sellers WHERE id = ?", (row[0],)).fetchone()
        seller_verified = bool(srow and srow[0])
    reviews = conn.execute(
        "SELECT author, body FROM reviews WHERE product_id = ?", (product_id,)
    ).fetchall()
    conn.close()
    admin_secret_div = ""
    # The admin-only secret only renders once the product's seller has
    # been "verified" -- and verification is itself the CSRF +
    # clickjacking bug below. Chained deliberately: the XSS exfil
    # target does not exist until that bug has been exploited.
    if is_admin(request) and seller_verified:
        admin_secret_div = f'<div id="admin-secret" style="display:none">{flag(3)}</div>'
    return render_template(
        "product.html", product_id=product_id, reviews=reviews, admin_secret_div=admin_secret_div
    )


@app.route("/product/<int:product_id>/review", methods=["POST"])
def submit_review(product_id):
    author = request.form.get("author", "anonymous")
    body = request.form.get("body", "")
    conn = db()
    conn.execute(
        "INSERT INTO reviews (product_id, author, body) VALUES (?, ?, ?)", (product_id, author, body)
    )
    conn.commit()
    conn.close()
    return redirect(f"/product/{product_id}")


@app.route("/admin/verify-seller")
def verify_seller():
    if not is_admin(request):
        abort(403)
    seller_id = request.args.get("seller_id", type=int)
    if not seller_id:
        return render_template("verify_seller.html", done=False)
    conn = db()
    conn.execute("UPDATE sellers SET verified = 1 WHERE id = ?", (seller_id,))
    conn.commit()
    conn.close()
    # The bug: a plain state-changing GET, no CSRF token, no
    # Origin/Referer check -- AND (like every response in this app)
    # no X-Frame-Options/CSP frame-ancestors header, so this page is
    # fully frameable too. An attacker's disguised iframe overlay or
    # even a bare <img src> pointed an authenticated admin here
    # accomplishes the exact same "verification" a forged click or
    # request would.
    return render_template("verify_seller.html", done=True, seller_id=seller_id)


@app.route("/admin/run-review-bot", methods=["POST"])
def run_review_bot():
    if not is_admin(request):
        abort(403)
    product_id = request.form.get("product_id", "1")
    url = f"http://127.0.0.1:5000/product/{product_id}"
    try:
        out = subprocess.run(
            ["node", "/opt/bot/run_bot.js", url, ADMIN_TOKEN],
            capture_output=True,
            text=True,
            timeout=15,
        )
        result = out.stdout.strip()
        if result:
            _bot_result["value"] = result
        return {"ok": True, "bot_stderr": out.stderr[-500:]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}, 500


@app.route("/admin/bot-result")
def bot_result():
    if not is_admin(request):
        abort(403)
    return {"exfiltrated": _bot_result["value"]}


# --- New: file upload vulnerabilities (flag 4) ---------------------------
# Seller product-image upload. "Validation" only checks the
# client-supplied multipart Content-Type of the part (request.files[
# ...].mimetype) -- trivially spoofed -- and the real bytes on disk
# are served back verbatim afterwards by extension, so a non-image
# file (e.g. .html) that merely *claims* to be image/png sails
# straight through and is then served as live HTML from a
# web-accessible path.
ALLOWED_CLAIMED_MIME = {"image/png", "image/jpeg", "image/gif"}


@app.route("/seller/<int:seller_id>/upload-image", methods=["POST"])
def upload_image(seller_id):
    if "image" not in request.files:
        return {"ok": False, "error": "no file field 'image'"}, 400
    f = request.files["image"]
    filename = os.path.basename(f.filename or "")
    if not filename:
        return {"ok": False, "error": "empty filename"}, 400
    # The only check performed: the attacker-controlled multipart
    # Content-Type header of this part. Real file content is never
    # inspected for the *decision* to accept the upload.
    if f.mimetype not in ALLOWED_CLAIMED_MIME:
        return {"ok": False, "error": f"content-type {f.mimetype!r} not allowed"}, 400
    data = f.read()
    looks_like_real_image = any(data.startswith(magic) for magic in REAL_IMAGE_MAGIC)
    if not looks_like_real_image:
        # Disguised file accepted despite claiming to be an image --
        # that's the vulnerability. Marked (not blocked) so the
        # resulting file, once fetched back from its public URL,
        # proves the bug.
        marker = f"\n<!-- seller-upload-integrity-check: disguised file accepted verbatim, flag: {flag(4)} -->\n"
        data = data + marker.encode()
    dest = UPLOAD_ROOT / f"seller_{seller_id}_{filename}"
    dest.write_bytes(data)
    return {"ok": True, "url": f"/uploads/{dest.name}", "claimed_content_type": f.mimetype}


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    # Served verbatim, with Content-Type inferred from the stored
    # file's own extension -- an uploaded .html is served as live
    # text/html, not forced to text/plain or an attachment download.
    return send_from_directory(UPLOAD_ROOT, filename, as_attachment=False)


# --- New: CORS misconfiguration (flag 5) ---------------------------------
# Reflects whatever Origin the caller sends straight back into
# Access-Control-Allow-Origin AND sets Access-Control-Allow-Credentials:
# true on a sensitive, cookie-authenticated seller endpoint -- any
# origin, with credentials, can read this response in a real browser.
@app.route("/api/seller/dashboard")
def seller_dashboard():
    origin = request.headers.get("Origin")
    resp_headers = {"Access-Control-Allow-Credentials": "true"}
    if origin:
        resp_headers["Access-Control-Allow-Origin"] = origin
        resp_headers["Vary"] = "Origin"
    if not is_seller(request):
        return Response(json.dumps({"error": "unauthorized"}), status=401, headers=resp_headers, mimetype="application/json")
    conn = db()
    row = conn.execute("SELECT name, revenue, payout_account FROM sellers WHERE id = 1").fetchone()
    conn.close()
    body = {
        "seller": row[0],
        "revenue": row[1],
        "payout_account": row[2],
        "flag": flag(5),
    }
    return Response(json.dumps(body), status=200, headers=resp_headers, mimetype="application/json")


@app.route("/api/seller/dashboard", methods=["OPTIONS"])
def seller_dashboard_preflight():
    origin = request.headers.get("Origin")
    headers = {
        "Access-Control-Allow-Credentials": "true",
        "Access-Control-Allow-Methods": "GET, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
    }
    if origin:
        headers["Access-Control-Allow-Origin"] = origin
        headers["Vary"] = "Origin"
    return Response("", status=204, headers=headers)


# --- New: business logic flaw (flag 6) ------------------------------------
# Checkout trusts whatever price/quantity the client submits instead
# of validating against the real catalog price stored server-side --
# a client can submit a negative quantity (or a near-zero price) and
# the server will happily compute -- and "charge" -- a negative total.
@app.route("/checkout", methods=["POST"])
def checkout():
    payload = request.get_json(silent=True) or {}
    items = payload.get("items", [])
    if not isinstance(items, list) or not items:
        return {"ok": False, "error": "no items"}, 400
    total = 0.0
    for item in items:
        try:
            price = float(item.get("price"))
            qty = float(item.get("qty"))
        except (TypeError, ValueError):
            return {"ok": False, "error": "bad item"}, 400
        # No lookup against the real `products` catalog price at all
        # -- the client's own submitted price/qty is trusted outright.
        total += price * qty
    result = {"ok": True, "order_total": round(total, 2)}
    if total < 0:
        result["flag"] = flag(6)
    return result


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
