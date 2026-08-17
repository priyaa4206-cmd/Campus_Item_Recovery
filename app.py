from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3
import os

from werkzeug.security import generate_password_hash, check_password_hash

from ai.text_matching import calculate_similarity, get_match_status


app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "campus_recovery_secret_key"
)


# =========================================================
# DATABASE CONNECTION
# =========================================================

def get_db():

    conn = sqlite3.connect("database.db")

    conn.row_factory = sqlite3.Row

    return conn


# =========================================================
# CREATE DATABASE
# =========================================================

def create_database():

    conn = get_db()

    # USERS
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    # LOST ITEMS
    conn.execute("""
        CREATE TABLE IF NOT EXISTS lost_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            item_name TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            location TEXT NOT NULL,
            lost_date TEXT NOT NULL,
            lost_time TEXT NOT NULL
        )
    """)

    # FOUND ITEMS
    conn.execute("""
        CREATE TABLE IF NOT EXISTS found_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            item_name TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            location TEXT NOT NULL,
            found_date TEXT NOT NULL,
            found_time TEXT NOT NULL,
            status TEXT DEFAULT 'Available'
        )
    """)

    # CLAIMS
    conn.execute("""
        CREATE TABLE IF NOT EXISTS claims (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lost_item_id INTEGER NOT NULL,
            found_item_id INTEGER NOT NULL,
            claimant_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            claim_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Add status column to old database if missing
    try:

        conn.execute("""
            ALTER TABLE found_items
            ADD COLUMN status TEXT DEFAULT 'Available'
        """)

    except sqlite3.OperationalError:

        pass

    conn.commit()

    conn.close()


# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():

    return render_template("index.html")


# =========================================================
# REGISTER
# =========================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        hashed_password = generate_password_hash(password)

        try:

            conn = get_db()

            conn.execute("""
                INSERT INTO users
                (name, email, password)
                VALUES (?, ?, ?)
            """, (
                name,
                email,
                hashed_password
            ))

            conn.commit()

            conn.close()

            return redirect(url_for("login"))

        except sqlite3.IntegrityError:

            return "Email already registered!"

    return render_template("register.html")


# =========================================================
# LOGIN
# =========================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        conn = get_db()

        user = conn.execute("""
            SELECT *
            FROM users
            WHERE email = ?
        """, (
            email,
        )).fetchone()

        conn.close()

        if user and check_password_hash(
            user["password"],
            password
        ):

            session["user_id"] = user["id"]

            session["user_name"] = user["name"]

            return redirect(url_for("dashboard"))

        return "Invalid email or password!"

    return render_template("login.html")


# =========================================================
# DASHBOARD
# =========================================================

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:

        return redirect(url_for("login"))

    return render_template(
        "dashboard.html",
        name=session["user_name"]
    )


# =========================================================
# REPORT LOST ITEM
# =========================================================

@app.route("/report-lost", methods=["GET", "POST"])
def report_lost():

    if "user_id" not in session:

        return redirect(url_for("login"))

    if request.method == "POST":

        conn = get_db()

        conn.execute("""
            INSERT INTO lost_items
            (
                user_id,
                item_name,
                category,
                description,
                location,
                lost_date,
                lost_time
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            session["user_id"],
            request.form["item_name"],
            request.form["category"],
            request.form["description"],
            request.form["location"],
            request.form["lost_date"],
            request.form["lost_time"]
        ))

        conn.commit()

        conn.close()

        return redirect(url_for("dashboard"))

    return render_template("report_lost.html")


# =========================================================
# REPORT FOUND ITEM
# =========================================================

@app.route("/report-found", methods=["GET", "POST"])
def report_found():

    if "user_id" not in session:

        return redirect(url_for("login"))

    if request.method == "POST":

        conn = get_db()

        conn.execute("""
            INSERT INTO found_items
            (
                user_id,
                item_name,
                category,
                description,
                location,
                found_date,
                found_time,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 'Available')
        """, (
            session["user_id"],
            request.form["item_name"],
            request.form["category"],
            request.form["description"],
            request.form["location"],
            request.form["found_date"],
            request.form["found_time"]
        ))

        conn.commit()

        conn.close()

        return redirect(url_for("dashboard"))

    return render_template("report_found.html")


# =========================================================
# SEARCH
# =========================================================

@app.route("/search")
def search():

    if "user_id" not in session:

        return redirect(url_for("login"))

    query = request.args.get("query", "")

    category = request.args.get("category", "")

    item_type = request.args.get(
        "item_type",
        "all"
    )

    conn = get_db()

    lost_items = []

    found_items = []

    search_value = "%" + query + "%"


    # LOST ITEMS

    if item_type in ["all", "lost"]:

        sql = """
            SELECT *
            FROM lost_items
            WHERE
            (
                item_name LIKE ?
                OR description LIKE ?
                OR location LIKE ?
            )
        """

        params = [
            search_value,
            search_value,
            search_value
        ]

        if category:

            sql += " AND category = ?"

            params.append(category)

        sql += " ORDER BY id DESC"

        lost_items = conn.execute(
            sql,
            params
        ).fetchall()


    # FOUND ITEMS

    if item_type in ["all", "found"]:

        sql = """
            SELECT *
            FROM found_items
            WHERE
            (
                item_name LIKE ?
                OR description LIKE ?
                OR location LIKE ?
            )
        """

        params = [
            search_value,
            search_value,
            search_value
        ]

        if category:

            sql += " AND category = ?"

            params.append(category)

        sql += " ORDER BY id DESC"

        found_items = conn.execute(
            sql,
            params
        ).fetchall()

    conn.close()

    return render_template(
        "search.html",
        lost_items=lost_items,
        found_items=found_items,
        query=query,
        category=category,
        item_type=item_type
    )


# =========================================================
# MY LOST ITEMS
# =========================================================

@app.route("/my-lost-items")
def my_lost_items():

    if "user_id" not in session:

        return redirect(url_for("login"))

    conn = get_db()

    lost_items = conn.execute("""
        SELECT *
        FROM lost_items
        WHERE user_id = ?
        ORDER BY id DESC
    """, (
        session["user_id"],
    )).fetchall()

    conn.close()

    return render_template(
        "my_lost_items.html",
        lost_items=lost_items
    )


# =========================================================
# AI MATCHING
# =========================================================

@app.route("/ai-match/<int:lost_id>")
def ai_match(lost_id):

    if "user_id" not in session:

        return redirect(url_for("login"))

    conn = get_db()

    lost_item = conn.execute("""
        SELECT *
        FROM lost_items
        WHERE id = ?
        AND user_id = ?
    """, (
        lost_id,
        session["user_id"]
    )).fetchone()

    if not lost_item:

        conn.close()

        return "Lost item not found!"

    found_items = conn.execute("""
        SELECT *
        FROM found_items
        WHERE status = 'Available'
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    matches = []

    for found_item in found_items:

        lost_text = (
            lost_item["item_name"]
            + " "
            + lost_item["category"]
            + " "
            + lost_item["description"]
            + " "
            + lost_item["location"]
        )

        found_text = (
            found_item["item_name"]
            + " "
            + found_item["category"]
            + " "
            + found_item["description"]
            + " "
            + found_item["location"]
        )

        score = calculate_similarity(
            lost_text,
            found_text
        )

        status = get_match_status(score)

        matches.append({
            "item": found_item,
            "score": score,
            "status": status
        })

    matches.sort(
        key=lambda x: x["score"],
        reverse=True
    )

    return render_template(
        "ai_matches.html",
        lost_item=lost_item,
        matches=matches
    )


# =========================================================
# CLAIM ITEM
# =========================================================

@app.route(
    "/claim/<int:lost_id>/<int:found_id>",
    methods=["GET", "POST"]
)
def claim_item(lost_id, found_id):

    if "user_id" not in session:

        return redirect(url_for("login"))

    conn = get_db()

    lost_item = conn.execute("""
        SELECT *
        FROM lost_items
        WHERE id = ?
        AND user_id = ?
    """, (
        lost_id,
        session["user_id"]
    )).fetchone()

    found_item = conn.execute("""
        SELECT *
        FROM found_items
        WHERE id = ?
        AND status = 'Available'
    """, (
        found_id,
    )).fetchone()

    conn.close()

    if not lost_item:

        return "Lost item not found!"

    if not found_item:

        return "Found item is no longer available!"

    if request.method == "POST":

        message = request.form["message"]

        conn = get_db()

        conn.execute("""
            INSERT INTO claims
            (
                lost_item_id,
                found_item_id,
                claimant_id,
                message,
                status
            )
            VALUES (?, ?, ?, ?, 'Pending')
        """, (
            lost_id,
            found_id,
            session["user_id"],
            message
        ))

        conn.commit()

        conn.close()

        return redirect(url_for("my_claims"))

    return render_template(
        "claim_item.html",
        lost_item=lost_item,
        found_item=found_item
    )


# =========================================================
# MY CLAIMS
# =========================================================

@app.route("/my-claims")
def my_claims():

    if "user_id" not in session:

        return redirect(url_for("login"))

    conn = get_db()

    claims = conn.execute("""
        SELECT
            claims.*,
            lost_items.item_name AS lost_name,
            found_items.item_name AS found_name

        FROM claims

        JOIN lost_items
        ON claims.lost_item_id = lost_items.id

        JOIN found_items
        ON claims.found_item_id = found_items.id

        WHERE claims.claimant_id = ?

        ORDER BY claims.id DESC
    """, (
        session["user_id"],
    )).fetchall()

    conn.close()

    return render_template(
        "my_claims.html",
        claims=claims
    )


# =========================================================
# CLAIM REQUESTS
# =========================================================

@app.route("/claim-requests")
def claim_requests():

    if "user_id" not in session:

        return redirect(url_for("login"))

    conn = get_db()

    claims = conn.execute("""
        SELECT
            claims.*,
            lost_items.item_name AS lost_name,
            lost_items.description AS lost_description,
            found_items.item_name AS found_name,
            users.name AS claimant_name,
            users.email AS claimant_email

        FROM claims

        JOIN lost_items
        ON claims.lost_item_id = lost_items.id

        JOIN found_items
        ON claims.found_item_id = found_items.id

        JOIN users
        ON claims.claimant_id = users.id

        WHERE found_items.user_id = ?

        ORDER BY claims.id DESC
    """, (
        session["user_id"],
    )).fetchall()

    conn.close()

    return render_template(
        "claim_requests.html",
        claims=claims
    )


# =========================================================
# APPROVE CLAIM
# =========================================================

@app.route("/approve-claim/<int:claim_id>")
def approve_claim(claim_id):

    if "user_id" not in session:

        return redirect(url_for("login"))

    conn = get_db()

    claim = conn.execute("""
        SELECT *
        FROM claims
        WHERE id = ?
    """, (
        claim_id,
    )).fetchone()

    if not claim:

        conn.close()

        return "Claim not found!"

    found_item = conn.execute("""
        SELECT *
        FROM found_items
        WHERE id = ?
        AND user_id = ?
    """, (
        claim["found_item_id"],
        session["user_id"]
    )).fetchone()

    if not found_item:

        conn.close()

        return "You are not authorized!"

    conn.execute("""
        UPDATE claims
        SET status = 'Approved'
        WHERE id = ?
    """, (
        claim_id,
    ))

    conn.execute("""
        UPDATE found_items
        SET status = 'Recovered'
        WHERE id = ?
    """, (
        claim["found_item_id"],
    ))

    conn.commit()

    conn.close()

    return redirect(
        url_for("claim_requests")
    )


# =========================================================
# REJECT CLAIM
# =========================================================

@app.route("/reject-claim/<int:claim_id>")
def reject_claim(claim_id):

    if "user_id" not in session:

        return redirect(url_for("login"))

    conn = get_db()

    claim = conn.execute("""
        SELECT *
        FROM claims
        WHERE id = ?
    """, (
        claim_id,
    )).fetchone()

    if not claim:

        conn.close()

        return "Claim not found!"

    found_item = conn.execute("""
        SELECT *
        FROM found_items
        WHERE id = ?
        AND user_id = ?
    """, (
        claim["found_item_id"],
        session["user_id"]
    )).fetchone()

    if not found_item:

        conn.close()

        return "You are not authorized!"

    conn.execute("""
        UPDATE claims
        SET status = 'Rejected'
        WHERE id = ?
    """, (
        claim_id,
    ))

    conn.commit()

    conn.close()

    return redirect(
        url_for("claim_requests")
    )


# =========================================================
# NOTIFICATIONS
# =========================================================

@app.route("/notifications")
def notifications():

    if "user_id" not in session:

        return redirect(url_for("login"))

    conn = get_db()

    claim_rows = conn.execute("""
        SELECT
            claims.id,
            claims.status,
            claims.claim_date,
            claims.message,

            lost_items.item_name AS lost_name,

            found_items.item_name AS found_name,

            found_items.status AS item_status

        FROM claims

        JOIN lost_items
        ON claims.lost_item_id = lost_items.id

        JOIN found_items
        ON claims.found_item_id = found_items.id

        WHERE claims.claimant_id = ?

        ORDER BY claims.id DESC
    """, (
        session["user_id"],
    )).fetchall()

    conn.close()

    notifications_list = []

    for claim in claim_rows:

        status = claim["status"]

        item_name = claim["found_name"]

        if status == "Pending":

            message = (
                "Your claim request is waiting "
                "for verification by the found item owner."
            )

        elif status == "Approved":

            message = (
                "Your claim has been approved. "
                "The item has been marked as recovered."
            )

        elif status == "Rejected":

            message = (
                "Your claim request was rejected "
                "by the found item owner."
            )

        else:

            message = (
                "Your claim status has been updated."
            )

        notifications_list.append({
            "item_name": item_name,
            "message": message,
            "status": status,
            "date": claim["claim_date"]
        })

    return render_template(
        "notifications.html",
        notifications=notifications_list
    )


# =========================================================
# ADMIN DASHBOARD
# =========================================================

@app.route("/admin")
def admin_dashboard():

    if "user_id" not in session:

        return redirect(url_for("login"))

    conn = get_db()

    users_count = conn.execute("""
        SELECT COUNT(*) AS total
        FROM users
    """).fetchone()["total"]

    lost_count = conn.execute("""
        SELECT COUNT(*) AS total
        FROM lost_items
    """).fetchone()["total"]

    found_count = conn.execute("""
        SELECT COUNT(*) AS total
        FROM found_items
    """).fetchone()["total"]

    pending_count = conn.execute("""
        SELECT COUNT(*) AS total
        FROM claims
        WHERE status = 'Pending'
    """).fetchone()["total"]

    approved_count = conn.execute("""
        SELECT COUNT(*) AS total
        FROM claims
        WHERE status = 'Approved'
    """).fetchone()["total"]

    recovered_count = conn.execute("""
        SELECT COUNT(*) AS total
        FROM found_items
        WHERE status = 'Recovered'
    """).fetchone()["total"]

    claims = conn.execute("""
        SELECT
            claims.id,
            claims.status,
            claims.claim_date,
            lost_items.item_name AS lost_name,
            found_items.item_name AS found_name,
            users.name AS claimant_name

        FROM claims

        JOIN lost_items
        ON claims.lost_item_id = lost_items.id

        JOIN found_items
        ON claims.found_item_id = found_items.id

        JOIN users
        ON claims.claimant_id = users.id

        ORDER BY claims.id DESC

        LIMIT 10
    """).fetchall()

    conn.close()

    stats = {
        "users": users_count,
        "lost_items": lost_count,
        "found_items": found_count,
        "pending_claims": pending_count,
        "approved_claims": approved_count,
        "recovered_items": recovered_count
    }

    return render_template(
        "admin.html",
        stats=stats,
        claims=claims
    )


# =========================================================
# ADMIN USERS
# =========================================================

@app.route("/admin/users")
def admin_users():

    if "user_id" not in session:

        return redirect(url_for("login"))

    conn = get_db()

    users = conn.execute("""
        SELECT
            id,
            name,
            email
        FROM users
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "admin_users.html",
        users=users
    )


# =========================================================
# ADMIN - MANAGE LOST ITEMS
# =========================================================

@app.route("/admin/lost-items")
def admin_lost_items():

    if "user_id" not in session:

        return redirect(url_for("login"))

    conn = get_db()

    lost_items = conn.execute("""
        SELECT
            lost_items.*,
            users.name AS user_name,
            users.email AS user_email

        FROM lost_items

        LEFT JOIN users
        ON lost_items.user_id = users.id

        ORDER BY lost_items.id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "admin_lost_items.html",
        lost_items=lost_items
    )


# =========================================================
# ADMIN - MANAGE FOUND ITEMS
# =========================================================

@app.route("/admin/found-items")
def admin_found_items():

    if "user_id" not in session:

        return redirect(url_for("login"))

    conn = get_db()

    found_items = conn.execute("""
        SELECT
            found_items.*,
            users.name AS user_name,
            users.email AS user_email

        FROM found_items

        LEFT JOIN users
        ON found_items.user_id = users.id

        ORDER BY found_items.id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "admin_found_items.html",
        found_items=found_items
    )


# =========================================================
# LOGOUT
# =========================================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(
        url_for("home")
    )


# =========================================================
# CREATE DATABASE
# =========================================================

create_database()


# =========================================================
# START APPLICATION
# =========================================================

if __name__ == "__main__":

    port = int(
        os.environ.get(
            "PORT",
            5000
        )
    )

    app.run(
        host="0.0.0.0",
        port=port,
        debug=False
    )
