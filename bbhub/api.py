# INF601 - Advanced Programming in Python
# Kyle Horn
# Final Project

# This file adds the JSON API that the MCP server (Step 9) uses.
# These are just Flask routes that return JSON (data) instead of HTML pages:
#   GET /api/status    FHSU's Blackboard status (same data as the Status page)
#   GET /api/dates     upcoming important dates, plus any maintenance conflicts
#   POST /api/dates    add an important date (same checks as the Add Date form)
# Every route needs the secret API token in the "X-API-Token" header.

# functools.wraps keeps the original function's name when we wrap it in a decorator
import functools

# secrets.compare_digest compares two secrets safely
import secrets

# datetime gives us the current time, to tell upcoming dates from past ones
from datetime import datetime

# Blueprint groups these routes; current_app reads the app's settings;
# jsonify turns a Python dictionary into a JSON reply; request holds the headers
from flask import Blueprint, current_app, jsonify, request

# get_fhsu_status() = live status from the Blackboard Status API
from .bb_status import get_fhsu_status

# check_date_form() = the date checks shared with the Add Date form;
# find_conflicts() = maintenance clashes; SAVED_FORMAT = how dates are saved
from .dates import SAVED_FORMAT, check_date_form, find_conflicts

# get_db opens the database connection (from db.py)
from .db import get_db

# All of these routes live under /api, for example /api/status
bp = Blueprint("api", __name__, url_prefix="/api")


# A decorator, like admin_required in auth.py, but for the API.
# Instead of a login, the caller must send the secret token in a header.
def token_required(view):
    """Only allow requests that send the correct API token."""
    @functools.wraps(view)
    def wrapped_view(**kwargs):
        # The real token, from instance/config.py (None if it isn't set)
        expected = current_app.config.get("API_TOKEN")
        # The token the caller sent. A request can only have one "Authorization" header,
        # and the dev box password prompt already uses it, so the token goes in
        # X-API-Token instead. It works just like a Bearer token.
        sent = request.headers.get("X-API-Token", "")
        # Refuse if no token is set up (the API stays switched off) or the tokens
        # don't match. compare_digest is the safe way to compare secrets.
        if not expected or not secrets.compare_digest(sent, expected):
            # 401 Unauthorized, with a short JSON error message
            return jsonify(error="Missing or invalid API token."), 401
        # The token is correct: run the real route
        return view(**kwargs)

    return wrapped_view


# GET /api/status
@bp.route("/status")
@token_required
def status():
    """Return FHSU's Blackboard status as JSON."""
    # The same dictionary the Status page uses
    data = get_fhsu_status()
    # checked_at is a Python datetime; turn it into text like "2026-12-06 15:30"
    # so it can be sent as JSON (it's None if the API couldn't be reached)
    if data["checked_at"] is not None:
        data["checked_at"] = data["checked_at"].strftime(SAVED_FORMAT)
    return jsonify(data)


def upcoming_dates():
    """Return every important date from now on, soonest first (used by both routes below)."""
    # The current time in the same text format dates are saved in, so we can compare
    now = datetime.now().strftime(SAVED_FORMAT)
    # Only the columns the MCP needs
    return get_db().execute(
        "SELECT id, title, category, starts_at, description FROM important_dates"
        " WHERE starts_at >= ? ORDER BY starts_at",
        (now,),
    ).fetchall()


# GET /api/dates
@bp.route("/dates")
@token_required
def dates():
    """Return the upcoming important dates and any maintenance conflicts as JSON."""
    rows = upcoming_dates()
    # dict(row) turns each database row into a normal dictionary that jsonify can send
    return jsonify(
        dates=[dict(row) for row in rows],
        conflicts=find_conflicts(rows),
    )


# POST /api/dates
# The MCP server sends JSON like:
#   {"title": "...", "category": "Other", "day": "2027-01-07", "time": "09:00", "description": "..."}
@bp.route("/dates", methods=("POST",))
@token_required
def add_date():
    """Add an important date from JSON, and report any maintenance conflict it causes."""
    # Read the JSON the caller sent. silent=True gives None (instead of an error)
    # if it isn't valid JSON, and "or {}" turns that into an empty dictionary.
    data = request.get_json(silent=True) or {}

    # Run the exact same checks as the Add Date form
    new_date, error = check_date_form(data)
    if error is not None:
        # 400 Bad Request, with the same friendly message the form would show
        return jsonify(error=error), 400

    # Save it. ? placeholders keep this safe from SQL injection.
    db = get_db()
    cursor = db.execute(
        "INSERT INTO important_dates (title, category, starts_at, description)"
        " VALUES (?, ?, ?, ?)",
        (new_date["title"], new_date["category"], new_date["starts_at"], new_date["description"]),
    )
    db.commit()
    # lastrowid is the id the database just gave the new row
    new_date["id"] = cursor.lastrowid

    # Check for conflicts, keeping only the ones on the new date's day
    # ([:10] is just the day part, like "2027-01-07")
    day = new_date["starts_at"][:10]
    conflicts = [c for c in find_conflicts(upcoming_dates()) if c["day"] == day]

    # 201 Created = the new date was saved
    return jsonify(date=new_date, conflicts=conflicts), 201
