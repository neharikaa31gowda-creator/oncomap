import os

os.environ["ONCOMAP_DATABASE_URL"] = "sqlite:///./test_oncomap.db"
# Remove any stale test DB before the app imports and creates its tables.
for _p in ("test_oncomap.db",):
    try:
        os.remove(_p)
    except FileNotFoundError:
        pass
