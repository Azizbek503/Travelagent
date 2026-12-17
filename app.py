import sqlite3
from datetime import date, datetime, timedelta
from functools import wraps

from flask import (Flask, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = "turistik-firma-secret-key-o'zgartiring"
DB = "travel.db"

MIN_MONEY, MAX_MONEY = 100, 4500

COUNTRIES = {
    "turkiya": {
        "name": "Turkiya", "flag": "🇹🇷", "price": 600, "days": 7,
        "capital": "Anqara", "city": "Istanbul",
        "short": "Ikki qit'a oralig'idagi sehrli mamlakat.",
        "info": "Turkiya — Yevropa va Osiyoni bog'lab turuvchi, tarixi, dengizi va "
                "taomlari bilan mashhur davlat. Istanbulning Ayasofya va Moviy masjidi, "
                "Kappadokiyadagi havo sharlari, Antalya va Bodrumning issiq plyajlari "
                "sayyohlarni o'ziga tortadi. Turk oshxonasi (kebab, baklava, turk choyi) "
                "alohida zavq beradi.",
        "places": ["Ayasofya (Istanbul)", "Kappadokiya", "Pamukkale", "Antalya plyajlari"],
        "images": ["istanbul,mosque", "cappadocia,balloon", "antalya,beach"],
    },
    "fransiya": {
        "name": "Fransiya", "flag": "🇫🇷", "price": 1500, "days": 7,
        "capital": "Parij", "city": "Parij",
        "short": "Romantika, moda va san'at mamlakati.",
        "info": "Fransiya — dunyoning eng ko'p tashrif buyuriladigan davlatlaridan biri. "
                "Parijdagi Eyfel minorasi, Luvr muzeyi va Notr-Dam sobori, Versal saroyi, "
                "Provansning lavanda dalalari va Fransuz Rivierasi sizni kutadi. "
                "Fransuz pishiriqlari, pishloqlari va vinolari mashhur.",
        "places": ["Eyfel minorasi", "Luvr muzeyi", "Versal saroyi", "Nitssa va Kann"],
        "images": ["paris,eiffeltower", "louvre,paris", "provence,lavender"],
    },
    "italiya": {
        "name": "Italiya", "flag": "🇮🇹", "price": 1300, "days": 7,
        "capital": "Rim", "city": "Rim",
        "short": "Qadimiy tarix va betakror taomlar yurti.",
        "info": "Italiya — Rim imperiyasi merosi, Uyg'onish davri san'ati va ajoyib "
                "oshxonasi bilan mashhur. Rimdagi Kolizey, Venetsiyadagi kanallar, "
                "Florensiyadagi san'at muzeylari, Pizaning egilgan minorasi va Amalfi "
                "qirg'og'i dunyo sayyohlarini jalb qiladi. Pitsa, pasta va jelato tatib ko'ring!",
        "places": ["Kolizey (Rim)", "Venetsiya kanallari", "Florensiya", "Piza minorasi"],
        "images": ["colosseum,rome", "venice,canal", "florence,italy"],
    },
    "amerika": {
        "name": "Amerika (AQSH)", "flag": "🇺🇸", "price": 3000, "days": 10,
        "capital": "Vashington", "city": "Nyu-York",
        "short": "Imkoniyatlar mamlakati, katta shaharlar va tabiat.",
        "info": "Amerika Qo'shma Shtatlari — ulkan shaharlari va ajoyib milliy "
                "bog'lari bilan mashhur. Nyu-Yorkdagi Ozodlik haykali va Tayms-skver, "
                "Las-Vegas, Gollivud, San-Fransiskodagi Oltin Darvoza ko'prigi hamda "
                "Katta Kanyon unutilmas taassurot qoldiradi.",
        "places": ["Ozodlik haykali", "Tayms-skver", "Oltin Darvoza ko'prigi", "Katta Kanyon"],
        "images": ["newyork,skyline", "goldengate,sanfrancisco", "grandcanyon,arizona"],
    },
    "kanada": {
        "name": "Kanada", "flag": "🇨🇦", "price": 2800, "days": 10,
        "capital": "Ottava", "city": "Toronto",
        "short": "Ulkan tabiat, ko'llar va toza shaharlar.",
        "info": "Kanada — dunyodagi eng katta davlatlardan biri; ajoyib tabiati, "
                "Rokki tog'lari, Banff va Lake Luiz ko'llari, Niagara sharsharasi bilan "
                "mashhur. Toronto, Monreal va Vankuver zamonaviy va xavfsiz shaharlar. "
                "Qishda chang'i, yozda tabiat sayohati uchun ideal.",
        "places": ["Niagara sharsharasi", "Banff milliy bog'i", "CN Tower (Toronto)", "Vankuver"],
        "images": ["niagara,falls", "banff,lake", "toronto,cntower"],
    },
}


def img_url(keywords, idx):
    return f"https://loremflickr.com/900/600/{keywords}?lock={idx + 11}"


for _slug, _c in COUNTRIES.items():
    _c["slug"] = _slug
    _c["image_urls"] = [img_url(k, i) for i, k in enumerate(_c["images"])]


# ---------------------------- database ----------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_):
    db = g.pop("db", None)
    if db:
        db.close()


def init_db():
    db = sqlite3.connect(DB)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        login TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        balance REAL NOT NULL
    );
    CREATE TABLE IF NOT EXISTS bookings(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER UNIQUE NOT NULL,
        country TEXT NOT NULL,
        price REAL NOT NULL,
        departure TEXT NOT NULL,
        created TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    """)
    db.commit()
    db.close()


# ---------------------------- helpers ----------------------------
def login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if "user_id" not in session:
            flash("Avval tizimga kiring.", "error")
            return redirect(url_for("login"))
        return f(*a, **kw)
    return wrapper


def current_user():
    if "user_id" not in session:
        return None
    return get_db().execute("SELECT * FROM users WHERE id=?",
                            (session["user_id"],)).fetchone()


def current_booking(user_id):
    return get_db().execute("SELECT * FROM bookings WHERE user_id=?",
                            (user_id,)).fetchone()


@app.context_processor
def inject_globals():
    user = current_user()
    booking, bcountry = None, None
    if user:
        booking = current_booking(user["id"])
        if booking:
            bcountry = COUNTRIES.get(booking["country"])
    return dict(user=user, booking=booking, bcountry=bcountry,
                MIN_MONEY=MIN_MONEY, MAX_MONEY=MAX_MONEY)


# ---------------------------- routes ----------------------------
@app.route("/", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("countries"))
    mode = request.form.get("mode", "login")
    if request.method == "POST":
        login_ = request.form.get("login", "").strip()
        password = request.form.get("password", "")
        db = get_db()
        if len(login_) < 3 or len(password) < 4:
            flash("Login kamida 3, parol kamida 4 belgidan iborat bo'lsin.", "error")
        elif mode == "register":
            try:
                money = float(request.form.get("money", ""))
            except ValueError:
                money = None
            if money is None or not (MIN_MONEY <= money <= MAX_MONEY):
                flash(f"Pul miqdori {MIN_MONEY}$ dan {MAX_MONEY}$ gacha bo'lsin.", "error")
            elif db.execute("SELECT 1 FROM users WHERE login=?", (login_,)).fetchone():
                flash("Bu login band. Boshqa login tanlang.", "error")
            else:
                cur = db.execute(
                    "INSERT INTO users(login,password,balance) VALUES(?,?,?)",
                    (login_, generate_password_hash(password), money))
                db.commit()
                session["user_id"] = cur.lastrowid
                flash("Ro'yxatdan o'tdingiz! Xush kelibsiz.", "ok")
                return redirect(url_for("countries"))
        else:
            row = db.execute("SELECT * FROM users WHERE login=?", (login_,)).fetchone()
            if row and check_password_hash(row["password"], password):
                session["user_id"] = row["id"]
                return redirect(url_for("countries"))
            flash("Login yoki parol noto'g'ri.", "error")
    return render_template("login.html", mode=mode)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/countries")
@login_required
def countries():
    return render_template("countries.html", countries=COUNTRIES.values())


@app.route("/country/<slug>")
@login_required
def country(slug):
    c = COUNTRIES.get(slug)
    if not c:
        return redirect(url_for("countries"))
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    return render_template("country.html", c=c, tomorrow=tomorrow)


@app.route("/book/<slug>", methods=["POST"])
@login_required
def book(slug):
    c = COUNTRIES.get(slug)
    user = current_user()
    if not c:
        return redirect(url_for("countries"))
    if current_booking(user["id"]):
        flash("Siz allaqachon bitta davlatni bron qilgansiz. Faqat bitta davlat mumkin!", "error")
        return redirect(url_for("my_booking"))
    try:
        dep = datetime.strptime(request.form.get("departure", ""), "%Y-%m-%d").date()
    except ValueError:
        flash("Jo'nash sanasini to'g'ri tanlang.", "error")
        return redirect(url_for("country", slug=slug))
    if dep <= date.today():
        flash("Jo'nash sanasi ertangi kundan boshlanishi kerak.", "error")
        return redirect(url_for("country", slug=slug))
    if user["balance"] < c["price"]:
        flash(f"Mablag' yetarli emas! Narxi {c['price']}$, sizda {user['balance']:.0f}$.", "error")
        return redirect(url_for("country", slug=slug))
    db = get_db()
    departure = datetime.combine(dep, datetime.min.time().replace(hour=9)).isoformat()
    db.execute("UPDATE users SET balance=balance-? WHERE id=?", (c["price"], user["id"]))
    db.execute("INSERT INTO bookings(user_id,country,price,departure,created) VALUES(?,?,?,?,?)",
               (user["id"], slug, c["price"], departure, datetime.now().isoformat()))
    db.commit()
    flash(f"{c['name']} muvaffaqiyatli bron qilindi!", "ok")
    return redirect(url_for("my_booking"))


@app.route("/my-booking")
@login_required
def my_booking():
    user = current_user()
    b = current_booking(user["id"])
    if not b:
        flash("Sizda hali bron yo'q.", "error")
        return redirect(url_for("countries"))
    return render_template("booking.html", b=b, c=COUNTRIES[b["country"]])


init_db()

if __name__ == "__main__":
    app.run(debug=True)
