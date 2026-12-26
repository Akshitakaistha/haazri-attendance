import calendar, csv, io, os, secrets, sqlite3, time
from datetime import datetime, timedelta, timezone
from flask import Flask, Response, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

IST = timezone(timedelta(hours=5, minutes=30))
app = Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
                  MAX_CONTENT_LENGTH=2 * 1024 * 1024, SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=bool(os.environ.get("HTTPS")),
                  DB=os.environ.get("DB_PATH", "haazri.db"))
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT, org INTEGER, role TEXT);
CREATE TABLE IF NOT EXISTS orgs(id INTEGER PRIMARY KEY, name TEXT, code TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS workers(id INTEGER PRIMARY KEY, org INTEGER, name TEXT, photo BLOB, mime TEXT, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, worker INTEGER, action TEXT, day TEXT, time TEXT);
"""

def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DB"])
        g.db.row_factory = sqlite3.Row
        g.db.executescript(SCHEMA)
    return g.db

@app.teardown_appcontext
def close(_):
    if "db" in g:
        g.pop("db").close()

def today():
    return datetime.now(IST).date().isoformat()

@app.before_request
def protect():
    session.setdefault("csrf", secrets.token_hex(16))
    if request.method == "POST" and request.form.get("csrf") != session["csrf"]:
        abort(400)
    public = {"login", "static"}
    kiosk_ok = {"kiosk", "mark", "photo", "login", "static"}
    if request.endpoint not in public and "uid" not in session:
        return redirect(url_for("login"))
    if session.get("kiosk") and request.endpoint not in kiosk_ok:
        return redirect(url_for("login"))

FAILS = {}

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method != "POST":
        return render_template("login.html")
    f = request.form
    name, pw, mode = f["username"].strip().lower(), f["password"], f["mode"]
    key = (request.remote_addr, name)
    recent = [t for t in FAILS.get(key, []) if time.time() - t < 300]
    if len(recent) >= 5:
        flash("Too many tries. Wait 5 minutes.")
        return redirect(url_for("login"))
    if mode in ("create", "join"):
        company, code = f.get("company", "").strip(), f.get("code", "").strip()
        org = db().execute("SELECT id FROM orgs WHERE code=?", (code,)).fetchone()
        if not name or len(pw) < 8 or (mode == "create" and not company) or (mode == "join" and not org):
            flash("Check the company name or invite code. Password needs 8+ characters.")
            return redirect(url_for("login"))
        try:
            with db():
                oid = org["id"] if mode == "join" else db().execute(
                    "INSERT INTO orgs(name,code) VALUES(?,?)", (company, secrets.token_urlsafe(8))).lastrowid
                db().execute("INSERT INTO users(username,password,org,role) VALUES(?,?,?,?)",
                             (name, generate_password_hash(pw), oid, "owner" if mode == "create" else "supervisor"))
        except sqlite3.IntegrityError:
            flash("That username is taken.")
            return redirect(url_for("login"))
    user = db().execute("SELECT * FROM users WHERE username=?", (name,)).fetchone()
    if user and check_password_hash(user["password"], pw):
        session.clear()
        session.update(uid=user["id"], org=user["org"], role=user["role"])
        return redirect(url_for("dashboard"))
    FAILS[key] = recent + [time.time()]
    flash("Wrong username or password.")
    return redirect(url_for("login"))

def workers():
    return db().execute("""SELECT w.id, w.name, w.mime,
        (SELECT action FROM events e WHERE e.worker=w.id AND day=? ORDER BY id DESC LIMIT 1) AS status
        FROM workers w WHERE org=? AND active=1 ORDER BY name""", (today(), session["org"])).fetchall()

def records():
    return db().execute("""SELECT w.name, e.action, e.day, e.time FROM events e JOIN workers w ON w.id=e.worker
        WHERE w.org=? ORDER BY e.id DESC""", (session["org"],)).fetchall()

@app.route("/")
def dashboard():
    org = db().execute("SELECT * FROM orgs WHERE id=?", (session["org"],)).fetchone()
    return render_template("dashboard.html", workers=workers(), records=records()[:30], org=org)

def month_sheet(month):
    try:
        y, m = map(int, month.split("-"))
        days = range(1, calendar.monthrange(y, m)[1] + 1)
    except ValueError:
        abort(400)
    people = db().execute("SELECT id, name FROM workers WHERE org=? ORDER BY name", (session["org"],)).fetchall()
    rows = []
    for p in people:
        events = db().execute("SELECT action, day, time FROM events WHERE worker=? AND day LIKE ? ORDER BY id",
                              (p["id"], f"{y:04}-{m:02}-%")).fetchall()
        present, start, minutes = set(), None, 0
        for e in events:
            h, mi = map(int, e["time"].split(":"))
            if e["action"] == "in":
                present.add(int(e["day"][-2:]))
                start = (e["day"], h * 60 + mi)
            elif start and start[0] == e["day"]:
                minutes += h * 60 + mi - start[1]
                start = None
        rows.append((p["name"], present, round(minutes / 60, 1)))
    return days, rows

@app.route("/month")
def month():
    chosen = request.args.get("m") or today()[:7]
    days, rows = month_sheet(chosen)
    return render_template("month.html", month=chosen, days=days, rows=rows)

@app.post("/workers/<int:wid>/remove")
def remove_worker(wid):
    own(wid)
    if session["role"] != "owner":
        abort(403)
    with db():
        db().execute("UPDATE workers SET active=0, photo=NULL, mime=NULL WHERE id=?", (wid,))
    return redirect(url_for("dashboard"))

@app.post("/workers")
def add_worker():
    name = request.form["name"].strip()[:40]
    f = request.files.get("photo")
    photo, mime = None, None
    if f and f.filename:
        if f.mimetype not in {"image/jpeg", "image/png", "image/webp"}:
            flash("Use a JPG, PNG or WebP photo.")
            return redirect(url_for("dashboard"))
        photo, mime = f.read(), f.mimetype
    if name:
        with db():
            db().execute("INSERT INTO workers(org,name,photo,mime) VALUES(?,?,?,?)", (session["org"], name, photo, mime))
    return redirect(url_for("dashboard"))

def own(wid):
    return db().execute("SELECT * FROM workers WHERE id=? AND org=? AND active=1", (wid, session["org"])).fetchone() or abort(404)

@app.route("/photo/<int:wid>")
def photo(wid):
    w = own(wid)
    return Response(w["photo"], mimetype=w["mime"]) if w["photo"] else abort(404)

@app.route("/kiosk")
def kiosk():
    session["kiosk"] = True
    return render_template("kiosk.html", workers=workers())

@app.post("/mark/<int:wid>")
def mark(wid):
    w, action = own(wid), request.form["action"]
    last = db().execute("SELECT action FROM events WHERE worker=? AND day=? ORDER BY id DESC LIMIT 1", (wid, today())).fetchone()
    if action == ("out" if last and last["action"] == "in" else "in"):
        with db():
            db().execute("INSERT INTO events(worker,action,day,time) VALUES(?,?,?,?)",
                         (wid, action, today(), datetime.now(IST).strftime("%H:%M")))
        flash(f"✅ {w['name']} {action.upper()}")
    return redirect(url_for("kiosk"))

@app.route("/export.csv")
def export():
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["name", "action", "date", "time"])
    for r in records():
        name = "'" + r["name"] if r["name"][:1] in "=+-@" else r["name"]
        writer.writerow([name, r["action"], r["day"], r["time"]])
    return Response(out.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=attendance.csv"})

@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run()
