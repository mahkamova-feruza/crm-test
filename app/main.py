import os
import sqlite3
from datetime import datetime

from flask import Flask, flash, g, redirect, render_template, request, url_for

DB_PATH = os.environ.get("DB_PATH", os.path.join(os.path.dirname(__file__), "crm.db"))
PORT = int(os.environ.get("PORT", "8000"))

STAGES = ["Yangi", "Bog'lanish", "Taklif", "Muzokara", "Yopildi"]

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "crm-test-secret-key")


# ------------------------- database -------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            company TEXT,
            phone TEXT,
            email TEXT,
            note TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS deals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            customer_id INTEGER REFERENCES customers(id) ON DELETE CASCADE,
            amount REAL NOT NULL DEFAULT 0,
            stage TEXT NOT NULL DEFAULT 'Yangi',
            created_at TEXT NOT NULL
        );
        """
    )
    db.commit()

    if db.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 0:
        now = datetime.now().isoformat(timespec="seconds")
        customers = [
            ("Ali Valiyev", "Techno Soft", "+998 90 111 22 33", "ali@technosoft.uz", "Doimiy mijoz", now),
            ("Malika Karimova", "Green Market", "+998 91 222 33 44", "malika@green.uz", "", now),
            ("Jasur Toshmatov", "BuildPro", "+998 93 333 44 55", "jasur@buildpro.uz", "Sayt yangilash kerak", now),
            ("Nodira Yusupova", "Edu Center", "+998 94 444 55 66", "nodira@edu.uz", "", now),
        ]
        db.executemany(
            "INSERT INTO customers (name, company, phone, email, note, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            customers,
        )
        deals = [
            ("Korporativ sayt", 1, 12000, "Taklif", now),
            ("CRM joriy etish", 1, 8500, "Muzokara", now),
            ("Onlayn do'kon", 2, 15000, "Bog'lanish", now),
            ("Reklama kampaniyasi", 2, 3000, "Yopildi", now),
            ("Mobil ilova", 3, 22000, "Yangi", now),
            ("Landing page", 4, 2500, "Taklif", now),
            ("Texnik yordam", 4, 1800, "Yopildi", now),
        ]
        db.executemany(
            "INSERT INTO deals (title, customer_id, amount, stage, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            deals,
        )
        db.commit()
    db.close()


# ------------------------- helpers -------------------------
def parse_amount(value):
    try:
        return max(0.0, float(str(value).replace(" ", "").replace(",", ".")))
    except (TypeError, ValueError):
        return 0.0


def parse_customer_id(value):
    try:
        cid = int(value)
    except (TypeError, ValueError):
        return None
    return cid if cid > 0 else None


def parse_stage(value):
    return value if value in STAGES else STAGES[0]


@app.template_filter("money")
def money(value):
    try:
        return f"{float(value):,.0f}".replace(",", " ")
    except (TypeError, ValueError):
        return "0"


@app.context_processor
def inject_globals():
    return {"stages": STAGES, "current_year": datetime.now().year}


# ------------------------- dashboard -------------------------
@app.route("/")
def index():
    db = get_db()
    stats = {
        "customers": db.execute("SELECT COUNT(*) FROM customers").fetchone()[0],
        "deals": db.execute("SELECT COUNT(*) FROM deals").fetchone()[0],
        "pipeline": db.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM deals WHERE stage != 'Yopildi'"
        ).fetchone()[0],
        "won": db.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM deals WHERE stage = 'Yopildi'"
        ).fetchone()[0],
    }
    recent = db.execute(
        """
        SELECT d.*, c.name AS customer_name, c.company AS customer_company
        FROM deals d LEFT JOIN customers c ON c.id = d.customer_id
        ORDER BY d.id DESC LIMIT 6
        """
    ).fetchall()
    by_stage = {
        row["stage"]: {"count": row["cnt"], "total": row["total"]}
        for row in db.execute(
            "SELECT stage, COUNT(*) AS cnt, COALESCE(SUM(amount), 0) AS total "
            "FROM deals GROUP BY stage"
        ).fetchall()
    }
    return render_template("index.html", stats=stats, recent=recent, by_stage=by_stage)


# ------------------------- customers -------------------------
@app.route("/customers")
def customers():
    q = request.args.get("q", "").strip()
    db = get_db()
    if q:
        like = f"%{q}%"
        rows = db.execute(
            """
            SELECT c.*, COUNT(d.id) AS deals_count, COALESCE(SUM(d.amount), 0) AS deals_total
            FROM customers c LEFT JOIN deals d ON d.customer_id = c.id
            WHERE c.name LIKE ? OR c.company LIKE ? OR c.phone LIKE ? OR c.email LIKE ?
            GROUP BY c.id ORDER BY c.id DESC
            """,
            (like, like, like, like),
        ).fetchall()
    else:
        rows = db.execute(
            """
            SELECT c.*, COUNT(d.id) AS deals_count, COALESCE(SUM(d.amount), 0) AS deals_total
            FROM customers c LEFT JOIN deals d ON d.customer_id = c.id
            GROUP BY c.id ORDER BY c.id DESC
            """
        ).fetchall()
    return render_template("customers.html", customers=rows, q=q)


@app.route("/customers/new", methods=["GET", "POST"])
def customer_new():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Mijoz ismini kiriting.", "error")
            return render_template("customer_form.html", customer=request.form, mode="new")
        db = get_db()
        db.execute(
            "INSERT INTO customers (name, company, phone, email, note, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                name,
                request.form.get("company", "").strip(),
                request.form.get("phone", "").strip(),
                request.form.get("email", "").strip(),
                request.form.get("note", "").strip(),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        db.commit()
        flash("Mijoz qo'shildi.", "ok")
        return redirect(url_for("customers"))
    return render_template("customer_form.html", customer={}, mode="new")


@app.route("/customers/<int:cid>/edit", methods=["GET", "POST"])
def customer_edit(cid):
    db = get_db()
    customer = db.execute("SELECT * FROM customers WHERE id = ?", (cid,)).fetchone()
    if customer is None:
        flash("Mijoz topilmadi.", "error")
        return redirect(url_for("customers"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Mijoz ismini kiriting.", "error")
            return render_template("customer_form.html", customer=request.form, mode="edit", cid=cid)
        db.execute(
            "UPDATE customers SET name = ?, company = ?, phone = ?, email = ?, note = ? WHERE id = ?",
            (
                name,
                request.form.get("company", "").strip(),
                request.form.get("phone", "").strip(),
                request.form.get("email", "").strip(),
                request.form.get("note", "").strip(),
                cid,
            ),
        )
        db.commit()
        flash("Mijoz yangilandi.", "ok")
        return redirect(url_for("customers"))

    return render_template("customer_form.html", customer=customer, mode="edit", cid=cid)


@app.route("/customers/<int:cid>/delete", methods=["POST"])
def customer_delete(cid):
    db = get_db()
    db.execute("DELETE FROM customers WHERE id = ?", (cid,))
    db.commit()
    flash("Mijoz o'chirildi.", "ok")
    return redirect(url_for("customers"))


# ------------------------- deals -------------------------
@app.route("/deals")
def deals():
    db = get_db()
    rows = db.execute(
        """
        SELECT d.*, c.name AS customer_name, c.company AS customer_company
        FROM deals d LEFT JOIN customers c ON c.id = d.customer_id
        ORDER BY d.id DESC
        """
    ).fetchall()
    return render_template("deals.html", deals=rows)


@app.route("/deals/new", methods=["GET", "POST"])
def deal_new():
    db = get_db()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        if not title:
            flash("Bitim nomini kiriting.", "error")
            return render_template(
                "deal_form.html",
                deal=request.form,
                customers=db.execute("SELECT id, name, company FROM customers ORDER BY name").fetchall(),
                mode="new",
            )
        db.execute(
            "INSERT INTO deals (title, customer_id, amount, stage, created_at) VALUES (?, ?, ?, ?, ?)",
            (
                title,
                parse_customer_id(request.form.get("customer_id")),
                parse_amount(request.form.get("amount")),
                parse_stage(request.form.get("stage")),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        db.commit()
        flash("Bitim qo'shildi.", "ok")
        return redirect(url_for("deals"))
    return render_template(
        "deal_form.html",
        deal={"stage": STAGES[0]},
        customers=db.execute("SELECT id, name, company FROM customers ORDER BY name").fetchall(),
        mode="new",
    )


@app.route("/deals/<int:did>/edit", methods=["GET", "POST"])
def deal_edit(did):
    db = get_db()
    deal = db.execute("SELECT * FROM deals WHERE id = ?", (did,)).fetchone()
    if deal is None:
        flash("Bitim topilmadi.", "error")
        return redirect(url_for("deals"))
    customers_list = db.execute("SELECT id, name, company FROM customers ORDER BY name").fetchall()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        if not title:
            flash("Bitim nomini kiriting.", "error")
            return render_template(
                "deal_form.html", deal=request.form, customers=customers_list, mode="edit", did=did
            )
        db.execute(
            "UPDATE deals SET title = ?, customer_id = ?, amount = ?, stage = ? WHERE id = ?",
            (
                title,
                parse_customer_id(request.form.get("customer_id")),
                parse_amount(request.form.get("amount")),
                parse_stage(request.form.get("stage")),
                did,
            ),
        )
        db.commit()
        flash("Bitim yangilandi.", "ok")
        return redirect(url_for("deals"))

    return render_template("deal_form.html", deal=deal, customers=customers_list, mode="edit", did=did)


@app.route("/deals/<int:did>/stage", methods=["POST"])
def deal_stage(did):
    stage = request.form.get("stage", "")
    if stage in STAGES:
        db = get_db()
        db.execute("UPDATE deals SET stage = ? WHERE id = ?", (stage, did))
        db.commit()
        flash("Bosqich yangilandi.", "ok")
    return redirect(request.referrer or url_for("deals"))


@app.route("/deals/<int:did>/delete", methods=["POST"])
def deal_delete(did):
    db = get_db()
    db.execute("DELETE FROM deals WHERE id = ?", (did,))
    db.commit()
    flash("Bitim o'chirildi.", "ok")
    return redirect(url_for("deals"))


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=False)
