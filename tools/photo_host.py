"""The one place the photo host is written down.

Frames are served from the raw GitHub host, not from the Pages site. A check that
asks harshucheri.github.io/atlas/photos/... gets a 404 for every city, which looks
exactly like a broken photo set and is not one. So both checkers import the host
from here, and both treat a whole city answering 404 as a wrong host rather than a
wrong city.
"""
BASE = 'https://raw.githubusercontent.com/harshucheri/atlas-photos/main/'
HOST = 'raw.githubusercontent.com'
PREFIX = '/harshucheri/atlas-photos/main/'


def url(path):
    return BASE + str(path or '').lstrip('/')


def looks_like_wrong_host(total, missing):
    """A whole city missing means the host is wrong, not the city."""
    return total >= 3 and missing == total
