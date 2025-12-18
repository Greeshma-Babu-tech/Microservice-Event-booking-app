from flask import Flask, request, jsonify

app = Flask(__name__)

# Fake in-memory "users database"
USERS = {}  # email -> {name, email, password}


@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json() or {}

    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = (data.get("password") or "").strip()

    if not name or not email or not password:
        return jsonify({"success": False, "message": "All fields are required"}), 400

    if email in USERS:
        return jsonify({"success": False, "message": "Email already registered"}), 400

    USERS[email] = {"name": name, "email": email, "password": password}
    return jsonify({"success": True, "message": "Registered successfully"}), 201


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json() or {}

    email = (data.get("email") or "").strip().lower()
    password = (data.get("password") or "").strip()

    user = USERS.get(email)
    if not user or user["password"] != password:
        return jsonify({"success": False, "message": "Invalid credentials"}), 401

    # For simplicity, we just return the email as "token"
    return jsonify({"success": True, "message": "Login successful", "email": email})


if __name__ == "__main__":
    app.run(port=5001, debug=True)
