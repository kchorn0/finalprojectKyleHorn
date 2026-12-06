# INF601 - Advanced Programming in Python
# Kyle Horn
# Final Project

# This file adds the Dashboard, the site's home page (/). Anyone can view it.
# It brings everything together: the live Blackboard status (API), FHSU's
# important dates (database), maintenance conflicts, uptime, and question counts.

# datetime gives us the current time, to tell upcoming dates from past ones
from datetime import datetime

# Blueprint groups this page's route; render_template builds the HTML page
from flask import Blueprint, render_template

# get_fhsu_status() = live API status (or the last saved status if the API is down)
from .bb_status import get_fhsu_status

# find_conflicts() = maintenance clashes; SAVED_FORMAT = how dates are saved;
# CATEGORY_COLORS = the badge color for each date category
from .dates import CATEGORY_COLORS, SAVED_FORMAT, find_conflicts

# get_db opens the database connection (from db.py)
from .db import get_db

# The blueprint is named "dashboard"
bp = Blueprint("dashboard", __name__)

# The component most FHSU users care about: Blackboard - SaaS (US), picked by its API id
MAIN_COMPONENT_ID = "5phdkkhqhvk1"


# The home page (/)
@bp.route("/")
def index():
    """Show the dashboard."""
    db = get_db()

    # --- Blackboard status (from the API) ---
    # Live status for FHSU's 10 components, plus any open incidents
    status = get_fhsu_status()
    # Find the main component (SaaS US) in that list. next(...) returns the first
    # match, or None if it isn't there (for example, if nothing was ever saved).
    main = next((c for c in status["components"] if c["id"] == MAIN_COMPONENT_ID), None)
    # Count how many of FHSU's components are fully operational right now
    operational = sum(1 for c in status["components"] if c["status"] == "operational")

    # --- Upcoming dates (from the database) ---
    # The current time in the same text format dates are saved in, so we can compare
    now = datetime.now().strftime(SAVED_FORMAT)
    # Every date from now on, soonest first
    upcoming = db.execute(
        "SELECT * FROM important_dates WHERE starts_at >= ? ORDER BY starts_at", (now,)
    ).fetchall()
    # The next maintenance date: the first upcoming "Blackboard Update" date (or None)
    next_maintenance = next((d for d in upcoming if d["category"] == "Blackboard Update"), None)
    # Any other date on the same day as a maintenance date (from dates.py)
    conflicts = find_conflicts(upcoming)

    # --- 30-day uptime (from saved status snapshots) ---
    # (status = 'operational') is 1 when true and 0 when false, so its AVG is the
    # share of checks that were operational. * 100 makes it a percent.
    uptime = db.execute(
        "SELECT AVG(status = 'operational') * 100 AS pct FROM status_snapshots"
        " WHERE checked_at >= datetime('now', 'localtime', '-30 days')"
    ).fetchone()["pct"]

    # --- Question counts (from the database) ---
    # GROUP BY status gives one row per status, e.g. ("Open", 4) and ("Answered", 4)
    counts = db.execute(
        "SELECT status, COUNT(*) AS n FROM questions GROUP BY status"
    ).fetchall()
    # Turn the rows into a dictionary like {"Open": 4, "Answered": 4}
    question_counts = {row["status"]: row["n"] for row in counts}

    # Send everything to the template
    return render_template(
        "dashboard.html",
        status=status,
        main=main,
        operational=operational,
        next_maintenance=next_maintenance,
        conflicts=conflicts,
        upcoming=upcoming[:5],       # only the next 5 dates
        colors=CATEGORY_COLORS,
        uptime=uptime,               # None if there are no snapshots yet
        open_count=question_counts.get("Open", 0),
        answered_count=question_counts.get("Answered", 0),
    )
