# INF601G - Advanced Programming in Python
# Kyle Horn
# Final Project

"""Add the JSON API that the MCP server uses.

These are Flask routes that return JSON (data) instead of HTML pages:

    GET  /api/status   FHSU's Blackboard status (as on the Status page)
    GET  /api/dates    upcoming important dates and any conflicts
    POST /api/dates    add an important date (same checks as the form)

Every route needs the secret API token in the "X-API-Token" header.
"""

# functools.wraps keeps the original function's name when it's
# wrapped in a decorator
import functools
# secrets.compare_digest compares two secrets safely
import secrets
# datetime gives us the current time, to find upcoming dates
from datetime import datetime

# Blueprint groups these routes; current_app reads the app's settings;
# jsonify turns Python data into a JSON reply; request holds the
# headers and JSON the caller sent
from flask import Blueprint, current_app, jsonify, request

# get_fhsu_status() = live status from the Blackboard Status API
from .bb_status import get_fhsu_status
# check_date_form() = the date checks shared with the Add Date form;
# find_conflicts() = maintenance clashes; SAVED_FORMAT = how dates
# are saved
from .dates import SAVED_FORMAT, check_date_form, find_conflicts
# get_db opens the database connection (from db.py)
from .db import get_db

# All of these routes live under /api, e.g. /api/status
bp = Blueprint("api", __name__, url_prefix="/api")


def token_required(view):
    """Only allow requests that send the correct API token.

    A decorator, like admin_required in auth.py, but for the API.
    Instead of a login, the caller must send the secret token.

    Args:
        view: the route function being protected.

    Returns:
        function: the protected version of the route.
    """
    # wraps(view) copies the original function's name onto wrapped_view
    @functools.wraps(view)
    def wrapped_view(**kwargs):
        """Run the route only if the right token was sent."""
        # The real token, from instance/config.py (None if not set)
        expected = current_app.config.get("API_TOKEN")
        # The token the caller sent. A request can only have one
        # "Authorization" header, and the dev box password prompt
        # already uses it, so the token goes in X-API-Token instead.
        # It works just like a Bearer token.
        sent = request.headers.get("X-API-Token", "")
        # Refuse if no token is set up (the API stays switched off) or
        # the tokens don't match. compare_digest is the safe way to
        # compare secrets.
        if not expected or not secrets.compare_digest(sent, expected):
            # 401 Unauthorized, with a short JSON error message
            return jsonify(error="Missing or invalid API token."), 401
        # The token is correct: run the real route
        return view(**kwargs)

    # Hand back the protected version of the route
    return wrapped_view


# GET /api/status
@bp.route("/status")
# Token required
@token_required
def status():
    """Return FHSU's Blackboard status as JSON."""
    # The same dictionary the Status page uses
    data = get_fhsu_status()
    # checked_at is None if the API couldn't be reached
    if data["checked_at"] is not None:
        # It's a Python datetime; turn it into text like
        # "2026-12-06 15:30" so it can be sent as JSON
        data["checked_at"] = data["checked_at"].strftime(SAVED_FORMAT)
    # Send the dictionary back as JSON
    return jsonify(data)


def upcoming_dates():
    """Return every important date from now on, soonest first.

    Used by both date routes below.

    Returns:
        list: important_dates rows.
    """
    # The current time in the same text format dates are saved in
    now = datetime.now().strftime(SAVED_FORMAT)
    # Get only the columns the MCP needs
    return get_db().execute(
        "SELECT id, title, category, starts_at, description"
        " FROM important_dates"
        " WHERE starts_at >= ? ORDER BY starts_at",
        (now,),
    ).fetchall()


# GET /api/dates
@bp.route("/dates")
# Token required
@token_required
def dates():
    """Return the upcoming important dates and any conflicts as JSON."""
    # Get the upcoming dates
    rows = upcoming_dates()
    # Send them back as JSON with any conflicts. dict(row) turns each
    # database row into a normal dictionary that jsonify can send.
    return jsonify(
        dates=[dict(row) for row in rows],
        conflicts=find_conflicts(rows),
    )


# POST /api/dates. The MCP server sends JSON like:
#   {"title": "...", "category": "Other", "day": "2027-01-07",
#    "time": "09:00", "description": "..."}
@bp.route("/dates", methods=("POST",))
# Token required
@token_required
def add_date():
    """Add an important date from JSON and report any conflict."""
    # Read the JSON the caller sent. silent=True gives None (instead of
    # an error) if it isn't valid JSON, and "or {}" turns that into an
    # empty dictionary.
    data = request.get_json(silent=True) or {}

    # Run the exact same checks as the Add Date form
    new_date, error = check_date_form(data)
    # Something was wrong
    if error is not None:
        # 400 Bad Request, with the same message the form would show
        return jsonify(error=error), 400

    # Open the database connection
    db = get_db()
    # Save it; ? placeholders prevent SQL injection
    cursor = db.execute(
        "INSERT INTO important_dates "
        "(title, category, starts_at, description)"
        " VALUES (?, ?, ?, ?)",
        (new_date["title"], new_date["category"],
         new_date["starts_at"], new_date["description"]),
    )
    # Actually save the new row
    db.commit()
    # lastrowid is the id the database just gave the new row
    new_date["id"] = cursor.lastrowid

    # The new date's day ([:10] is just the day, like "2027-01-07")
    day = new_date["starts_at"][:10]
    # Check for conflicts, keeping only the ones on that day
    conflicts = [
        c for c in find_conflicts(upcoming_dates()) if c["day"] == day
    ]

    # 201 Created = the new date was saved
    return jsonify(date=new_date, conflicts=conflicts), 201
