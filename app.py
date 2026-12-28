from concurrent.futures import ThreadPoolExecutor
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
import json
import os
import sqlite3
import time
import urllib.parse
import urllib.request

# --- Load environment variables ---
load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev_secret_key_change_me")


# --- Database helpers ---
# MySQL is used when DB_HOST is set. Otherwise the app uses a local SQLite
# file (DB_PATH) so it runs without any database server.
class Database:
    """Small wrapper so MySQL and SQLite share the same query calls."""

    def __init__(self, conn, is_mysql):
        self.conn = conn
        self.is_mysql = is_mysql

    def execute(self, sql, params=()):
        if self.is_mysql:
            cursor = self.conn.cursor(dictionary=True)
            cursor.execute(sql.replace("?", "%s"), params)
        else:
            cursor = self.conn.cursor()
            cursor.execute(sql, params)
        return cursor

    def commit(self):
        self.conn.commit()

    def close(self):
        self.conn.close()


def get_db_connection():
    host = os.environ.get("DB_HOST", "").strip()
    if host:
        import mysql.connector

        conn = mysql.connector.connect(
            host=host,
            port=int(os.environ.get("DB_PORT", "3306")),
            user=os.environ.get("DB_USER", "root"),
            password=os.environ.get("DB_PASSWORD", ""),
            database=os.environ.get("DB_NAME", "tvspree"),
        )
        return Database(conn, True)

    conn = sqlite3.connect(os.environ.get("DB_PATH", "tvspree.db"))
    conn.row_factory = sqlite3.Row
    return Database(conn, False)


def init_sqlite_db():
    db = get_db_connection()
    if db.is_mysql:
        db.close()
        return
    try:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
            """
        )
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS contactus (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                subject TEXT NOT NULL,
                message TEXT NOT NULL,
                submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        db.commit()
    finally:
        db.close()


# --- Movie data (OMDb API) ---
MOVIE_TITLES = [
    "Inception", "The Dark Knight", "Interstellar", "Parasite", "Avengers: Endgame",
    "The Lion King", "Frozen", "Joker", "Black Panther", "Spider-Man: No Way Home",
    "Toy Story 4", "Shang-Chi and the Legend of the Ten Rings", "The Matrix",
    "Titanic", "Avatar", "The Godfather", "The Shawshank Redemption", "Forrest Gump",
    "Pulp Fiction", "Fight Club", "Star Wars: A New Hope", "The Avengers",
    "Guardians of the Galaxy", "Deadpool",
]

OMDB_CACHE_TTL = 24 * 60 * 60  # 24 hours
_omdb_cache = {}
FALLBACK_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "movies.json")


def load_fallback_movies():
    """Bundled snapshot used when OMDb is unreachable or its quota is used up."""
    try:
        with open(FALLBACK_FILE, encoding="utf-8") as file:
            return {movie["query"]: movie for movie in json.load(file)}
    except Exception as error:
        print("Could not load fallback movie data:", type(error).__name__)
        return {}


def fetch_movie(title):
    """Fetch one movie from OMDb. Returns (movie, error_message).

    Results are cached to save the API quota. Error messages never include
    the API key or request URL.
    """
    api_key = os.environ.get("OMDB_API_KEY", "").strip()
    if not api_key:
        return None, "OMDB_API_KEY is not configured."

    now = time.time()
    cached = _omdb_cache.get(title)
    if cached and now - cached[0] < OMDB_CACHE_TTL:
        return cached[1], None

    params = urllib.parse.urlencode({"t": title, "apikey": api_key})
    url = "https://www.omdbapi.com/?" + params
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
    except Exception as error:
        code = getattr(error, "code", None)
        reason = getattr(error, "reason", None)
        print("OMDb request failed for", title, ":", type(error).__name__, code, reason)
        if cached:
            return cached[1], None
        detail = type(error).__name__
        if code:
            detail += " " + str(code)
        if reason:
            detail += " " + str(reason)[:80]
        return None, "Could not reach the OMDb API (" + detail + ")."

    if data.get("Response") != "True":
        reason = data.get("Error") or "Unknown OMDb error."
        print("OMDb error for", title, ":", reason)
        if cached:
            return cached[1], None
        return None, "OMDb: " + reason

    movie = {
        "query": title,
        "Title": data.get("Title", title),
        "Year": data.get("Year", ""),
        "Poster": data.get("Poster", ""),
        "imdbID": data.get("imdbID", ""),
    }
    _omdb_cache[title] = (now, movie)
    return movie, None


# --- Routes ---
@app.route('/')
def main():
    return render_template('main.html', user=session.get('username'))


@app.route('/index')
def index():
    return render_template('index.html', user=session.get('username'))


@app.route('/contact')
def contact():
    return render_template('contactus.html')


@app.route('/faq')
def faq():
    return render_template('faq.html', user=session.get('username'))


@app.route('/api/movies')
def api_movies():
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(fetch_movie, MOVIE_TITLES))
    by_query = {movie["query"]: movie for movie, _ in results if movie}
    errors = [error for _, error in results if error]

    # Fill any missing OMDb results from the bundled snapshot so the movie
    # grid works even if the API key is missing or the daily limit is reached.
    used_fallback = False
    if len(by_query) < len(MOVIE_TITLES):
        fallback = load_fallback_movies()
        for title in MOVIE_TITLES:
            if title not in by_query and title in fallback:
                by_query[title] = fallback[title]
                used_fallback = True

    movies = [by_query[title] for title in MOVIE_TITLES if title in by_query]
    if not movies:
        message = errors[0] if errors else "No movie data available."
        return jsonify({"movies": [], "error": message}), 502
    omdb_count = len([movie for movie, _ in results if movie])
    if omdb_count == len(MOVIE_TITLES):
        source = "omdb"
    elif omdb_count == 0:
        source = "fallback"
    else:
        source = "mixed"
    return jsonify({"movies": movies, "source": source})


@app.route('/healthz')
def healthz():
    return jsonify({"status": "ok", "commit": os.environ.get("RENDER_GIT_COMMIT", "local")})


@app.route('/login_signup', methods=['GET', 'POST'])
def login_signup():
    conn = None
    if request.method == 'POST':
        action = request.form.get('action')
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()

        if not username or not password:
            flash('Please enter both username and password.', 'error')
            return redirect(url_for('login_signup'))

        try:
            conn = get_db_connection()
            cursor = conn.execute('SELECT * FROM users WHERE username = ?', (username,))
            user = cursor.fetchone()
            cursor.close()

            if action == 'login':
                if user and check_password_hash(user['password'], password):
                    session['username'] = username
                    flash('Logged in successfully!', 'success')
                    return redirect(url_for('index'))
                else:
                    flash('Invalid username or password.', 'error')

            elif action == 'signup':
                if user:
                    flash('Username already taken.', 'error')
                else:
                    hashed_password = generate_password_hash(password)
                    cursor = conn.execute(
                        'INSERT INTO users (username, password) VALUES (?, ?)',
                        (username, hashed_password),
                    )
                    cursor.close()
                    conn.commit()
                    session['username'] = username
                    flash('Signup successful! You are now logged in.', 'success')
                    return redirect(url_for('index'))

            else:
                flash('Invalid action specified.', 'error')

        except Exception as e:
            flash('An error occurred. Please try again later.', 'error')
            print("Error in login/signup:", e)

        finally:
            if conn:
                conn.close()

    return render_template('login_signup.html')


@app.route('/logout')
def logout():
    session.pop('username', None)
    flash('You have been logged out.', 'info')
    return redirect(url_for('main'))


@app.route('/submit_contact', methods=['POST'])
def submit_contact():
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip()
    subject = request.form.get('subject', '').strip()
    message = request.form.get('message', '').strip()

    if not (name and email and subject and message):
        flash('Please fill out all fields in the contact form.', 'error')
        return redirect(url_for('contact'))

    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.execute(
            'INSERT INTO contactus (name, email, subject, message) VALUES (?, ?, ?, ?)',
            (name, email, subject, message),
        )
        cursor.close()
        conn.commit()
        flash('Thank you for contacting us!', 'success')
    except Exception as e:
        flash('Oops! Something went wrong. Please try again later.', 'error')
        print('Contact form submission error:', e)
    finally:
        if conn:
            conn.close()

    return redirect(url_for('contact'))


@app.route('/admin/contact_messages')
def view_contact_messages():
    if not session.get('username'):
        flash('Please login to view contact messages.', 'error')
        return redirect(url_for('login_signup'))

    if session.get('username') != (os.environ.get("ADMIN_USERNAME") or "").strip():
        flash('Unauthorized access.', 'error')
        return redirect(url_for('index'))

    messages = []
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.execute('SELECT * FROM contactus ORDER BY submitted_at DESC')
        messages = cursor.fetchall()
        cursor.close()
    except Exception as e:
        flash('Unable to fetch messages.', 'error')
        print('Error loading messages:', e)
    finally:
        if conn:
            conn.close()

    return render_template('contact_messages.html', messages=messages, user=session.get('username'))


@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404


init_sqlite_db()

# --- Run App ---
if __name__ == '__main__':
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=True, use_reloader=False)
