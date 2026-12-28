// Movie details (title, poster, IMDb id) come from /api/movies.
// The server calls the OMDb API with a private key stored in an environment
// variable, so no API key is shipped to the browser.

// Trailer links for each movie title.
const movieTrailers = {
  'Inception': 'https://www.youtube.com/embed/YoHD9XEInc0',
  'The Dark Knight': 'https://www.youtube.com/embed/EXeTwQWrcwY',
  'Interstellar': 'https://www.youtube.com/embed/zSWdZVtXT7E',
  'Parasite': 'https://www.youtube.com/embed/SEUXfv87Wpk',
  'Avengers: Endgame': 'https://www.youtube.com/embed/hA6hldpSTF8',
  'The Lion King': 'https://www.youtube.com/embed/7TavVZMewpY',
  'Frozen': 'https://www.youtube.com/embed/FLzfXq5b5o4',
  'Joker': 'https://www.youtube.com/embed/t433PEQGErc',
  'Black Panther': 'https://www.youtube.com/embed/xjDjIWPwcPU',
  'Spider-Man: No Way Home': 'https://www.youtube.com/embed/JfVOs4V2T2s',
  'Toy Story 4': 'https://www.youtube.com/embed/Bj4gc5gN7bM',
  'Shang-Chi and the Legend of the Ten Rings': 'https://www.youtube.com/embed/8YjFbMbfXaQ',
  'The Matrix': 'https://www.youtube.com/embed/vKQi3bBA1y8',
  'Titanic': 'https://www.youtube.com/embed/2e-eXJ6HgkQ',
  'Avatar': 'https://www.youtube.com/embed/5PSNL1qE6VY',
  'The Godfather': 'https://www.youtube.com/embed/sY1S34973zA',
  'The Shawshank Redemption': 'https://www.youtube.com/embed/6hB3S9bIaco',
  'Forrest Gump': 'https://www.youtube.com/embed/bLvqoHBptjg',
  'Pulp Fiction': 'https://www.youtube.com/embed/s7EdQ4FqbhY',
  'Fight Club': 'https://www.youtube.com/embed/qtRKdVHc-cE',
  'Star Wars: A New Hope': 'https://www.youtube.com/embed/1g3_CFmnU7k',
  'The Avengers': 'https://www.youtube.com/embed/eOrNdBpGMv8',
  'Guardians of the Galaxy': 'https://www.youtube.com/embed/d96cjJhvlMA',
  'Deadpool': 'https://www.youtube.com/embed/8J6l7eSa6-8'
};

const movieContainer = document.getElementById('movie-container');
const searchInput = document.getElementById('movieSearch');

let allMovies = [];

// Store ratings persistently in the browser
let movieRatings = {};
try {
  movieRatings = JSON.parse(localStorage.getItem('movieRatings')) || {};
} catch (error) {
  console.error('Error loading ratings from localStorage:', error);
}

// Load movie data from the server route
async function loadMovies() {
  if (!movieContainer) return;
  movieContainer.innerHTML = '<p class="movies-status">Loading movies...</p>';
  try {
    const response = await fetch('/api/movies');
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || 'Could not load movie data.');
    }
    allMovies = data.movies || [];
    renderMovies(allMovies);
  } catch (error) {
    console.error('Error fetching movie data:', error);
    movieContainer.innerHTML =
      '<p class="movies-status">Movie data is unavailable right now. Please try again later.</p>';
  }
}

// Render a list of movies
function renderMovies(movieList) {
  if (!movieContainer) return;
  movieContainer.innerHTML = '';
  if (!movieList.length) {
    movieContainer.innerHTML = '<p class="movies-status">No movies found.</p>';
    return;
  }
  movieList.forEach(movie => {
    const trailerUrl = movieTrailers[movie.query] || '';
    createMovieCard(movie, trailerUrl);
  });
}

// Function to create a movie card
function createMovieCard(data, trailerUrl) {
  const movieCard = document.createElement('div');
  movieCard.className = 'movie-card';

  movieCard.innerHTML = `
    <div class="movie-poster-container">
      <img src="${data.Poster}" alt="${data.Title} Poster" class="movie-poster">
      <div class="movie-trailer" style="display: none;">
        <iframe width="560" height="315" src="${trailerUrl}" frameborder="0" allow="accelerometer; autoplay; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>
      </div>
    </div>
    <h2>${data.Title}</h2>
    <div class="rating" data-movie-id="${data.imdbID}">
      ${[5, 4, 3, 2, 1].map(value => `<span class="star" data-value="${value}">&#9733;</span>`).join('')}
    </div>
    <p class="rating-score">Rating: ${movieRatings[data.imdbID] || 0}/5</p>
  `;
  movieContainer.appendChild(movieCard);

  const moviePoster = movieCard.querySelector('.movie-poster-container');
  const movieTrailer = movieCard.querySelector('.movie-trailer');
  const iframe = movieTrailer.querySelector('iframe');

  // Show/hide trailer on hover
  if (trailerUrl) {
    moviePoster.addEventListener('mouseenter', () => {
      iframe.src = `${trailerUrl}?autoplay=1&mute=1`;
      movieTrailer.style.display = 'block';
    });

    moviePoster.addEventListener('mouseleave', () => {
      iframe.src = trailerUrl;
      movieTrailer.style.display = 'none';
    });
  }

  // Star rating functionality
  const ratingStars = movieCard.querySelectorAll('.rating .star');
  const ratingScore = movieCard.querySelector('.rating-score');
  const movieId = data.imdbID;

  // Apply saved ratings
  updateRatingDisplay(movieId, ratingStars, ratingScore);

  // Add click event for rating
  ratingStars.forEach(star => {
    star.addEventListener('click', () => {
      const rating = star.getAttribute('data-value');
      setRating(movieId, rating, ratingStars, ratingScore);
    });
  });
}

// Function to update the rating display
function updateRatingDisplay(movieId, ratingStars, ratingScore) {
  const savedRating = movieRatings[movieId] || 0;
  ratingScore.textContent = `Rating: ${savedRating}/5`;
  ratingStars.forEach(star => {
    const value = parseInt(star.getAttribute('data-value'));
    star.classList.toggle('selected', value <= savedRating);
  });
}

// Function to set and save the rating
function setRating(movieId, rating, ratingStars, ratingScore) {
  movieRatings[movieId] = rating;
  try {
    localStorage.setItem('movieRatings', JSON.stringify(movieRatings));
  } catch (error) {
    console.error('Error saving rating to localStorage:', error);
  }
  updateRatingDisplay(movieId, ratingStars, ratingScore);
}

// Search functionality (filters the loaded movie list by title)
searchInput.addEventListener('input', () => {
  const query = searchInput.value.toLowerCase();
  const filteredMovies = allMovies.filter(movie =>
    (movie.Title || '').toLowerCase().includes(query)
  );
  renderMovies(filteredMovies);
});

// Browse functionality
document.getElementById('browse-movies-btn').addEventListener('click', () => {
  document.getElementById('movies').scrollIntoView({ behavior: 'smooth' });
});

// Load all movies on page load
window.addEventListener('load', loadMovies);
