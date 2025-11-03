import os, random
from datetime import datetime, timedelta, date

from flask import (
    Flask, render_template, redirect, url_for, flash, request,
    send_from_directory, current_app
)
from flask_login import (
    LoginManager, login_user, logout_user, login_required, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from models import db, User, Submission, Setting, WeeklyNote
from config import Config

# ----------------- message pools -----------------
GOOD = [
    "Good boy! Proud of your focus.",
    "Nice discipline today—keep the streak!",
    "Under 5h—legend move!",
    "Screens didn’t win today. You did!"
]
OKAY = [
    "Okay today. Be mindful tomorrow.",
    "Nice effort—let’s aim under 5h next.",
    "Solid! Keep it balanced and restful.",
    "Not bad—charge yourself, not the phone."
]
NEUTRAL = [
    "Decent, but we can still trim a little.",
    "You’re close. Small wins add up!",
    "Remember: eyes love breaks.",
    "Pace yourself—health first."
]
HEAVY = [
    "Today ran long. Your future self will thank you for cutting back.",
    "It happens. Let’s reset and bounce back tomorrow.",
    "Long day on screens—hydrate, stretch, reset.",
    "You’ve got this. Tomorrow is a fresh start."
]

HEAVY_ESSAY_PROMPTS = [
    "Write one or two sentences on what you’ll change tomorrow.",
    "What made your screen time long today? One short sentence.",
    "Name 1 habit you’ll try tomorrow to use the phone less.",
    "What can you swap for 30 minutes of scrolling tomorrow?"
]

# ----------------- helpers -----------------
def categorize(minutes: int) -> str:
    return '<5' if minutes < 300 else ('5-6' if minutes <= 360 else ('6-8' if minutes <= 480 else '>8'))

def pick_feedback(category: str) -> str:
    return random.choice(GOOD if category == '<5'
                         else OKAY if category == '5-6'
                         else NEUTRAL if category == '6-8'
                         else HEAVY)

def week_start_for(d: date) -> date:
    """Return Monday of the week for date d."""
    return d - timedelta(days=d.weekday())

def analyze_week(day_labels, day_minutes):
    """Return insights for last 7 days."""
    pairs = [(d, m) for d, m in zip(day_labels, day_minutes) if m is not None]
    summary = {
        'avg_hours': None, 'under5_days': 0, 'over8_days': 0,
        'best_day': None, 'toughest_day': None, 'streak_under5': 0,
        'trend': 'flat', 'note': ''
    }
    if not pairs:
        summary['note'] = "No submissions yet—start today and your chart will come alive!"
        return summary

    mins = [m for _, m in pairs]
    summary['avg_hours'] = round(sum(mins) / len(mins) / 60.0, 2)
    summary['under5_days'] = sum(1 for _, m in pairs if m < 300)
    summary['over8_days'] = sum(1 for _, m in pairs if m > 480)
    best = min(pairs, key=lambda x: x[1])
    worst = max(pairs, key=lambda x: x[1])
    summary['best_day'] = {'date': best[0], 'hours': round(best[1]/60.0, 2)}
    summary['toughest_day'] = {'date': worst[0], 'hours': round(worst[1]/60.0, 2)}

    # streak under 5h from the end
    streak = 0
    for m in reversed(day_minutes):
        if m is None:
            break
        if m < 300:
            streak += 1
        else:
            break
    summary['streak_under5'] = streak

    left = [m for m in day_minutes[:3] if m is not None]
    right = [m for m in day_minutes[-3:] if m is not None]
    if left and right:
        l_avg = sum(left)/len(left)
        r_avg = sum(right)/len(right)
        if r_avg < l_avg - 30:
            summary['trend'] = 'down'
        elif r_avg > l_avg + 30:
            summary['trend'] = 'up'

    if summary['avg_hours'] is not None:
        if summary['avg_hours'] < 5:
            summary['note'] = "Amazing week—average under 5h! Keep the streak and claim the prize."
        elif summary['avg_hours'] <= 6:
            summary['note'] = "Good control. Try 15–30 minutes less per day to dip under 5h."
        elif summary['avg_hours'] <= 8:
            summary['note'] = "You’re close. Add two 20–20–20 eye breaks and park the phone 1 hour before bed."
        else:
            summary['note'] = "This week ran long. Plan 3 app limits + 1 evening no-screen block."

    if summary['trend'] == 'down':
        summary['note'] += " Trend: improving—nice!"
    elif summary['trend'] == 'up':
        summary['note'] += " Trend: rising—let’s course-correct tomorrow."
    return summary

# ----------------- factory -----------------
def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)

    login_manager = LoginManager(app)
    login_manager.login_view = 'login'

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # ensure upload folders
    os.makedirs(app.config['PHOTO_FOLDER'], exist_ok=True)
    os.makedirs(app.config['VIDEO_FOLDER'], exist_ok=True)

    @app.cli.command('initdb')
    def initdb():
        with app.app_context():
            db.create_all()
            print('DB ready')

    @app.before_request
    def ensure_banner():
        if Setting.query.filter_by(key='challenge_banner').first() is None:
            banner = Setting(
                key='challenge_banner',
                value="IF YOU KEEP A 7-DAY STREAK UNDER 5 HOURS: 1 UNLIMITED DATA or Nu.50 PRIZE!"
            )
            db.session.add(banner)
            db.session.commit()

    # -------------- routes --------------
    @app.route('/')
    @login_required
    def index():
        today = datetime.utcnow().date()
        # last 7 days
        days = [(today - timedelta(days=i)) for i in range(6, -1, -1)]
        labels = [d.strftime('%Y-%m-%d') for d in days]
        minutes_series = [None]*7

        subs = (Submission.query
                .filter_by(user_id=current_user.id)
                .filter(Submission.date >= days[0])
                .all())
        bydate = {s.date.strftime('%Y-%m-%d'): s.minutes for s in subs}
        for i, d in enumerate(labels):
            if d in bydate:
                minutes_series[i] = bydate[d]

        banner = Setting.query.filter_by(key='challenge_banner').first().value
        insights = analyze_week(labels, minutes_series)

        # admin weekly note (for current week)
        wk_start = week_start_for(today)
        wk_note = WeeklyNote.query.filter_by(user_id=current_user.id, week_start=wk_start).first()

        return render_template('dashboard.html',
                               days=labels,
                               minutes=minutes_series,
                               banner=banner,
                               insights=insights,
                               weekly_note=wk_note.note if wk_note else None)

    @app.route('/history')
    @login_required
    def history():
        subs = (Submission.query
                .filter_by(user_id=current_user.id)
                .order_by(Submission.date.desc())
                .all())
        return render_template('history.html', subs=subs)

    @app.route('/submit', methods=['GET', 'POST'])
    @login_required
    def submit():
        today = datetime.utcnow().date()
        # allow submitting for today or for yesterday (if missed)
        allowed_dates = { today, today - timedelta(days=1) }

        if request.method == 'POST':
            for_date_str = request.form.get('for_date')
            try:
                for_date = datetime.strptime(for_date_str, '%Y-%m-%d').date()
            except Exception:
                flash('Invalid date.', 'error')
                return redirect(url_for('submit'))

            if for_date not in allowed_dates:
                flash('You can only submit for today or yesterday.', 'error')
                return redirect(url_for('submit'))

            existing = Submission.query.filter_by(user_id=current_user.id, date=for_date).first()

            photo = request.files.get('photo')
            video = request.files.get('video')
            hh = int(request.form.get('hours', 0))
            mm = int(request.form.get('minutes', 0))
            minutes = hh * 60 + mm
            note_text = (request.form.get('essay') or '').strip()  # reuse the field name, treat as short note

            def allowed(fn, allowed):
                return '.' in fn and fn.rsplit('.', 1)[1].lower() in allowed

            if not photo or photo.filename == '':
                flash('Photo is required.', 'error')
                return redirect(url_for('submit'))
            if not allowed(photo.filename, current_app.config['ALLOWED_PHOTO_EXT']):
                flash('Invalid photo type.', 'error')
                return redirect(url_for('submit'))

            category = categorize(minutes)

            # >8h ⇒ note REQUIRED (any length), video OPTIONAL (validate type if provided)
            if category == '>8':
                if not note_text:
                    flash('Over 8 hours: please add a short note (one sentence).', 'error')
                    return redirect(url_for('submit'))
                if video and video.filename:
                    if not allowed(video.filename, current_app.config['ALLOWED_VIDEO_EXT']):
                        flash('Invalid video type.', 'error')
                        return redirect(url_for('submit'))


            # save files
            ts = datetime.utcnow().strftime('%Y%m%d%H%M%S')
            p_name = secure_filename(f"u{current_user.id}_{ts}_{photo.filename}")
            photo.save(os.path.join(current_app.config['PHOTO_FOLDER'], p_name))

            v_name = None
            if video and video.filename:
                v_name = secure_filename(f"u{current_user.id}_{ts}_{video.filename}")
                video.save(os.path.join(current_app.config['VIDEO_FOLDER'], v_name))

            fb = pick_feedback(category)

            # immediate praise/scold toast
            if category == '<5':
                flash(fb, 'success')
            elif category in ('5-6', '6-8'):
                flash(fb, 'warning')
            else:
                flash("Today crossed 8 hours. " + fb, 'error')

            sub = existing or Submission(user_id=current_user.id, date=for_date)
            sub.minutes = minutes
            sub.photo_path = f"photos/{p_name}"
            sub.video_path = f"videos/{v_name}" if v_name else None
            sub.essay = note_text if note_text else None  # store short note in the essay field
            sub.category = category
            sub.feedback = fb
            sub.is_delayed = (for_date != today)
            db.session.add(sub)
            db.session.commit()
            flash('Submitted successfully!', 'success')
            return redirect(url_for('index'))

        # GET
        prompt = random.choice(HEAVY_ESSAY_PROMPTS)
        return render_template('submit.html',
                               heavy_prompt=prompt,
                               today=today.strftime('%Y-%m-%d'),
                               yesterday=(today - timedelta(days=1)).strftime('%Y-%m-%d'))

    # ---- auth ----
    @app.route('/register', methods=['GET', 'POST'])
    def register():
        if request.method == 'POST':
            email = request.form['email'].strip().lower()
            name = request.form['name'].strip()
            pw = request.form['password']
            if User.query.filter_by(email=email).first():
                flash('Email already registered.', 'error')
                return redirect(url_for('register'))
            is_first = (User.query.count() == 0)
            u = User(email=email, name=name,
                     password_hash=generate_password_hash(pw),
                     is_admin=is_first)
            db.session.add(u)
            db.session.commit()
            flash('Registered. Please login.', 'success')
            return redirect(url_for('login'))
        return render_template('auth_register.html')

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            email = request.form['email'].strip().lower()
            pw = request.form['password']
            u = User.query.filter_by(email=email).first()
            if not u or not check_password_hash(u.password_hash, pw):
                flash('Invalid credentials.', 'error')
                return redirect(url_for('login'))
            login_user(u, remember=True)
            return redirect(url_for('index'))
        return render_template('auth_login.html')

    @app.route('/logout')
    @login_required
    def logout():
        logout_user()
        return redirect(url_for('login'))

    # ---- admin ----
    @app.route('/admin', methods=['GET', 'POST'])
    @login_required
    def admin():
        if not current_user.is_admin:
            return redirect(url_for('index'))

        banner = Setting.query.filter_by(key='challenge_banner').first()
        users = User.query.order_by(User.id).all()

        # delayed submissions last 14 days
        since = datetime.utcnow().date() - timedelta(days=14)
        delayed = (Submission.query
                   .filter(Submission.is_delayed == True)  # noqa: E712
                   .filter(Submission.date >= since)
                   .order_by(Submission.date.desc())
                   .all())

        # recent submissions (show to admin)
        recent_subs = (Submission.query
                       .order_by(Submission.date.desc(), Submission.created_at.desc())
                       .limit(100)
                       .all())

        if request.method == 'POST':
            # update banner
            if 'banner' in request.form:
                banner.value = request.form['banner']
                db.session.commit()
                flash('Banner updated.', 'success')
                return redirect(url_for('admin'))

            # toggle admin role
            if 'toggle_user_id' in request.form:
                uid = int(request.form['toggle_user_id'])
                u = User.query.get(uid)
                if u:
                    u.is_admin = not u.is_admin
                    db.session.commit()
                    flash(f'Toggled admin for {u.email}.', 'success')
                return redirect(url_for('admin'))

            # backfill week (bulk) + optional weekly note
            if 'week_user_id' in request.form:
                uid = int(request.form['week_user_id'])
                u = User.query.get(uid)
                if not u:
                    flash('Invalid user.', 'error')
                    return redirect(url_for('admin'))

                try:
                    wk_start = datetime.strptime(request.form['week_start'], '%Y-%m-%d').date()
                except Exception:
                    flash('Invalid week start date.', 'error')
                    return redirect(url_for('admin'))

                any_filled = False
                for i in range(7):
                    hh = request.form.get(f'd{i}_h')
                    mm = request.form.get(f'd{i}_m')
                    if hh is None or mm is None or hh == '' or mm == '':
                        continue
                    try:
                        h = max(0, min(24, int(hh)))
                        m = max(0, min(59, int(mm)))
                    except Exception:
                        continue
                    minutes = h*60 + m
                    d = wk_start + timedelta(days=i)
                    cat = categorize(minutes)
                    fb = pick_feedback(cat)
                    sub = (Submission.query
                           .filter_by(user_id=uid, date=d)
                           .first() or Submission(user_id=uid, date=d))
                    sub.minutes = minutes
                    sub.category = cat
                    sub.feedback = fb
                    sub.photo_path = None
                    sub.video_path = None
                    sub.essay = None
                    sub.is_delayed = True
                    db.session.add(sub)
                    any_filled = True

                note = (request.form.get('week_note') or '').strip()
                if note:
                    wn = (WeeklyNote.query
                          .filter_by(user_id=uid, week_start=wk_start)
                          .first() or WeeklyNote(user_id=uid, week_start=wk_start))
                    wn.note = note
                    db.session.add(wn)

                if any_filled or note:
                    db.session.commit()
                    flash('Weekly data saved.', 'success')
                else:
                    flash('No values entered for the week.', 'error')
                return redirect(url_for('admin'))

        return render_template('admin.html',
                               banner=banner.value,
                               users=users,
                               delayed=delayed,
                               recent_subs=recent_subs)

    # serve uploads
    @app.route('/uploads/<path:filename>')
    @login_required
    def uploads(filename):
        base = Config.UPLOAD_FOLDER
        return send_from_directory(base, filename)

    return app

if __name__ == '__main__':
    app = create_app()
    with app.app_context():
        db.create_all()
    app.run(debug=True)
