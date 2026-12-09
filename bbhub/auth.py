# INF601G - Advanced Programming in Python
# Kyle Horn
# Final Project

"""Accounts: register, log in, log out, and protect pages.

Uses Flask-Login to remember who is logged in. Pages can be limited
to logged-in users (@login_required) or to the admin only
(@admin_required, defined here).
"""

# functools.wraps keeps a function's name when it's wrapped in a
# decorator (Flask uses that name as the route's name for url_for)
import functools

# Blueprint groups the account pages; abort stops a request with an
# error code; flash shows a one-time message; redirect sends the
# browser to another page; render_template builds a page from a
# template; request holds the submitted form; url_for builds a URL
# from a function name
from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
# Flask-Login pieces (each is explained where it's used below)
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
# check_password_hash compares a typed password to the saved hash;
# generate_password_hash scrambles a new password before saving it
from werkzeug.security import check_password_hash, generate_password_hash

# get_db gives us the database connection (from db.py)
from .db import get_db

# All account pages live under /auth, e.g. /auth/login
bp = Blueprint("auth", __name__, url_prefix="/auth")

# LoginManager is Flask-Login's "who is logged in" handler. It is
# connected to the app in __init__.py with login_manager.init_app(app).
login_manager = LoginManager()
# Someone not logged in who opens a protected page goes to login
login_manager.login_view = "auth.login"
# Show the "please log in" message as a yellow Bootstrap alert
login_manager.login_message_category = "warning"


class User(UserMixin):
    """A logged-in user, built from one row of the users table.

    Flask-Login needs a User object, not a plain database row.
    UserMixin adds the standard things Flask-Login expects
    (is_authenticated, get_id, ...).
    """

    def __init__(self, row):
        """Copy the columns we need from the database row.

        Args:
            row: one row from the users table.
        """
        # The user's id number (Flask-Login saves this in the cookie)
        self.id = row["id"]
        # The user's username (shown in the navbar)
        self.username = row["username"]
        # "admin" or "user"
        self.role = row["role"]

    # @property lets code and templates write current_user.is_admin
    # without parentheses, like a normal value
    @property
    def is_admin(self):
        """Return True if this user is the admin."""
        # Compare the role; gives True or False
        return self.role == "admin"


# Flask-Login calls this on every request to turn the user id saved in
# the login cookie back into a User object (this becomes current_user)
@login_manager.user_loader
def load_user(user_id):
    """Look up a user by id.

    Args:
        user_id: the id saved in the login cookie.

    Returns:
        User or None: None if the user no longer exists.
    """
    # Find the user's row; the ? placeholder prevents SQL injection
    row = get_db().execute(
        "SELECT * FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    # A User if the row was found; None means "nobody is logged in"
    return User(row) if row else None


def admin_required(view):
    """Allow only the admin to open a page (a decorator).

    Put @admin_required above a route. Regular users get "403
    Forbidden"; people not logged in are sent to the login page.

    Args:
        view: the route function being protected.

    Returns:
        function: the protected version of the route.
    """
    # wraps(view) copies the original function's name onto wrapped_view
    @functools.wraps(view)
    # Must be logged in first (Flask-Login's own check)
    @login_required
    def wrapped_view(**kwargs):
        """Run the page only if the current user is the admin."""
        # Logged in, but not the admin
        if not current_user.is_admin:
            # Stop with 403 Forbidden
            abort(403)
        # The admin: run the real page. **kwargs passes along any URL
        # values (like a question id).
        return view(**kwargs)

    # Hand back the protected version of the page
    return wrapped_view


# /auth/register. GET = show the form, POST = the form was submitted.
@bp.route("/register", methods=("GET", "POST"))
def register():
    """Create a new regular (non-admin) account."""
    # Only process the form when it was submitted
    if request.method == "POST":
        # The typed username; strip() removes spaces at the ends
        username = request.form["username"].strip()
        # The typed password (kept exactly as typed)
        password = request.form["password"]
        # Start with no error; set one if something is wrong
        error = None

        # The username box was left empty
        if not username:
            # Remember the error
            error = "Username is required."
        # The password box was left empty
        elif not password:
            # Remember the error
            error = "Password is required."

        # Only try to save if there were no errors
        if error is None:
            # Open the database connection
            db = get_db()
            # Try to save; a duplicate username raises an error
            try:
                # Save the new user with a hashed password. role isn't
                # given, so the database uses its DEFAULT 'user'.
                # Nobody can register as admin.
                db.execute(
                    "INSERT INTO users (username, password) VALUES (?, ?)",
                    (username, generate_password_hash(password)),
                )
                # Actually save the change
                db.commit()
            # username is UNIQUE in schema.sql, so duplicates land here
            except db.IntegrityError:
                # Remember the error
                error = f"User {username} is already registered."
            # else runs only if the save worked
            else:
                # Green message for the login page
                flash("Account created. Please log in.", "success")
                # Send the browser to the login page
                return redirect(url_for("auth.login"))

        # Something was wrong: show the error as a red alert
        flash(error, "danger")

    # GET request (or a failed POST): show the form
    return render_template("auth/register.html")


# /auth/login. GET = show the form, POST = the form was submitted.
@bp.route("/login", methods=("GET", "POST"))
def login():
    """Log a user in with Flask-Login."""
    # Only process the form when it was submitted
    if request.method == "POST":
        # The typed username, without spaces at the ends
        username = request.form["username"].strip()
        # The typed password
        password = request.form["password"]
        # Find the user with this username (None if not found)
        row = get_db().execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

        # One vague message for both "no such user" and "wrong
        # password", so strangers can't find out which usernames exist
        if row is None or not check_password_hash(row["password"],
                                                  password):
            # Red error message
            flash("Incorrect username or password.", "danger")
        # The username and password are correct
        else:
            # Flask-Login saves this user in the signed login cookie
            login_user(User(row))
            # Green welcome message
            flash(f"Welcome, {row['username']}!", "success")
            # Go to the home page (the dashboard)
            return redirect(url_for("index"))

    # GET request (or a failed login): show the form
    return render_template("auth/login.html")


# /auth/logout. POST only, so a link on another website can't log you
# out (logging out changes something, so it shouldn't be a GET link)
@bp.route("/logout", methods=("POST",))
# Only someone who is logged in can log out
@login_required
def logout():
    """Log the current user out."""
    # Flask-Login removes the user from the login cookie
    logout_user()
    # Blue message
    flash("You have been logged out.", "info")
    # Go to the home page
    return redirect(url_for("index"))
