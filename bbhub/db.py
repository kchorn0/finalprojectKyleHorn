# INF601G - Advanced Programming in Python
# Kyle Horn
# Final Project

"""Connect to the SQLite database and create its tables.

Same pattern as MP5 and the Flask tutorial: one connection per
request, stored in g, closed automatically when the request ends.
"""

# sqlite3 is Python's built-in library for SQLite databases
import sqlite3
# datetime turns saved timestamps back into Python date/time objects
from datetime import datetime

# click is the library Flask uses to make terminal commands
import click
# current_app is the running Flask app (lets us read its settings)
from flask import current_app
# g is a storage spot that lasts for one request; the connection
# is kept here
from flask import g


def get_db():
    """Return the database connection for the current request.

    The connection is stored in g, so calling this again during the
    same request reuses it instead of opening a new one.
    """
    # Only open a new connection if this request doesn't have one yet
    if "db" not in g:
        # Open the database file from the app's DATABASE setting
        g.db = sqlite3.connect(
            # The path to the database file (set in __init__.py)
            current_app.config["DATABASE"],
            # Lets the timestamp converter at the bottom of this file
            # work on columns declared as TIMESTAMP
            detect_types=sqlite3.PARSE_DECLTYPES,
        )
        # Read columns by name, like row["title"], not by number
        g.db.row_factory = sqlite3.Row
        # SQLite ignores foreign keys unless this is turned on for each
        # connection. Without it, ON DELETE CASCADE would do nothing.
        g.db.execute("PRAGMA foreign_keys = ON")

    # Give back the connection (new or reused)
    return g.db


def close_db(e=None):
    """Close the request's database connection, if one was opened.

    Args:
        e: an error Flask may pass in. Not used, but Flask requires
            the parameter.
    """
    # Take the connection out of g (None if none was opened)
    db = g.pop("db", None)

    # Only close it if there was one
    if db is not None:
        # Close the connection
        db.close()


def init_db():
    """Delete any existing data and create fresh tables."""
    # Get a connection to the database
    db = get_db()

    # Open schema.sql, which sits in the bbhub folder next to this file
    with current_app.open_resource("schema.sql") as f:
        # Read the file, turn its bytes into text, and run every SQL
        # command in it
        db.executescript(f.read().decode("utf8"))


# Turn the function below into a terminal command named "init-db"
@click.command("init-db")
def init_db_command():
    """Run the terminal command: flask --app bbhub init-db."""
    # Build the tables
    init_db()
    # Print a success message in the terminal
    click.echo("Initialized the database.")


# Columns declared as TIMESTAMP are saved as text. This converts that
# text back into a Python datetime when we read it (v is the saved
# value as bytes, so .decode() turns it into text first).
sqlite3.register_converter(
    "timestamp", lambda v: datetime.fromisoformat(v.decode())
)


def init_app(app):
    """Connect the database functions to the Flask app.

    Called from create_app() in __init__.py.

    Args:
        app: the Flask app.
    """
    # After every request finishes, run close_db() automatically
    app.teardown_appcontext(close_db)
    # Add "init-db" to the commands the flask terminal tool knows
    app.cli.add_command(init_db_command)
