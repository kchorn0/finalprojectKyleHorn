# INF601 - Advanced Programming in Python
# Kyle Horn
# Final Project

# This file adds the Important Dates pages:
#   /dates/                  anyone can see the list of FHSU Blackboard dates
#   /dates/add               admin only: form to add a new date
#   /dates/<id>/delete       admin only: delete a date (POST only)

# datetime lets us check that a typed date/time is real and format it nicely
from datetime import datetime

# Blueprint groups these routes; flash shows a one-time message; redirect sends the
# browser to another page; render_template builds a page; request holds the form;
# url_for builds a URL from a function name
from flask import Blueprint, flash, redirect, render_template, request, url_for

# admin_required (from auth.py) blocks everyone except the admin
from .auth import admin_required

# get_db opens the database connection (from db.py)
from .db import get_db

# All of these pages live under /dates
bp = Blueprint("dates", __name__, url_prefix="/dates")

# The allowed categories, in the order they appear in the form's dropdown.
# These must match the CHECK list in schema.sql.
CATEGORIES = [
    "Course Creation",
    "Course Opening",
    "Course Deletion",
    "Enrollment Update",
    "Blackboard Update",
    "Other",
]

# The Bootstrap badge color for each category
CATEGORY_COLORS = {
    "Course Creation": "primary",     # blue
    "Course Opening": "success",      # green
    "Course Deletion": "danger",      # red
    "Enrollment Update": "info",      # light blue
    "Blackboard Update": "warning",   # yellow
    "Other": "secondary",             # gray
}

# The format dates are saved in, e.g. "2027-04-01 17:00" (sorts correctly as text)
SAVED_FORMAT = "%Y-%m-%d %H:%M"


# A template filter lets templates write {{ row.starts_at | central }}.
# app_template_filter makes it available in every template, not just these pages.
@bp.app_template_filter("central")
def format_central(starts_at):
    """Turn '2027-04-01 17:00' into 'Thu, Apr 1, 2027 – 5:00 PM CT'."""
    # Read the saved text back into a datetime object
    when = datetime.strptime(starts_at, SAVED_FORMAT)
    # %I gives "05"; lstrip("0") removes the leading zero to get "5"
    hour = when.strftime("%I").lstrip("0")
    # Build the friendly text. when.day is a plain number (1, not 01).
    return f"{when.strftime('%a, %b')} {when.day}, {when.year} – {hour}:{when.strftime('%M %p')} CT"


# /dates/ page: anyone can view it
@bp.route("/")
def index():
    """List all important dates, split into upcoming and past."""
    # Get every date, soonest first. The saved format sorts correctly as text.
    rows = get_db().execute(
        "SELECT * FROM important_dates ORDER BY starts_at"
    ).fetchall()

    # The current time in the same text format, so we can compare them directly
    now = datetime.now().strftime(SAVED_FORMAT)
    # Dates from now on are upcoming (soonest first)
    upcoming = [row for row in rows if row["starts_at"] >= now]
    # Dates before now are past. [::-1] reverses the list so the most recent is first.
    past = [row for row in rows if row["starts_at"] < now][::-1]

    # Send both lists and the badge colors to the template
    return render_template(
        "dates/index.html", upcoming=upcoming, past=past, colors=CATEGORY_COLORS
    )


# /dates/add page. GET = show the form, POST = the form was submitted. Admin only.
@bp.route("/add", methods=("GET", "POST"))
@admin_required
def add():
    """Add a new important date."""
    # Only process the form when it was submitted
    if request.method == "POST":
        # Read what was typed. strip() removes extra spaces at the ends.
        title = request.form["title"].strip()
        category = request.form["category"]
        day = request.form["day"]            # from <input type="date">, like "2027-04-01"
        time = request.form["time"]          # from <input type="time">, like "17:00"
        description = request.form["description"].strip()
        # Start with no error; set one if something is wrong
        error = None

        # Check each field. The database also has rules, but checking here lets us
        # show a friendly message instead of an error page.
        if not title:
            error = "Title is required."
        elif category not in CATEGORIES:
            error = "Please choose a category from the list."
        else:
            try:
                # Make sure the date and time together are real (e.g. not Feb 30).
                # strptime raises ValueError if they aren't.
                starts_at = datetime.strptime(f"{day} {time}", SAVED_FORMAT).strftime(SAVED_FORMAT)
            except ValueError:
                error = "Please enter a valid date and time."

        # Only save if there were no errors
        if error is None:
            db = get_db()
            # ? placeholders keep this safe from SQL injection.
            # "description or None" saves an empty description as NULL.
            db.execute(
                "INSERT INTO important_dates (title, category, starts_at, description)"
                " VALUES (?, ?, ?, ?)",
                (title, category, starts_at, description or None),
            )
            # Actually save the new row
            db.commit()
            # Green message, then back to the list
            flash(f'Added "{title}".', "success")
            return redirect(url_for("dates.index"))

        # Something was wrong: show the error as a red alert
        flash(error, "danger")

    # GET request (or a failed POST): show the form with the category choices
    return render_template("dates/add.html", categories=CATEGORIES)


# /dates/<id>/delete. POST only (it changes data), admin only.
# <int:date_id> takes the number from the URL, e.g. /dates/3/delete -> date_id = 3
@bp.route("/<int:date_id>/delete", methods=("POST",))
@admin_required
def delete(date_id):
    """Delete one important date."""
    db = get_db()
    # Delete the row with this id (does nothing if it doesn't exist)
    db.execute("DELETE FROM important_dates WHERE id = ?", (date_id,))
    # Actually save the change
    db.commit()
    # Blue message, then back to the list
    flash("Date deleted.", "info")
    return redirect(url_for("dates.index"))
