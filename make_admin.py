# promote a user to admin by email
# Usage: python make_admin.py youremail@example.com
from app import create_app
from models import db, User
import sys

if __name__ == '__main__':
    if len(sys.argv) != 2:
        print('Usage: python make_admin.py <email>')
        raise SystemExit(1)

    email = sys.argv[1].strip().lower()
    app = create_app()
    with app.app_context():
        u = User.query.filter_by(email=email).first()
        if not u:
            print('No such user:', email)
            raise SystemExit(2)
        u.is_admin = True
        db.session.commit()
        print('Promoted to admin:', email)
