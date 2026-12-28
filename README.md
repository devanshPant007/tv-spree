# TV Spree

TV Spree is a movie-browsing web app built with Flask. You can open a catalog of 24 popular movies, filter it by title as you type, hover over a poster to play its trailer, and rate each movie from 1 to 5 stars. You can also create an account and send a message through the contact form.

### [▶ Try the live demo](https://tv-spree.onrender.com)

![TV Spree movie page with search bar and movie posters](docs/screenshot.png)

## What you can do

- **Browse movies.** The landing page (`/`) has a "Start Browsing" button that opens the movie catalog at `/index`.
- **Search by title.** The search box filters the loaded catalog in the browser. Type `Inception` to narrow 24 cards down to one.
- **Play a trailer on hover.** Move the mouse over a poster to show a muted YouTube trailer in place. Move the mouse away and it hides.
- **Rate a movie.** Click the stars on a card. The rating is saved in the browser with `localStorage` and stays after a page refresh.
- **Sign up or log in.** The page at `/login_signup` creates an account or logs you in. Passwords are stored as hashes (Werkzeug), and the navigation shows "Welcome, &lt;name&gt;!" after login.
- **Send a contact message.** The form at `/contact` stores the message in the database and shows a success message. The page at `/faq` has an expandable FAQ.
- **Read contact messages (optional).** If you set `ADMIN_USERNAME` in the environment, that logged-in user can open `/admin/contact_messages`.

TV Spree does not stream full movies. It shows posters, trailers, and user ratings.

## How it works

| Part | Technology |
| --- | --- |
| Web server and pages | Python, Flask, Jinja templates |
| Movie details | [OMDb API](https://www.omdbapi.com/), called by the Flask server at `/api/movies` |
| Trailers | YouTube embed iframes with links stored in `static/script.js` |
| Search, ratings, hover | Plain JavaScript and CSS, no frontend framework |
| Accounts and contact form | SQLite by default; MySQL when `DB_HOST` is set (`mysql-connector-python`) |
| Password hashing | Werkzeug `generate_password_hash` / `check_password_hash` |
| Production server | Gunicorn on Render |
| Deploy config | `render.yaml` |

**One representative interaction.** When `/index` loads, `static/script.js` calls `GET /api/movies`. The server fetches each of the 24 titles from OMDb in a small thread pool, caches each result in memory for 24 hours, and returns one JSON list. The browser builds the movie cards from that list. Typing in the search box then filters the in-memory list and re-renders cards without more network calls.

**Implementation decision: keep the OMDb key on the server.** The original project called OMDb directly from the browser and had the API key in `static/script.js`. The app now calls OMDb only from the Flask route `/api/movies`. The key lives in the `OMDB_API_KEY` environment variable, so it is not in the repository, the HTML, or the JavaScript bundle. The server cache also keeps normal page loads from using up the free OMDb quota (1,000 requests per day). If OMDb is missing, invalid, or out of quota, `/api/movies` fills the gaps from the bundled snapshot in `data/movies.json` (`scripts/build_movies_snapshot.py` rebuilds it with a valid key). The response includes `"source": "omdb"`, `"mixed"`, or `"fallback"` so you can see which path was used.

**Database choice.** The app uses a local SQLite file (`tvspree.db`, created on first start) when `DB_HOST` is empty. When `DB_HOST` is set, the same routes use MySQL through a small `Database` wrapper that converts `?` placeholders to `%s`. This lets the demo run on a free host with no external database and still supports the original MySQL setup.

## Run it locally (Windows PowerShell)

```powershell
git clone https://github.com/devanshPant007/tv-spree.git
cd tv-spree
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe app.py
```

Open <http://127.0.0.1:5000> in your browser. You should see the TV Spree landing page ("Welcome to TV Spree"); click **Start Browsing** to open `/index`, which lists 24 movie cards.

Notes:

- No database server is needed. The app creates `tvspree.db` (SQLite) automatically.
- The app works right after the steps above because `data/movies.json` supplies the movie list. For live movie data, open `.env` and set `OMDB_API_KEY` to a free key from <https://www.omdbapi.com/apikey.aspx>. You can also set `SECRET_KEY` to a long random value.
- To use MySQL instead, fill in `DB_HOST`, `DB_USER`, `DB_PASSWORD`, and `DB_NAME` in `.env`, then run `.\.venv\Scripts\python.exe init_mysql_db.py` once to create the `users` and `contactus` tables.
- `.env` is ignored by Git. Only `.env.example` (with placeholder values) is committed.

## Deployment

- **Host:** [Render](https://render.com), free web service defined in `render.yaml`.
- **Production branch:** `main`. Render redeploys automatically on every push to `main` (including documentation-only commits) and on merged pull requests. The public URL stays <https://tv-spree.onrender.com>.
- **Check a deploy:** open <https://dashboard.render.com>, select the **tv-spree** service, and open **Deploys**. Each deploy shows its commit SHA and status. You can also open <https://tv-spree.onrender.com/healthz>, which returns `{"status": "ok", "commit": "<deployed SHA>"}`.
- **Environment variables on Render:** `SECRET_KEY` is generated by Render, `OMDB_API_KEY` is set in the service settings, and `DB_PATH=tvspree.db` is set in `render.yaml`. The build command is `pip install -r requirements.txt` and the start command is `gunicorn app:app --bind 0.0.0.0:$PORT`.

Known limits of the demo:

- The free Render instance sleeps after 15 minutes with no traffic. The first request after that can take about a minute.
- The demo uses SQLite on the instance's temporary disk. Accounts and contact messages are reset when Render restarts or redeploys the service.
- The live service's `OMDB_API_KEY` is currently rejected by OMDb (HTTP 401), so the demo serves movie data from the bundled `data/movies.json` snapshot. Posters and trailer embeds still load from their public URLs. Once a valid key is saved in Render's **Environment** settings and the service redeploys, `/api/movies` will use live OMDb data automatically.
- The free OMDb key allows 1,000 requests per day. The server caches results for 24 hours to stay under that limit.
