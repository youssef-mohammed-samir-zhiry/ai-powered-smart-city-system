# app.py
from flask import Flask, request, jsonify
from flask_cors import CORS
from functools import wraps
import pyodbc
import jwt
import bcrypt
import datetime
from datetime import datetime as dt

# NLP-based smart classification
from nlp_classifier import classify_complaint, get_classifier

app = Flask(__name__)
CORS(app)

# ---------------- Configuration ----------------
SECRET_KEY = "your-secret-key-change-this-in-production-12345"
JWT_EXPIRATION_HOURS = 24

CONNECTION_STRING = (
    "DRIVER={ODBC Driver 17 for SQL Server};"
    "SERVER=DESKTOP-GEE41LG\\SQLEXPRESS;"
    "DATABASE=SmartCityDB;"
    "Trusted_Connection=yes;"
)


def get_connection():
    return pyodbc.connect(CONNECTION_STRING)


# ---------------- JWT Helpers ----------------
def generate_token(user_id, username, role):
    payload = {
        "user_id": user_id,
        "username": username,
        "role": role,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=JWT_EXPIRATION_HOURS),
        "iat": datetime.datetime.utcnow(),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


def decode_token(token):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        return payload
    except jwt.ExpiredSignatureError:
        return {"error": "Token expired"}
    except jwt.InvalidTokenError:
        return {"error": "Invalid token"}


# ---------------- Auth Decorators ----------------
def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]

        if not token:
            return jsonify({"error": "Authentication token required"}), 401

        payload = decode_token(token)
        if "error" in payload:
            return jsonify({"error": payload["error"]}), 401

        request.current_user = payload
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]

        if not token:
            return jsonify({"error": "Authentication token required"}), 401

        payload = decode_token(token)
        if "error" in payload:
            return jsonify({"error": payload["error"]}), 401

        if payload.get("role") != "admin":
            return jsonify({"error": "Admin access required"}), 403

        request.current_user = payload
        return f(*args, **kwargs)
    return decorated


# ---------------- Helper Functions ----------------
def row_to_complaint(row):
    return {
        "id": row[0],
        "title": row[1],
        "description": row[2],
        "category": row[3],
        "priority": row[4],
        "status": row[5],
        "latitude": row[6],
        "longitude": row[7],
        "created_at": row[8].isoformat() if isinstance(row[8], dt) else str(row[8]),
        "user_id": row[9] if len(row) > 9 else None,
    }


def row_to_comment(row):
    return {
        "id": row[0],
        "complaint_id": row[1],
        "content": row[2],
        "created_at": row[3].isoformat() if isinstance(row[3], dt) else str(row[3]),
        "user_id": row[4] if len(row) > 4 else None,
    }


def row_to_notification(row):
    return {
        "id": row[0],
        "user_id": row[1],
        "complaint_id": row[2],
        "type": row[3],
        "title": row[4],
        "message": row[5],
        "is_read": bool(row[6]),
        "created_at": row[7].isoformat() if isinstance(row[7], dt) else str(row[7]),
    }


def validate_required(data, fields):
    return [f for f in fields if not data.get(f)]


# ---------------- DB: Users ----------------
def db_create_user(username, email, password_hash, full_name, role="citizen"):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO users (username, email, password_hash, full_name, role)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?, ?)
            """,
            (username, email, password_hash, full_name, role),
        )
        new_id = cursor.fetchone()[0]
        conn.commit()
        return new_id
    finally:
        cursor.close()
        conn.close()


def db_get_user_by_username(username):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT id, username, email, password_hash, full_name, role, created_at
            FROM users WHERE username = ?
            """,
            (username,),
        )
        row = cursor.fetchone()
        if not row:
            return None
        return {
            "id": row[0],
            "username": row[1],
            "email": row[2],
            "password_hash": row[3],
            "full_name": row[4],
            "role": row[5],
            "created_at": row[6].isoformat() if isinstance(row[6], dt) else str(row[6]),
        }
    finally:
        cursor.close()
        conn.close()


def db_get_all_user_ids():
    """Return list of all user IDs (for sending notifications)."""
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id FROM users")
        return [row[0] for row in cursor.fetchall()]
    finally:
        cursor.close()
        conn.close()


# ---------------- DB: Complaints ----------------
def db_insert_complaint(title, description, category, priority, latitude, longitude, user_id):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO complaints (title, description, category, priority, status, latitude, longitude, user_id)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?, 'Pending', ?, ?, ?)
            """,
            (title, description, category, priority, latitude, longitude, user_id),
        )
        new_id = cursor.fetchone()[0]
        conn.commit()
        return new_id
    finally:
        cursor.close()
        conn.close()


def db_get_all_complaints():
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT id, title, description, category, priority, status,
                   latitude, longitude, created_at, user_id
            FROM complaints
            ORDER BY created_at DESC
            """
        )
        return [row_to_complaint(r) for r in cursor.fetchall()]
    finally:
        cursor.close()
        conn.close()


def db_get_complaints_by_user(user_id):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT id, title, description, category, priority, status,
                   latitude, longitude, created_at, user_id
            FROM complaints
            WHERE user_id = ?
            ORDER BY created_at DESC
            """,
            (user_id,),
        )
        return [row_to_complaint(r) for r in cursor.fetchall()]
    finally:
        cursor.close()
        conn.close()


def db_get_complaint_by_id(complaint_id):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT id, title, description, category, priority, status,
                   latitude, longitude, created_at, user_id
            FROM complaints WHERE id = ?
            """,
            (complaint_id,),
        )
        row = cursor.fetchone()
        return row_to_complaint(row) if row else None
    finally:
        cursor.close()
        conn.close()


def db_update_complaint_status(complaint_id, status):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE complaints SET status = ? WHERE id = ?",
            (status, complaint_id),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        cursor.close()
        conn.close()


def db_complaint_exists(complaint_id):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT 1 FROM complaints WHERE id = ?", (complaint_id,))
        return cursor.fetchone() is not None
    finally:
        cursor.close()
        conn.close()


# ---------------- DB: Comments ----------------
def db_insert_comment(complaint_id, content, user_id):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO comments (complaint_id, content, user_id)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?)
            """,
            (complaint_id, content, user_id),
        )
        new_id = cursor.fetchone()[0]
        conn.commit()
        return new_id
    finally:
        cursor.close()
        conn.close()


def db_get_comments(complaint_id):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            SELECT id, complaint_id, content, created_at, user_id
            FROM comments WHERE complaint_id = ?
            ORDER BY created_at ASC
            """,
            (complaint_id,),
        )
        return [row_to_comment(r) for r in cursor.fetchall()]
    finally:
        cursor.close()
        conn.close()


# ---------------- DB: Notifications ----------------
def db_insert_notification(user_id, complaint_id, ntype, title, message):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO notifications (user_id, complaint_id, type, title, message)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, complaint_id, ntype, title, message),
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()


def db_get_user_notifications(user_id, unread_only=False):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        if unread_only:
            cursor.execute(
                """
                SELECT id, user_id, complaint_id, type, title, message, is_read, created_at
                FROM notifications
                WHERE user_id = ? AND is_read = 0
                ORDER BY created_at DESC
                """,
                (user_id,),
            )
        else:
            cursor.execute(
                """
                SELECT TOP 50 id, user_id, complaint_id, type, title, message, is_read, created_at
                FROM notifications
                WHERE user_id = ?
                ORDER BY created_at DESC
                """,
                (user_id,),
            )
        return [row_to_notification(r) for r in cursor.fetchall()]
    finally:
        cursor.close()
        conn.close()


def db_mark_notification_read(notification_id, user_id):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
            (notification_id, user_id),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        cursor.close()
        conn.close()


def db_mark_all_notifications_read(user_id):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE notifications SET is_read = 1 WHERE user_id = ?",
            (user_id,),
        )
        conn.commit()
        return cursor.rowcount
    finally:
        cursor.close()
        conn.close()


def broadcast_notification_to_all(complaint_id, ntype, title, message):
    """Send a notification to all registered users."""
    user_ids = db_get_all_user_ids()
    for uid in user_ids:
        db_insert_notification(uid, complaint_id, ntype, title, message)


# ---------------- Routes: Auth ----------------
@app.route("/auth/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    missing = validate_required(data, ["username", "email", "password"])
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    username = data["username"].strip()
    email = data["email"].strip().lower()
    password = data["password"]
    full_name = data.get("full_name", "").strip()

    if len(username) < 3:
        return jsonify({"error": "Username must be at least 3 characters"}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400
    if "@" not in email:
        return jsonify({"error": "Invalid email"}), 400

    # Check if username exists
    if db_get_user_by_username(username):
        return jsonify({"error": "Username already taken"}), 409

    # Hash password
    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    try:
        user_id = db_create_user(username, email, password_hash, full_name, role="citizen")
        token = generate_token(user_id, username, "citizen")
        return jsonify({
            "message": "Registration successful",
            "token": token,
            "user": {
                "id": user_id,
                "username": username,
                "email": email,
                "full_name": full_name,
                "role": "citizen",
            }
        }), 201
    except pyodbc.IntegrityError:
        return jsonify({"error": "Username or email already exists"}), 409
    except pyodbc.Error as e:
        return jsonify({"error": "Database error", "details": str(e)}), 500


@app.route("/auth/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    missing = validate_required(data, ["username", "password"])
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    username = data["username"].strip()
    password = data["password"]

    user = db_get_user_by_username(username)
    if not user:
        return jsonify({"error": "Invalid username or password"}), 401

    if not bcrypt.checkpw(password.encode("utf-8"), user["password_hash"].encode("utf-8")):
        return jsonify({"error": "Invalid username or password"}), 401

    token = generate_token(user["id"], user["username"], user["role"])
    return jsonify({
        "message": "Login successful",
        "token": token,
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "full_name": user["full_name"],
            "role": user["role"],
        }
    }), 200


@app.route("/auth/me", methods=["GET"])
@token_required
def get_current_user():
    return jsonify({
        "id": request.current_user["user_id"],
        "username": request.current_user["username"],
        "role": request.current_user["role"],
    }), 200


# ---------------- Routes: Complaints ----------------
@app.route("/complaints", methods=["POST"])
@token_required
def create_complaint():
    data = request.get_json(silent=True) or {}
    missing = validate_required(data, ["title", "description"])
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    title = data.get("title").strip()
    description = data.get("description").strip()
    latitude = data.get("latitude")
    longitude = data.get("longitude")
    user_id = request.current_user["user_id"]
    username = request.current_user["username"]

    # Smart NLP classification
    full_text = f"{title}. {description}"
    nlp_result = classify_complaint(full_text)
    category = nlp_result["category"]
    priority = nlp_result["priority"]

    print(f"🤖 NLP classified: category={category} ({nlp_result['category_score']}), "
          f"priority={priority} ({nlp_result['priority_score']})")

    try:
        new_id = db_insert_complaint(title, description, category, priority,
                                      latitude, longitude, user_id)

        # 🔔 Notify all users about the new complaint
        notif_title = f"شكوى جديدة: {category}"
        notif_message = f"{username} أبلغ عن: {title} (أولوية {priority})"
        broadcast_notification_to_all(new_id, "new_complaint", notif_title, notif_message)
        print(f"🔔 Sent notification to all users about complaint #{new_id}")

        complaint = db_get_complaint_by_id(new_id)
        return jsonify(complaint), 201
    except pyodbc.Error as e:
        return jsonify({"error": "Database error", "details": str(e)}), 500


@app.route("/complaints", methods=["GET"])
@token_required
def list_complaints():
    """Citizens see their own complaints; admins see all."""
    try:
        if request.current_user.get("role") == "admin":
            complaints = db_get_all_complaints()
        else:
            complaints = db_get_complaints_by_user(request.current_user["user_id"])
        return jsonify(complaints), 200
    except pyodbc.Error as e:
        return jsonify({"error": "Database error", "details": str(e)}), 500


@app.route("/complaints/all", methods=["GET"])
@token_required
def list_all_complaints():
    """Public-readable feed for the map (all users see all locations)."""
    try:
        complaints = db_get_all_complaints()
        return jsonify(complaints), 200
    except pyodbc.Error as e:
        return jsonify({"error": "Database error", "details": str(e)}), 500


@app.route("/complaints/<int:complaint_id>", methods=["GET"])
@token_required
def get_complaint(complaint_id):
    try:
        complaint = db_get_complaint_by_id(complaint_id)
        if not complaint:
            return jsonify({"error": "Complaint not found"}), 404

        # Citizens can only view their own; admins view any
        if (request.current_user.get("role") != "admin"
                and complaint["user_id"] != request.current_user["user_id"]):
            return jsonify({"error": "Forbidden"}), 403

        return jsonify(complaint), 200
    except pyodbc.Error as e:
        return jsonify({"error": "Database error", "details": str(e)}), 500


@app.route("/complaints/<int:complaint_id>", methods=["PUT"])
@admin_required
def update_complaint(complaint_id):
    data = request.get_json(silent=True) or {}
    status = data.get("status")

    if not status:
        return jsonify({"error": "status is required"}), 400
    if status not in ("Pending", "In Progress", "Resolved"):
        return jsonify({"error": "Invalid status"}), 400

    try:
        complaint = db_get_complaint_by_id(complaint_id)
        if not complaint:
            return jsonify({"error": "Complaint not found"}), 404

        old_status = complaint["status"]
        db_update_complaint_status(complaint_id, status)

        # 🔔 Notify the complaint owner about status change
        if complaint["user_id"] and old_status != status:
            db_insert_notification(
                user_id=complaint["user_id"],
                complaint_id=complaint_id,
                ntype="status_update",
                title=f"تم تحديث شكواك",
                message=f'الشكوى "{complaint["title"]}" تغيرت من {old_status} إلى {status}'
            )

        updated = db_get_complaint_by_id(complaint_id)
        return jsonify(updated), 200
    except pyodbc.Error as e:
        return jsonify({"error": "Database error", "details": str(e)}), 500


# ---------------- Routes: Comments ----------------
@app.route("/comments", methods=["POST"])
@token_required
def create_comment():
    data = request.get_json(silent=True) or {}
    missing = validate_required(data, ["complaint_id", "content"])
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    complaint_id = data.get("complaint_id")
    content = data.get("content").strip()
    user_id = request.current_user["user_id"]

    if not isinstance(complaint_id, int):
        return jsonify({"error": "complaint_id must be an integer"}), 400

    try:
        if not db_complaint_exists(complaint_id):
            return jsonify({"error": "Complaint not found"}), 404

        new_id = db_insert_comment(complaint_id, content, user_id)
        comments = db_get_comments(complaint_id)
        new_comment = next((c for c in comments if c["id"] == new_id), None)
        return jsonify(new_comment), 201
    except pyodbc.Error as e:
        return jsonify({"error": "Database error", "details": str(e)}), 500


@app.route("/comments/<int:complaint_id>", methods=["GET"])
@token_required
def list_comments(complaint_id):
    try:
        if not db_complaint_exists(complaint_id):
            return jsonify({"error": "Complaint not found"}), 404
        return jsonify(db_get_comments(complaint_id)), 200
    except pyodbc.Error as e:
        return jsonify({"error": "Database error", "details": str(e)}), 500


# ---------------- Routes: Notifications ----------------
@app.route("/notifications", methods=["GET"])
@token_required
def list_notifications():
    user_id = request.current_user["user_id"]
    unread_only = request.args.get("unread", "false").lower() == "true"
    try:
        notifs = db_get_user_notifications(user_id, unread_only=unread_only)
        unread_count = sum(1 for n in notifs if not n["is_read"])
        return jsonify({
            "notifications": notifs,
            "unread_count": unread_count,
        }), 200
    except pyodbc.Error as e:
        return jsonify({"error": "Database error", "details": str(e)}), 500


@app.route("/notifications/<int:notif_id>/read", methods=["PUT"])
@token_required
def mark_notification_read(notif_id):
    user_id = request.current_user["user_id"]
    try:
        success = db_mark_notification_read(notif_id, user_id)
        if not success:
            return jsonify({"error": "Notification not found"}), 404
        return jsonify({"message": "Marked as read"}), 200
    except pyodbc.Error as e:
        return jsonify({"error": "Database error", "details": str(e)}), 500


@app.route("/notifications/read-all", methods=["PUT"])
@token_required
def mark_all_notifications_read():
    user_id = request.current_user["user_id"]
    try:
        count = db_mark_all_notifications_read(user_id)
        return jsonify({"message": f"Marked {count} notifications as read"}), 200
    except pyodbc.Error as e:
        return jsonify({"error": "Database error", "details": str(e)}), 500


# ---------------- Home ----------------
@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "message": "Smart City Complaint Management API (with Auth)",
        "auth": {
            "POST /auth/register": "Register new citizen account",
            "POST /auth/login": "Login (returns JWT token)",
            "GET /auth/me": "Get current user info",
        },
        "complaints": {
            "POST /complaints": "Create complaint (auth required)",
            "GET /complaints": "List complaints (citizens see their own; admins see all)",
            "GET /complaints/all": "List all complaints with locations (for map)",
            "GET /complaints/<id>": "Get single complaint",
            "PUT /complaints/<id>": "Update status (admin only)",
        },
        "notifications": {
            "GET /notifications": "List my notifications",
            "PUT /notifications/<id>/read": "Mark notification as read",
            "PUT /notifications/read-all": "Mark all as read",
        },
    }), 200


# ---------------- Error Handlers ----------------
@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Endpoint not found"}), 404


@app.errorhandler(405)
def method_not_allowed(e):
    return jsonify({"error": "Method not allowed"}), 405


# ---------------- Run ----------------
if __name__ == "__main__":
    try:
        conn = get_connection()
        conn.close()
        print("✅ Database connection successful!")
    except pyodbc.Error as e:
        print(f"❌ Database connection failed: {e}")

    print("\n🚀 Pre-loading NLP model...")
    try:
        get_classifier()
    except Exception as e:
        print(f"⚠️ NLP model failed: {e}")

    print("\n🔐 Default Admin Login:")
    print("   Username: admin")
    print("   Password: admin123")

    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)
