from flask import Flask, render_template, redirect, url_for, request, session, flash
import requests

app = Flask(__name__)
app.secret_key = "dev-web-secret"

AUTH_SERVICE_URL = "http://127.0.0.1:5001"
BOOKING_SERVICE_URL = "http://127.0.0.1:5002"


def get_current_user_email():
    return session.get("user_email")


def get_current_user_name():
    return session.get("user_name")


def login_required(view_func):
    from functools import wraps

    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not get_current_user_email():
            flash("Please log in first.", "error")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapper


@app.route("/")
def index():
    if get_current_user_email():
        return redirect(url_for("tickets"))
    return redirect(url_for("login"))


# -------- AUTH PAGES (using auth_service) --------

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()

        try:
            resp = requests.post(
                f"{AUTH_SERVICE_URL}/api/register",
                json={"name": name, "email": email, "password": password},
                timeout=3,
            )
            data = resp.json()
        except Exception as e:
            flash(f"Auth service error: {e}", "error")
            return render_template("register.html")

        if not data.get("success"):
            flash(data.get("message", "Registration failed"), "error")
        else:
            flash("Registration successful. Please log in.", "success")
            return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()

        try:
            resp = requests.post(
                f"{AUTH_SERVICE_URL}/api/login",
                json={"email": email, "password": password},
                timeout=3,
            )
            data = resp.json()
        except Exception as e:
            flash(f"Auth service error: {e}", "error")
            return render_template("login.html")

        if not data.get("success"):
            flash(data.get("message", "Login failed"), "error")
        else:
            # Save session
            session["user_email"] = data.get("email", email)
            # Optionally we could ask auth_service for name; for now, just store email as name fallback
            session["user_name"] = email.split("@")[0]
            flash("Logged in successfully.", "success")
            return redirect(url_for("tickets"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out.", "success")
    return redirect(url_for("login"))


# -------- TICKETS / CART / CHECKOUT PAGES (using booking_service) --------

@app.route("/tickets", methods=["GET", "POST"])
@login_required
def tickets():
    user_email = get_current_user_email()

    # Get ticket options
    try:
        resp = requests.get(f"{BOOKING_SERVICE_URL}/api/positions", timeout=3)
        data = resp.json()
    except Exception as e:
        flash(f"Booking service error: {e}", "error")
        return render_template("tickets.html", positions=[], ticket_prices={}, cart=[])

    positions = data.get("positions", [])
    ticket_prices = data.get("ticket_prices", {})

    # Quick view of cart
    cart_data = {"cart": []}
    try:
        resp_cart = requests.get(
            f"{BOOKING_SERVICE_URL}/api/cart",
            headers={"X-User-Email": user_email},
            timeout=3,
        )
        cart_data = resp_cart.json()
    except Exception:
        pass

    if request.method == "POST":
        position = request.form.get("position")
        ticket_type = request.form.get("ticket_type")
        quantity = request.form.get("quantity", "1")

        try:
            resp = requests.post(
                f"{BOOKING_SERVICE_URL}/api/cart",
                headers={"X-User-Email": user_email},
                json={
                    "position": position,
                    "ticket_type": ticket_type,
                    "quantity": quantity,
                },
                timeout=3,
            )
            data = resp.json()
        except Exception as e:
            flash(f"Booking service error: {e}", "error")
        else:
            if not data.get("success"):
                flash(data.get("message", "Could not add to cart"), "error")
            else:
                flash("Tickets added to cart.", "success")
                return redirect(url_for("cart"))

    return render_template(
        "tickets.html",
        positions=positions,
        ticket_prices=ticket_prices,
        cart=cart_data.get("cart", []),
    )


@app.route("/cart")
@login_required
def cart():
    user_email = get_current_user_email()

    try:
        resp = requests.get(
            f"{BOOKING_SERVICE_URL}/api/cart",
            headers={"X-User-Email": user_email},
            timeout=3,
        )
        data = resp.json()
    except Exception as e:
        flash(f"Booking service error: {e}", "error")
        return render_template("cart.html", cart=[], total=0)

    cart_items = data.get("cart", [])
    total = data.get("total", 0)
    return render_template("cart.html", cart=cart_items, total=total)


@app.route("/cart/clear")
@login_required
def clear_cart():
    user_email = get_current_user_email()

    try:
        requests.delete(
            f"{BOOKING_SERVICE_URL}/api/cart",
            headers={"X-User-Email": user_email},
            timeout=3,
        )
    except Exception as e:
        flash(f"Booking service error: {e}", "error")
    else:
        flash("Cart cleared.", "success")

    return redirect(url_for("tickets"))


@app.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    user_email = get_current_user_email()
    user_name = get_current_user_name()

    # Get total from booking service
    try:
        resp = requests.get(
            f"{BOOKING_SERVICE_URL}/api/cart",
            headers={"X-User-Email": user_email},
            timeout=3,
        )
        data = resp.json()
        total = data.get("total", 0)
        cart_items = data.get("cart", [])
    except Exception as e:
        flash(f"Booking service error: {e}", "error")
        return redirect(url_for("cart"))

    if not cart_items:
        flash("Your cart is empty.", "error")
        return redirect(url_for("tickets"))

    if request.method == "POST":
        name_on_card = request.form.get("name_on_card", "").strip()
        card_number = request.form.get("card_number", "").strip()

        try:
            resp = requests.post(
                f"{BOOKING_SERVICE_URL}/api/checkout",
                headers={"X-User-Email": user_email},
                json={
                    "user_name": user_name,
                    "name_on_card": name_on_card,
                    "card_number": card_number,
                },
                timeout=3,
            )
            data = resp.json()
        except Exception as e:
            flash(f"Booking service error: {e}", "error")
            return redirect(url_for("checkout"))

        if not data.get("success"):
            flash(data.get("message", "Payment failed"), "error")
        else:
            order_id = data.get("order_id")
            flash("Payment successful!", "success")
            return redirect(url_for("receipt", order_id=order_id))

    return render_template("checkout.html", total=total)


@app.route("/receipt/<int:order_id>")
@login_required
def receipt(order_id):
    user_email = get_current_user_email()

    try:
        resp = requests.get(
            f"{BOOKING_SERVICE_URL}/api/orders/{order_id}",
            headers={"X-User-Email": user_email},
            timeout=3,
        )
        data = resp.json()
    except Exception as e:
        flash(f"Booking service error: {e}", "error")
        return redirect(url_for("tickets"))

    if not data.get("success"):
        flash(data.get("message", "Receipt not found"), "error")
        return redirect(url_for("tickets"))

    order = data.get("order")
    return render_template("receipt.html", order=order)


if __name__ == "__main__":
    app.run(port=5000, debug=True)
