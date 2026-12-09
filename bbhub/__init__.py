# INF601G - Advanced Programming in Python
# Kyle Horn
# Final Project

"""Build the FHSU Blackboard Support Hub Flask app.

Having this file makes the bbhub folder a Python package. It holds the
application factory, create_app(), which Flask calls to build the app:
it loads the settings, connects the database, and plugs in each part
of the site (a "blueprint").
"""

# os builds file paths and creates folders
import os

# Flask is the class that creates the web app
from flask import Flask


def create_app(test_config=None):
    """Create and configure the FHSU Blackboard Support Hub app.

    Flask looks for a function named create_app() when you run
    "flask --app bbhub run" (this is called an application factory).

    Args:
        test_config: settings to use instead of instance/config.py,
            for testing. None for a normal run.

    Returns:
        Flask: the finished app.
    """
    # Create the app. instance_relative_config=True means private
    # files (config.py and the database) live in the instance/ folder.
    app = Flask(__name__, instance_relative_config=True)

    # Default settings, used unless instance/config.py replaces them
    app.config.from_mapping(
        # Signs the login cookie. "dev" is only for local testing; the
        # server uses a real secret key from instance/config.py.
        SECRET_KEY="dev",
        # Where the SQLite database file is saved
        DATABASE=os.path.join(app.instance_path, "bbhub.sqlite"),
    )

    # Normal run: no test settings were passed in
    if test_config is None:
        # Load instance/config.py (SECRET_KEY, API_TOKEN) if it exists.
        # silent=True means no error if the file isn't there.
        app.config.from_pyfile("config.py", silent=True)
    # Testing: test settings were passed in
    else:
        # Use the test settings instead
        app.config.update(test_config)

    # Make sure the instance/ folder exists so the database has a
    # place to go. exist_ok=True means no error if it already exists.
    os.makedirs(app.instance_path, exist_ok=True)

    # Each part of the site is imported here, inside the function
    # (the pattern from the Flask tutorial and MP5), so it's only
    # loaded once the app exists.

    # The database helpers (db.py)
    from . import db
    # Close the database after each request; add "init-db" command
    db.init_app(app)

    # The sample data command (seed.py)
    from . import seed
    # Add the "seed-db" terminal command
    app.cli.add_command(seed.seed_db_command)

    # Accounts and Flask-Login (auth.py)
    from . import auth
    # Connect Flask-Login, which tracks who is logged in
    auth.login_manager.init_app(app)
    # Add the account pages (/auth/register, /auth/login, ...)
    app.register_blueprint(auth.bp)

    # The Blackboard Status page (status.py)
    from . import status
    # Add the /status page
    app.register_blueprint(status.bp)

    # The Important Dates pages (dates.py)
    from . import dates
    # Add the /dates/... pages
    app.register_blueprint(dates.bp)

    # The Questions pages (questions.py)
    from . import questions
    # Add the /questions/... pages
    app.register_blueprint(questions.bp)

    # The Dashboard (dashboard.py)
    from . import dashboard
    # Add the home page (/)
    app.register_blueprint(dashboard.bp)

    # The JSON API the MCP server uses (api.py)
    from . import api
    # Add the /api/... routes
    app.register_blueprint(api.bp)

    # Let url_for("index") mean the dashboard, so the navbar links and
    # the redirects after login/logout work (same idea as MP5)
    app.add_url_rule("/", endpoint="index")

    # Hand the finished app back to Flask so it can run it
    return app
