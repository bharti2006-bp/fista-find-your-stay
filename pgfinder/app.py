import os, secrets, sqlite3
from functools import wraps
from datetime import date
import click
from flask import Flask, g, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "pgfinder.db")
app = Flask(__name__)
KEY = os.path.join(BASE, "secret.key")
if not os.path.exists(KEY):
    with open(KEY, "w") as fh:
        fh.write(secrets.token_hex(32))
with open(KEY) as fh:
    app.secret_key = fh.read()

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS properties(id INTEGER PRIMARY KEY, name TEXT, city TEXT, locality TEXT, price INTEGER, gender TEXT, rating REAL, about TEXT, amenities TEXT);
CREATE TABLE IF NOT EXISTS shortlist(user_id INTEGER REFERENCES users(id), property_id INTEGER REFERENCES properties(id), PRIMARY KEY(user_id, property_id));
CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY, user_id INTEGER, property_id INTEGER, phone TEXT, move_in TEXT, months INTEGER, status TEXT DEFAULT 'Pending');
"""
SEED = [
 ("Sunrise Boys PG","Bhopal","MP Nagar",6500,"male",4.3,"Spacious rooms near coaching hubs with home-style meals and water all day.","WiFi, Meals, Power Backup"),
 ("Lotus Girls Residency","Bhopal","Arera Colony",7500,"female",4.6,"Secure residence with a warden, CCTV and nutritious meals.","WiFi, AC, Meals, CCTV"),
 ("Scholars Nest","Indore","Vijay Nagar",8000,"unisex",4.1,"Co-living with study rooms and fast internet.","WiFi, AC, Gym, Parking"),
 ("Campus Stay","Indore","Bhawarkuan",5500,"male",3.9,"Budget shared rooms, five minutes from major colleges.","WiFi, Power Backup"),
 ("Green Valley Girls PG","Jabalpur","Napier Town",6000,"female",4.4,"Quiet neighbourhood with AC rooms and laundry.","AC, Laundry, Power Backup"),
 ("Urban Nest Co-Living","Rewa","Civil Lines",5000,"unisex",4.0,"Affordable co-living close to the university, with a mess.","WiFi, Meals, Power Backup"),
]

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close(_):
    if "db" in g:
        g.db.close()

def init_db():
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    if "is_admin" not in [r[1] for r in con.execute("PRAGMA table_info(users)")]:
        con.execute("ALTER TABLE users ADD COLUMN is_admin INTEGER DEFAULT 0")
    if not con.execute("SELECT 1 FROM properties").fetchone():
        con.executemany("INSERT INTO properties(name,city,locality,price,gender,rating,about,amenities) VALUES(?,?,?,?,?,?,?,?)", SEED)
    con.commit()
    con.close()

@app.before_request
def csrf_check():
    session.setdefault("csrf", secrets.token_hex(16))
    if request.method == "POST" and request.form.get("csrf") != session["csrf"]:
        abort(400)

def saved_ids():
    rows = db().execute("SELECT property_id FROM shortlist WHERE user_id=?", (session.get("uid"),))
    return {r[0] for r in rows}

def login_required(view):
    @wraps(view)
    def wrapper(*a, **k):
        if "uid" not in session:
            flash("Log in to continue.")
            return redirect(url_for("login"))
        return view(*a, **k)
    return wrapper

@app.route("/")
def home():
    f = request.args
    sql, args = "SELECT * FROM properties WHERE 1=1", []
    if f.get("q"):
        sql += " AND (name LIKE ? OR locality LIKE ?)"
        args += [f"%{f['q']}%"] * 2
    if f.get("city"):
        sql += " AND city=?"; args.append(f["city"])
    if f.get("gender"):
        sql += " AND gender IN (?, 'unisex')"; args.append(f["gender"])
    if f.get("budget", "").isdecimal():
        sql += " AND price<=?"; args.append(int(f["budget"]))
    sql += {"low": " ORDER BY price", "high": " ORDER BY price DESC"}.get(f.get("sort"), " ORDER BY rating DESC")
    cities = [r[0] for r in db().execute("SELECT DISTINCT city FROM properties ORDER BY city")]
    return render_template("home.html", items=db().execute(sql, args).fetchall(), cities=cities, saved=saved_ids(), f=f)

@app.route("/pg/<int:pid>")
def detail(pid):
    p = db().execute("SELECT * FROM properties WHERE id=?", (pid,)).fetchone() or abort(404)
    return render_template("detail.html", p=p, saved=saved_ids())

@app.route("/shortlist")
@login_required
def shortlist():
    items = db().execute("SELECT p.* FROM properties p JOIN shortlist s ON s.property_id=p.id WHERE s.user_id=?", (session["uid"],)).fetchall()
    return render_template("shortlist.html", items=items, saved=saved_ids())

@app.post("/shortlist/<int:pid>")
@login_required
def toggle(pid):
    db().execute("SELECT 1 FROM properties WHERE id=?", (pid,)).fetchone() or abort(404)
    key = (session["uid"], pid)
    if not db().execute("DELETE FROM shortlist WHERE user_id=? AND property_id=?", key).rowcount:
        db().execute("INSERT INTO shortlist VALUES(?,?)", key)
    db().commit()
    return redirect(request.referrer or url_for("home"))

def start_session(uid, name, admin=0):
    session.clear()
    session.update(uid=uid, name=name, admin=admin)
    return redirect(url_for("home"))

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        if not name or "@" not in email or len(password) < 6:
            flash("Enter your name, a valid email and a password of at least 6 characters.")
        else:
            try:
                cur = db().execute("INSERT INTO users(name,email,password) VALUES(?,?,?)", (name, email, generate_password_hash(password)))
                db().commit()
                return start_session(cur.lastrowid, name)
            except sqlite3.IntegrityError:
                flash("This email is already registered. Log in instead.")
    return render_template("auth.html", signup=True)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = db().execute("SELECT * FROM users WHERE email=?", (request.form["email"].strip().lower(),)).fetchone()
        if u and check_password_hash(u["password"], request.form["password"]):
            return start_session(u["id"], u["name"], u["is_admin"])
        flash("Email or password is incorrect.")
    return render_template("auth.html", signup=False)

@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

def admin_required(view):
    @wraps(view)
    def wrapper(*a, **k):
        row = db().execute("SELECT is_admin FROM users WHERE id=?", (session.get("uid"),)).fetchone()
        if not row or not row[0]:
            abort(403)
        return view(*a, **k)
    return wrapper

@app.post("/book/<int:pid>")
@login_required
def book(pid):
    db().execute("SELECT 1 FROM properties WHERE id=?", (pid,)).fetchone() or abort(404)
    phone = request.form.get("phone", "").strip()
    months = request.form.get("months", "")
    try:
        move_in = date.fromisoformat(request.form.get("move_in", ""))
    except ValueError:
        move_in = None
    if not (len(phone) == 10 and phone.isdecimal() and months.isdecimal() and 1 <= int(months) <= 24 and move_in and move_in >= date.today()):
        flash("Enter a 10-digit phone number, a date from today onwards and 1 to 24 months.")
    elif db().execute("SELECT 1 FROM bookings WHERE user_id=? AND property_id=? AND status IN ('Pending','Approved')", (session["uid"], pid)).fetchone():
        flash("You already have an active booking for this PG.")
    else:
        db().execute("INSERT INTO bookings(user_id,property_id,phone,move_in,months) VALUES(?,?,?,?,?)", (session["uid"], pid, phone, move_in.isoformat(), int(months)))
        db().commit()
        flash("Booking request sent. Check its status here.")
        return redirect(url_for("bookings"))
    return redirect(url_for("detail", pid=pid))

BOOKINGS = "SELECT b.*, p.name AS pg, u.name AS guest, u.email FROM bookings b JOIN properties p ON p.id=b.property_id JOIN users u ON u.id=b.user_id"

@app.route("/bookings")
@login_required
def bookings():
    rows = db().execute(BOOKINGS + " WHERE b.user_id=? ORDER BY b.id DESC", (session["uid"],)).fetchall()
    return render_template("bookings.html", rows=rows)

@app.post("/bookings/<int:bid>/cancel")
@login_required
def cancel(bid):
    db().execute("UPDATE bookings SET status='Cancelled' WHERE id=? AND user_id=? AND status IN ('Pending','Approved')", (bid, session["uid"]))
    db().commit()
    return redirect(url_for("bookings"))

@app.route("/admin")
@admin_required
def admin():
    return render_template("admin.html", rows=db().execute(BOOKINGS + " ORDER BY b.id DESC").fetchall(), items=db().execute("SELECT * FROM properties ORDER BY name").fetchall())

@app.post("/admin/booking/<int:bid>/<any(Approved,Rejected):status>")
@admin_required
def decide(bid, status):
    db().execute("UPDATE bookings SET status=? WHERE id=? AND status='Pending'", (status, bid))
    db().commit()
    return redirect(url_for("admin"))

FIELDS = ["name", "city", "locality", "price", "gender", "rating", "about", "amenities"]

@app.route("/admin/pg/new", methods=["GET", "POST"], defaults={"pid": 0})
@app.route("/admin/pg/<int:pid>", methods=["GET", "POST"])
@admin_required
def edit(pid):
    p = db().execute("SELECT * FROM properties WHERE id=?", (pid,)).fetchone() if pid else {}
    if p is None:
        abort(404)
    if request.method == "POST":
        p = {k: request.form.get(k, "").strip() for k in FIELDS}
        try:
            valid = all(p[k] for k in FIELDS[:3]) and int(p["price"]) > 0 and 0 <= float(p["rating"]) <= 5 and p["gender"] in ("male", "female", "unisex")
        except ValueError:
            valid = False
        if valid:
            values = [p[k] for k in FIELDS]
            if pid:
                db().execute(f"UPDATE properties SET {','.join(k + '=?' for k in FIELDS)} WHERE id=?", values + [pid])
            else:
                db().execute(f"INSERT INTO properties({','.join(FIELDS)}) VALUES({','.join('?' * len(FIELDS))})", values)
            db().commit()
            return redirect(url_for("admin"))
        flash("Check the name, city, locality, price and rating (0 to 5).")
    return render_template("edit.html", p=p)

@app.post("/admin/pg/<int:pid>/delete")
@admin_required
def delete(pid):
    for sql in ("DELETE FROM shortlist WHERE property_id=?", "DELETE FROM bookings WHERE property_id=?", "DELETE FROM properties WHERE id=?"):
        db().execute(sql, (pid,))
    db().commit()
    return redirect(url_for("admin"))

@app.cli.command("make-admin")
@click.argument("email")
def make_admin(email):
    n = db().execute("UPDATE users SET is_admin=1 WHERE email=?", (email.lower(),)).rowcount
    db().commit()
    click.echo("Admin ban gaya. Dobara log in karein." if n else "Is email ka account nahi mila. Pehle sign up karein.")

init_db()
if __name__ == "__main__":
    app.run()
