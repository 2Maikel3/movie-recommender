from tmdb_client import TMDBClient


client = TMDBClient()

movie = client.get_movie(27205)

print(movie["title"])
print(movie["release_date"])
print(movie["vote_average"])
print(movie["vote_count"])