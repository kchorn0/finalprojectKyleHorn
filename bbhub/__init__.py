# INF601 - Advanced Programming in Python
# Kyle Horn
# Final Project

# This file makes the bbhub folder a Python package and builds the Flask app.

# os lets us build file paths and create folders
import os

# Flask creates the web app
from flask import Flask


# Application factory: Flask looks for a function named create_app() to build the app.
def create_app(test_config=None):
    """Create and configure the FHSU Blackboard Support Hub Flask app."""
    # Create the app. instance_relative_config=True means private files
    # (like the database later on) are stored in the instance/ folder.
    app = Flask(__name__, instance_relative_config=True)

    # Default settings. "dev" is only for local development; the real
    # secret key will come from instance/config.py on the server.
    app.config.from_mapping(
        SECRET_KEY="dev",
        DATABASE=os.path.join(app.instance_path, "bbhub.sqlite"),
    )

    # Normal run: load instance/config.py if it exists (not pushed to GitHub)
    if test_config is None:
        app.config.from_pyfile("config.py", silent=True)
    # Testing: use the settings that were passed in instead
    else:
        app.config.update(test_config)

    # Make sure the instance/ folder exists so the database has a place to go
    os.makedirs(app.instance_path, exist_ok=True)

    # Connect the database functions and the "init-db" command to the app
    from . import db
    db.init_app(app)

    # Add the "seed-db" command that loads the sample data
    from . import seed
    app.cli.add_command(seed.seed_db_command)

    # Connect Flask-Login and the account pages (/auth/...) to the app
    from . import auth
    auth.login_manager.init_app(app)
    app.register_blueprint(auth.bp)

    # Add the Blackboard Status page (/status)
    from . import status
    app.register_blueprint(status.bp)

    # Add the Important Dates pages (/dates/...)
    from . import dates
    app.register_blueprint(dates.bp)

    # Add the Questions pages (/questions/...)
    from . import questions
    app.register_blueprint(questions.bp)

    # Add the Dashboard, the home page (/)
    from . import dashboard
    app.register_blueprint(dashboard.bp)

    # Add the JSON API the MCP server uses (/api/...)
    from . import api
    app.register_blueprint(api.bp)

    # Let url_for("index") mean the dashboard, so the navbar brand link and the
    # redirects after login/logout keep working (same idea as MP5)
    app.add_url_rule("/", endpoint="index")

    # Hand the finished app back to Flask so it can run it
    return app
