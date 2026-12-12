
from werkzeug.security import generate_password_hash
from api.index import app, db, User

with app.app_context():
    username = input("Username admin: ").strip()
    full_name = input("Nama lengkap: ").strip()
    email = input("Email admin: ").strip()
    password = input("Password admin: ")

    existing_user = User.query.filter(
        db.or_(
            User.username == username,
            User.email == email
        )
    ).first()

    if existing_user:
        print("Username atau email sudah digunakan.")
    else:
        admin = User(
            username=username,
            full_name=full_name,
            email=email,
            password_hash=generate_password_hash(password),
            role="admin",
            is_active=True
        )

        db.session.add(admin)
        db.session.commit()

        print("Akun admin berhasil dibuat!")

