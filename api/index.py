
import os

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from datetime import datetime, timezone
from functools import wraps

from flask import (
    Flask,
    jsonify,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash
)

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash
from dotenv import load_dotenv


# ==========================================
# 1. LOAD ENVIRONMENT
# ==========================================

load_dotenv()

app = Flask(__name__, template_folder="templates")

app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")

if not app.config["SECRET_KEY"]:
    raise RuntimeError("SECRET_KEY belum ditemukan di .env")

database_url = os.getenv("DATABASE_URL")

if not database_url:
    raise RuntimeError("DATABASE_URL belum ditemukan di .env")


# ==========================================
# 2. FLASK CONFIGURATION
# ==========================================

app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_pre_ping": True
}

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


# ==========================================
# 3. DATABASE INITIALIZATION
# ==========================================

db = SQLAlchemy(app)


# ==========================================
# 4. USER MODEL
# ==========================================

class User(db.Model):

    __tablename__ = "users"

    id = db.Column(
        db.BigInteger,
        primary_key=True
    )

    username = db.Column(
        db.Text,
        unique=True,
        nullable=False
    )

    full_name = db.Column(
        db.Text,
        nullable=False
    )

    email = db.Column(
        db.Text,
        unique=True
    )

    password_hash = db.Column(
        db.Text,
        nullable=False
    )

    role = db.Column(
        db.Text,
        nullable=False,
        default="user"
    )

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=db.func.now()
    )


# ==========================================
# 5. LOGIN REQUIRED DECORATOR
# ==========================================

def login_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:
            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return wrapper


# ==========================================
# 6. HOME PAGE
# ==========================================

@app.route("/")
def home():

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))


# ==========================================
# 7. LOGIN PAGE
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        identity = request.form.get(
            "identity", ""
        ).strip()

        password = request.form.get(
            "password", ""
        )

        if not identity or not password:

            flash(
                "Username/email dan password wajib diisi.",
                "error"
            )

            return render_template("login.html")

        try:

            user = User.query.filter(
                db.or_(
                    User.username == identity,
                    User.email == identity
                )
            ).first()

            if (
                user
                and user.is_active
                and check_password_hash(
                    user.password_hash,
                    password
                )
            ):

                session.clear()

                session["user_id"] = user.id
                session["username"] = user.username
                session["full_name"] = user.full_name
                session["role"] = user.role

                return redirect(url_for("dashboard"))

            flash(
                "Username atau password salah.",
                "error"
            )

        except Exception:

            db.session.rollback()

            app.logger.exception("Login error")

            flash(
                "Terjadi kesalahan. Silakan coba lagi.",
                "error"
            )

    return render_template("login.html")


# ==========================================
# 8. DASHBOARD PAGE
# ==========================================



@app.route("/dashboard")
@login_required
def dashboard():

    # Timezone Indonesia (WIB)
    wib = ZoneInfo("Asia/Jakarta")
    now = datetime.now(wib)

    # Batas waktu hari ini
    today_start = now.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0
    ).astimezone(timezone.utc)

    # Batas tujuh hari terakhir
    seven_days_ago = (
        now - timedelta(days=6)
    ).replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0
    ).astimezone(timezone.utc)

    # 1. Total users
    total_users = User.query.count()

    # 2. New users today
    new_users_today = User.query.filter(
        User.created_at >= today_start
    ).count()

    # 3. New users in the last 7 days
    new_users_week = User.query.filter(
        User.created_at >= seven_days_ago
    ).count()

    # 4. User composition
    active_users = User.query.filter_by(
        is_active=True
    ).count()

    inactive_users = User.query.filter_by(
        is_active=False
    ).count()

    # 5. Registration trends
    recent_registrations = User.query.filter(
        User.created_at >= seven_days_ago
    ).all()

    daily_counts = {}

    for i in range(7):
        date = (now - timedelta(days=6-i)).date()
        daily_counts[date] = 0

    for user in recent_registrations:

        created = user.created_at

        if created.tzinfo is None:
            created = created.replace(
                tzinfo=timezone.utc
            )

        local_date = created.astimezone(wib).date()

        if local_date in daily_counts:
            daily_counts[local_date] += 1

    chart_labels = [
        date.strftime("%d %b")
        for date in daily_counts
    ]

    chart_values = list(daily_counts.values())

    # 6. Recent users
    recent_users = User.query.order_by(
        User.created_at.desc()
    ).limit(5).all()

    return render_template(
        "dashboard.html",

        full_name=session["full_name"],
        username=session["username"],
        role=session["role"],

        total_users=total_users,
        new_users_today=new_users_today,
        new_users_week=new_users_week,

        active_users=active_users,
        inactive_users=inactive_users,

        chart_labels=chart_labels,
        chart_values=chart_values,

        recent_users=recent_users,

        today=now.strftime("%d %B %Y")
    )




# ==========================================
# 9. LOGOUT
# ==========================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# ==========================================
# 10. DATABASE TEST
# ==========================================

@app.route("/db-test")
def database_test():

    try:

        total_users = db.session.query(User).count()

        return jsonify({
            "status": "success",
            "database": "Connected",
            "total_users": total_users
        })

    except Exception:

        db.session.rollback()

        app.logger.exception("Database test error")

        return jsonify({
            "status": "error",
            "message": "Database connection failed"
        }), 500


# ==========================================
# 11. RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    app.run(debug=True)
