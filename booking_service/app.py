from flask import Flask, request, jsonify

app = Flask(__name__)

TICKET_PRICES = {
    "child": 10,   # 3+ years
    "adult": 20,
    "senior": 15,  # 60+
}

POSITIONS = ["Front Row", "Middle", "Back Section"]

# Per-user data
CARTS = {}   # email -> [items]
ORDERS = []  # list of orders dicts


def get_user_email():
    email = request.headers.get("X-User-Email", "").strip().lower()
    return email or None


@app.route("/api/positions", methods=["GET"])
def positions():
    return jsonify({"positions": POSITIONS, "ticket_prices": TICKET_PRICES})


@app.route("/api/cart", methods=["GET", "POST", "DELETE"])
def cart():
    user_email = get_user_email()
    if not user_email:
        return jsonify({"success": False, "message": "Missing X-User-Email"}), 401

    if request.method == "GET":
        cart_items = CARTS.get(user_email, [])
        total = sum(item["subtotal"] for item in cart_items)
        return jsonify({"success": True, "cart": cart_items, "total": total})

    if request.method == "DELETE":
        CARTS[user_email] = []
        return jsonify({"success": True, "message": "Cart cleared"})

    # POST: add item
    data = request.get_json() or {}
    position = data.get("position")
    ticket_type = data.get("ticket_type")
    quantity = int(data.get("quantity") or 0)

    if position not in POSITIONS:
        return jsonify({"success": False, "message": "Invalid position"}), 400
    if ticket_type not in TICKET_PRICES:
        return jsonify({"success": False, "message": "Invalid ticket type"}), 400
    if quantity <= 0:
        return jsonify({"success": False, "message": "Quantity must be at least 1"}), 400

    price = TICKET_PRICES[ticket_type]
    item = {
        "position": position,
        "ticket_type": ticket_type,
        "quantity": quantity,
        "price": price,
        "subtotal": price * quantity,
    }

    cart_items = CARTS.setdefault(user_email, [])
    cart_items.append(item)

    return jsonify({"success": True, "message": "Added to cart", "item": item})


@app.route("/api/checkout", methods=["POST"])
def checkout():
    user_email = get_user_email()
    if not user_email:
        return jsonify({"success": False, "message": "Missing X-User-Email"}), 401

    cart_items = CARTS.get(user_email, [])
    if not cart_items:
        return jsonify({"success": False, "message": "Cart is empty"}), 400

    data = request.get_json() or {}
    user_name = data.get("user_name") or "Guest"
    name_on_card = data.get("name_on_card", "")
    card_number = data.get("card_number", "")

    if not name_on_card or not card_number:
        return jsonify({"success": False, "message": "Payment details required"}), 400

    total = sum(item["subtotal"] for item in cart_items)
    order_id = len(ORDERS) + 1

    order = {
        "id": order_id,
        "user_email": user_email,
        "user_name": user_name,
        "items": cart_items,
        "total": total,
        "card_last4": card_number[-4:],
    }
    ORDERS.append(order)

    # Clear cart
    CARTS[user_email] = []

    # "Send email" simulation
    print(f"[EMAIL] Sent receipt to {user_email} for order {order_id}")

    return jsonify({"success": True, "message": "Payment successful", "order_id": order_id})


@app.route("/api/orders/<int:order_id>", methods=["GET"])
def get_order(order_id):
    user_email = get_user_email()
    if not user_email:
        return jsonify({"success": False, "message": "Missing X-User-Email"}), 401

    order = next((o for o in ORDERS if o["id"] == order_id and o["user_email"] == user_email), None)
    if not order:
        return jsonify({"success": False, "message": "Order not found"}), 404

    return jsonify({"success": True, "order": order})


if __name__ == "__main__":
    app.run(port=5002, debug=True)
