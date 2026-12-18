from flask import Flask, render_template, request, redirect, url_for, session
from datetime import date
import sqlite3
from pathlib import Path
from werkzeug.security import check_password_hash
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

import os
import secrets


app = Flask(__name__)

PRODUCTION = os.environ.get("APP_ENV") == "production"

app.secret_key = os.environ.get("SECRET_KEY")

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD_HASH = os.environ.get("ADMIN_PASSWORD_HASH", "")

if not app.secret_key or not ADMIN_PASSWORD_HASH:
    raise RuntimeError("Missing required security configuration.")

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=PRODUCTION
)

csrf = CSRFProtect(app)

limiter = Limiter(
    get_remote_address,
    app=app,
    storage_uri=os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
)

DB_PATH = Path(__file__).resolve().parent / "empanadas-de-mas.db"


@app.route("/")
def home():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    cursor = conn.cursor()
    cursor.execute("SELECT * FROM empanadas")

    empanadas = cursor.fetchall()

    conn.close()

    return render_template(
        "index.html",
        empanadas=empanadas
    )

@app.route("/order", methods=["POST"])
def place_order():
    customer_name = request.form.get("customer_name", "").strip()
    phone = request.form.get("phone", "").strip()
    pickup_date = request.form.get("pickup_date", "")

    if not customer_name or not phone:
        return "Customer information is required.", 400

    try:
        if date.fromisoformat(pickup_date) < date.today():
            return "Pickup date cannot be in the past.", 400
    except ValueError:
        return "Invalid pickup date.", 400

    quantities = {}

    try:
        for empanada_id in [1, 2, 3]:
            quantity = int(
                request.form.get(f"empanada_{empanada_id}", "0")
            )

            if quantity < 0:
                return "Invalid quantity.", 400

            if quantity > 0:
                quantities[empanada_id] = quantity

    except ValueError:
        return "Quantities must be whole numbers.", 400

    if not quantities:
        return "Please select at least one empanada.", 400

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")

    try:
        with conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO orders
                (customer_name, phone, pickup_date)
                VALUES (?, ?, ?)
            """, (customer_name, phone, pickup_date))

            order_id = cursor.lastrowid

            for empanada_id, quantity in quantities.items():
                cursor.execute("""
                    INSERT INTO order_items
                    (order_id, empanada_id, quantity)
                    VALUES (?, ?, ?)
                """, (order_id, empanada_id, quantity))

    finally:
        conn.close()

    return f"Order #{order_id} received successfully!"


@app.route("/admin")

def admin():

    if not session.get("admin_logged_in"):
        return redirect(url_for("login"))

    selected_date = request.args.get(
        "pickup_date", date.today().isoformat()
    )

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            e.flavor,
            COALESCE(SUM(
                CASE
                    WHEN o.status = 'Pending'
                    AND o.pickup_date = ?
                    THEN oi.quantity
                    ELSE 0
                END
            ), 0) AS total_to_bake
        FROM empanadas e
        LEFT JOIN order_items oi
            ON e.empanada_id = oi.empanada_id
        LEFT JOIN orders o
            ON oi.order_id = o.order_id
        GROUP BY e.empanada_id, e.flavor
        ORDER BY e.empanada_id
    """, (selected_date,))

    production = cursor.fetchall()

    grand_total = sum(
        row["total_to_bake"] for row in production
    )

    cursor.execute("""
        SELECT
            o.order_id,
            o.customer_name,
            o.phone,
            o.pickup_date,
            o.status,

            SUM(CASE
                WHEN oi.empanada_id = 1
                THEN oi.quantity ELSE 0
            END) AS pollo,

            SUM(CASE
                WHEN oi.empanada_id = 2
                THEN oi.quantity ELSE 0
            END) AS ropa_vieja,

            SUM(CASE
                WHEN oi.empanada_id = 3
                THEN oi.quantity ELSE 0
            END) AS res,

            COALESCE(SUM(oi.quantity), 0) AS total

        FROM orders o

        LEFT JOIN order_items oi
            ON o.order_id = oi.order_id

        WHERE o.pickup_date = ?

        GROUP BY o.order_id

        ORDER BY o.order_id
    """, (selected_date,))

    orders = cursor.fetchall()

    conn.close()

    return render_template(
        "admin.html",
        production=production,
        grand_total=grand_total,
        orders=orders,
        selected_date=selected_date
    )


@app.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per minute", methods=["POST"])
def login():

    error = None

    if request.method == "POST":

        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if (
            username == ADMIN_USERNAME
            and ADMIN_PASSWORD_HASH
            and check_password_hash(ADMIN_PASSWORD_HASH, password)
        ):

            session.clear()
            session["admin_logged_in"] = True

            return redirect(url_for("admin"))

        error = "Invalid username or password."

    return render_template("login.html", error=error)


@app.route("/logout", methods=["POST"])
def logout():

    session.clear()

    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=False, port=5001)
