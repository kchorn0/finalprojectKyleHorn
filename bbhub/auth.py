# INF601 - Advanced Programming in Python
# Kyle Horn
# Final Project

# This file handles accounts: register, log in, log out, and protecting pages
# so only logged-in users (or only the admin) can see them. It uses Flask-Login.

# functools.wraps keeps a function's name when we wrap it in a decorator (Flask needs the name)
import functools

# Blueprint groups the account pages together; abort stops a request with an error code;
# flash shows a one-time message; redirect sends the browser to another page;
# render_template builds a page from a template; request holds the submitted form;
# url_for builds a URL from a function name
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

# Flask-Login pieces (explained where each one is used below)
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

# All account pages live under /auth, for example /auth/login and /auth/register
bp = Blueprint("auth", __name__, url_prefix="/auth")

# LoginManager is Flask-Login's "who is logged in" handler. It is connected to the
# app in __init__.py with login_manager.init_app(app).
login_manager = LoginManager()
# If someone who is not logged in opens a protected page, send them to the login page
login_manager.login_view = "auth.login"
# Show that "please log in" message as a yellow Bootstrap alert
login_manager.login_message_category = "warning"


# Flask-Login needs a User object, not a plain database row.
# UserMixin adds the standard things Flask-Login expects (is_authenticated, get_id, ...).
class User(UserMixin):
    """A logged-in user, built from one row of the users table."""

    def __init__(self, row):
        # Copy the columns we need from the database row
        self.id = row["id"]
        self.username = row["username"]
        self.role = row["role"]

    # @property lets templates and code write current_user.is_admin (no parentheses)
    @property
    def is_admin(self):
        """True if this user is the admin."""
        return self.role == "admin"


# Flask-Login calls this on every request to turn the user id saved in the
# login cookie back into a User object (this becomes current_user).
@login_manager.user_loader
def load_user(user_id):
    """Look up a user by id. Returns None if the user no longer exists."""
    # ? placeholder keeps this safe from SQL injection
    row = get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    # Build a User if we found the row; None tells Flask-Login "nobody is logged in"
    return User(row) if row else None


# Our own decorator: put @admin_required above a route so only the admin can open it.
# Regular users get "403 Forbidden"; people not logged in are sent to the login page.
def admin_required(view):
    """Allow only the admin to open this page."""

    # wraps(view) copies the original function's name onto wrapped_view
    @functools.wraps(view)
    # Must be logged in first (Flask-Login's own check)
    @login_required
    # **kwargs passes along any URL values (like a question id) to the real page
    def wrapped_view(**kwargs):
        # Logged in, but not the admin: stop with 403 Forbidden
        if not current_user.is_admin:
            abort(403)
        # The admin: run the real page normally
        return view(**kwargs)

    # Return the protected version of the page
    return wrapped_view


# /auth/register page. GET = show the form, POST = the form was submitted.
@bp.route("/register", methods=("GET", "POST"))
def register():
    """Create a new regular (non-admin) account."""
    # Only process the form when it was submitted
    if request.method == "POST":
        # Read what was typed. strip() removes extra spaces around the username.
        username = request.form["username"].strip()
        password = request.form["password"]
        # Start with no error; set one if something is wrong
        error = None

        # Make sure both fields were filled in
        if not username:
            error = "Username is required."
        elif not password:
            error = "Password is required."

        # Only try to save if there were no errors
        if error is None:
            db = get_db()
            try:
                # Save the new user with a hashed password. role is not given, so the
                # database uses its DEFAULT 'user'. Nobody can register as admin.
                db.execute(
                    "INSERT INTO users (username, password) VALUES (?, ?)",
                    (username, generate_password_hash(password)),
                )
                # Actually save the change
                db.commit()
            # username is UNIQUE in schema.sql, so a duplicate causes this error
            except db.IntegrityError:
                error = f"User {username} is already registered."
            # else runs only if the save worked
            else:
                # Green message on the login page, then send them there
                flash("Account created. Please log in.", "success")
                return redirect(url_for("auth.login"))

        # Something was wrong: show the error as a red alert
        flash(error, "danger")

    # GET request (or a failed POST): show the form
    return render_template("auth/register.html")


# /auth/login page. GET = show the form, POST = the form was submitted.
@bp.route("/login", methods=("GET", "POST"))
def login():
    """Log a user in with Flask-Login."""
    # Only process the form when it was submitted
    if request.method == "POST":
        # Read what was typed
        username = request.form["username"].strip()
        password = request.form["password"]
        # Find the user with this username (None if not found)
        row = get_db().execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

        # One vague message for both "no such user" and "wrong password", so
        # strangers can't use the login form to find out which usernames exist
        if row is None or not check_password_hash(row["password"], password):
            flash("Incorrect username or password.", "danger")
        else:
            # Correct: Flask-Login saves this user in the signed login cookie
            login_user(User(row))
            # Welcome message, then go to the home page
            flash(f"Welcome, {row['username']}!", "success")
            return redirect(url_for("index"))

    # GET request (or a failed login): show the form
    return render_template("auth/login.html")


# /auth/logout. POST only, so a link on another website can't log you out
# (logging out changes something, so it should not be a plain GET link).
@bp.route("/logout", methods=("POST",))
# Only someone who is logged in can log out
@login_required
def logout():
    """Log the current user out."""
    # Flask-Login removes the user from the login cookie
    logout_user()
    # Blue message, then go to the home page
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))
