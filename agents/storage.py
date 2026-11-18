"""Select storage explicitly from configuration, without hiding MongoDB outages."""

from agents.librarian import Librarian
from agents.local_librarian import LocalLibrarian
from core.config import get_config


def create_librarian() -> Librarian:
    settings = get_config()
    if settings.MONGODB_URI.strip():
        return Librarian()
    return LocalLibrarian(settings.LOCAL_DB_PATH)
