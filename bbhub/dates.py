# INF601G - Advanced Programming in Python
# Kyle Horn
# Final Project

"""Add the Important Dates pages.

/dates/              anyone can see the list of FHSU Blackboard dates
/dates/add           admin only: form to add a new date
/dates/<id>/delete   admin only: delete a date (POST only)

Also holds the helpers shared with the dashboard and the API: the
"central" date format, the maintenance-conflict check, and the
date-form check.
"""

# datetime checks that a typed date/time is real and formats it
from datetime import datetime

# Blueprint groups these routes; flash shows a one-time message;
# redirect sends the browser to another page; render_template builds a
# page; request holds the form; url_for builds a URL from a function
# name
from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

# admin_required (from auth.py) blocks everyone except the admin
from .auth import admin_required
# get_db opens the database connection (from db.py)
from .db import get_db

# All of these pages live under /dates
bp = Blueprint("dates", __name__, url_prefix="/dates")

# The allowed categories, in the order they appear in the form's
# dropdown. These must match the CHECK list in schema.sql.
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
    # blue
    "Course Creation": "primary",
    # green
    "Course Opening": "success",
    # red
    "Course Deletion": "danger",
    # light blue
    "Enrollment Update": "info",
    # yellow
    "Blackboard Update": "warning",
    # gray
    "Other": "secondary",
}

# The format dates are saved in, e.g. "2027-04-01 17:00". It sorts
# correctly as plain text.
SAVED_FORMAT = "%Y-%m-%d %H:%M"


# A template filter lets templates write {{ row.starts_at | central }}.
# app_template_filter makes it work in every template, not just these.
@bp.app_template_filter("central")
def format_central(starts_at):
    """Turn '2027-04-01 17:00' into 'Thu, Apr 1, 2027 – 5:00 PM CT'.

    Args:
        starts_at: a date saved in SAVED_FORMAT.

    Returns:
        str: the friendly Central Time text.
    """
    # Read the saved text back into a datetime object
    when = datetime.strptime(starts_at, SAVED_FORMAT)
    # %I gives "05"; lstrip("0") removes the leading zero to get "5"
    hour = when.strftime("%I").lstrip("0")
    # The day part, e.g. "Thu, Apr 1, 2027". when.day is a plain
    # number (1, not 01).
    day_text = f"{when.strftime('%a, %b')} {when.day}, {when.year}"
    # The time part, e.g. "5:00 PM"
    time_text = f"{hour}:{when.strftime('%M %p')}"
    # Put them together
    return f"{day_text} – {time_text} CT"


def find_conflicts(dates):
    """Find dates on the same day as a Blackboard Update date.

    Blackboard tells FHSU ahead of time when maintenance will happen
    (for example, the first Thursday of each month), and the admin
    posts those as "Blackboard Update" dates. Any OTHER date on one of
    those days is a conflict the admin should know about.

    Args:
        dates: important_dates rows (usually just the upcoming ones).

    Returns:
        list: dictionaries like {"maintenance": ..., "date_title":
        ..., "day": "2027-01-07"}. Empty means no conflicts.
    """
    # Step 1: keep only the maintenance dates (the update days)
    maintenance = [
        row for row in dates if row["category"] == "Blackboard Update"
    ]

    # Step 2: compare each maintenance date with every OTHER date
    conflicts = []
    # Go through each maintenance date
    for maint in maintenance:
        # Compare it with every date
        for row in dates:
            # Skip maintenance dates, or they'd "conflict" with
            # themselves
            if row["category"] == "Blackboard Update":
                # Go on to the next date
                continue
            # Same calendar day? Dates are saved like
            # "2027-01-07 22:00", so the first 10 characters ([:10])
            # are just the day: "2027-01-07".
            if row["starts_at"][:10] == maint["starts_at"][:10]:
                # Remember which maintenance and which date clash, and
                # on what day
                conflicts.append({
                    "maintenance": maint["title"],
                    "date_title": row["title"],
                    "day": row["starts_at"][:10],
                })

    # An empty list means no conflicts
    return conflicts


def check_date_form(form):
    """Check a submitted important date.

    Used by both the Add Date form and the API (POST /api/dates).

    Args:
        form: the submitted fields: title, category, day
            ("2027-04-01"), time ("17:00"), and description. Works
            with the web form (request.form) or the API's JSON.

    Returns:
        tuple: (new_date, None) if everything is valid, or
        (None, "error message").
    """
    # Read each field. .get(..., "") gives "" if a field is missing;
    # strip() removes extra spaces at the ends.
    title = form.get("title", "").strip()
    # The chosen category
    category = form.get("category", "")
    # The day, like "2027-04-01"
    day = form.get("day", "")
    # The time, like "17:00"
    time = form.get("time", "")
    # The optional description
    description = form.get("description", "").strip()

    # The database also has rules, but checking here lets us send
    # back a friendly message instead of an error page.
    # The title was left empty
    if not title:
        # Stop and send back the error
        return None, "Title is required."
    # The category isn't one of the allowed ones
    if category not in CATEGORIES:
        # Stop and send back the error
        return None, "Please choose a category from the list."
    # Make sure the date and time together are real (e.g. not Feb 30)
    try:
        # strptime reads the text (ValueError if it isn't a real date
        # and time); strftime writes it back in our saved format
        starts_at = datetime.strptime(
            f"{day} {time}", SAVED_FORMAT
        ).strftime(SAVED_FORMAT)
    # The date or time wasn't real
    except ValueError:
        # Stop and send back the error
        return None, "Please enter a valid date and time."

    # Everything is valid. "description or None" saves an empty
    # description as NULL.
    new_date = {
        "title": title,
        "category": category,
        "starts_at": starts_at,
        "description": description or None,
    }
    # Send back the checked date and no error
    return new_date, None


# /dates/ page: anyone can view it
@bp.route("/")
def index():
    """List all important dates, split into upcoming and past."""
    # Get every date, soonest first (the saved format sorts as text)
    rows = get_db().execute(
        "SELECT * FROM important_dates ORDER BY starts_at"
    ).fetchall()

    # The current time in the same text format, so we can compare
    now = datetime.now().strftime(SAVED_FORMAT)
    # Dates from now on are upcoming (soonest first)
    upcoming = [row for row in rows if row["starts_at"] >= now]
    # Dates before now are past. [::-1] reverses the list so the most
    # recent is first.
    past = [row for row in rows if row["starts_at"] < now][::-1]

    # Send both lists and the badge colors to the template
    return render_template(
        "dates/index.html",
        upcoming=upcoming,
        past=past,
        colors=CATEGORY_COLORS,
    )


# /dates/add. GET = show the form, POST = the form was submitted.
@bp.route("/add", methods=("GET", "POST"))
# Admin only
@admin_required
def add():
    """Add a new important date."""
    # Only process the form when it was submitted
    if request.method == "POST":
        # Check what was typed (check_date_form is above, shared with
        # the API)
        new_date, error = check_date_form(request.form)

        # Only save if there were no errors
        if error is None:
            # Open the database connection
            db = get_db()
            # Save the date; ? placeholders prevent SQL injection
            db.execute(
                "INSERT INTO important_dates "
                "(title, category, starts_at, description)"
                " VALUES (?, ?, ?, ?)",
                (new_date["title"], new_date["category"],
                 new_date["starts_at"], new_date["description"]),
            )
            # Actually save the new row
            db.commit()
            # Green message
            flash(f'Added "{new_date["title"]}".', "success")
            # Back to the list
            return redirect(url_for("dates.index"))

        # Something was wrong: show the error as a red alert
        flash(error, "danger")

    # GET request (or a failed POST): show the form with the
    # category choices
    return render_template("dates/add.html", categories=CATEGORIES)


# /dates/<id>/delete. POST only (it changes data). <int:date_id> takes
# the number from the URL, e.g. /dates/3/delete -> date_id = 3
@bp.route("/<int:date_id>/delete", methods=("POST",))
# Admin only
@admin_required
def delete(date_id):
    """Delete one important date.

    Args:
        date_id: the id of the date to delete, from the URL.
    """
    # Open the database connection
    db = get_db()
    # Delete the row with this id (does nothing if it doesn't exist)
    db.execute("DELETE FROM important_dates WHERE id = ?", (date_id,))
    # Actually save the change
    db.commit()
    # Blue message
    flash("Date deleted.", "info")
    # Back to the list
    return redirect(url_for("dates.index"))
