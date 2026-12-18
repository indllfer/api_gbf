API_TOKEN = ''

API_URL = 'https://api.themoviedb.org/3/discover/movie'
KWORDS_URL = lambda movie_id: f'https://api.themoviedb.org/3/movie/{movie_id}/keywords'

FAST_MODE_KEYWORD_BONUS = 0.5

MAX_CANDIDATE_MOVIES = 10

QUERY_TIMEOUT = 0.1