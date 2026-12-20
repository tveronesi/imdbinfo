from imdbinfo import get_movie
from imdbinfo.locale import set_locale, get_locale
from imdbinfo.models import MovieDetail

imdbId = 'tt8263936'
set_locale('fr')
movie_detail2: MovieDetail | None = get_movie(imdbId)
print(get_locale())
print(movie_detail2.plot)