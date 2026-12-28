"""Build data/movies.json from the OMDb API (run with a valid OMDB_API_KEY).

The JSON snapshot is a fallback used by the app when the OMDb API is
unreachable or its free daily quota is used up.
"""
from dotenv import load_dotenv
import json
import os
import urllib.parse
import urllib.request

load_dotenv()

TITLES = [
    "Inception", "The Dark Knight", "Interstellar", "Parasite", "Avengers: Endgame",
    "The Lion King", "Frozen", "Joker", "Black Panther", "Spider-Man: No Way Home",
    "Toy Story 4", "Shang-Chi and the Legend of the Ten Rings", "The Matrix",
    "Titanic", "Avatar", "The Godfather", "The Shawshank Redemption", "Forrest Gump",
    "Pulp Fiction", "Fight Club", "Star Wars: A New Hope", "The Avengers",
    "Guardians of the Galaxy", "Deadpool",
]

api_key = os.environ["OMDB_API_KEY"].strip()
movies = []
for title in TITLES:
    url = "https://www.omdbapi.com/?" + urllib.parse.urlencode({"t": title, "apikey": api_key})
    with urllib.request.urlopen(url, timeout=15) as response:
        data = json.loads(response.read().decode("utf-8"))
    if data.get("Response") != "True":
        print("Skipped", title, ":", data.get("Error"))
        continue
    movies.append(
        {
            "query": title,
            "Title": data.get("Title", title),
            "Year": data.get("Year", ""),
            "Poster": data.get("Poster", ""),
            "imdbID": data.get("imdbID", ""),
        }
    )
    print("OK", title)

os.makedirs("data", exist_ok=True)
with open(os.path.join("data", "movies.json"), "w", encoding="utf-8") as f:
    json.dump(movies, f, ensure_ascii=False, indent=2)
print("Wrote", len(movies), "movies to data/movies.json")
