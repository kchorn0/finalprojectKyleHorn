# INF601 - Advanced Programming in Python
# Kyle Horn
# Final Project

# This file talks to the Blackboard Status API (https://status.blackboard.com).
# It gets the current status, keeps only the 10 components FHSU uses, saves a
# snapshot to the database, and falls back to the last saved status if the API
# is down, so the site never crashes because Blackboard's status site is offline.

# datetime gives us the current time; timedelta lets us say "one hour"
from datetime import datetime, timedelta

# requests is the library that calls web APIs from Python (same as MP1 and MP7)
import requests

# current_app is the running Flask app (lets us read its settings and write to its log)
from flask import current_app

# The dictionary of FHSU's 10 components: {API id: display name}
from .components import FHSU_COMPONENTS

# get_db opens the database connection (from db.py)
from .db import get_db

# --- Settings -----------------------------------------------------------------

# The API address. "summary.json" returns components, incidents, and
# scheduled maintenance all in one call. No API key is needed.
SUMMARY_URL = "https://status.blackboard.com/api/v2/summary.json"

# Give up if the API takes longer than this many seconds, so a slow
# Blackboard status site can never freeze our pages
TIMEOUT = 5

# Save a new snapshot at most this often, so the database doesn't fill up
# with duplicate rows every time someone reloads a page
SNAPSHOT_EVERY = timedelta(hours=1)

# How each API status value is shown on our site: (label, Bootstrap color).
# Red is saved for when a service is actually down (a major outage). Problems
# Blackboard is still working through, where things mostly work, are yellow.
STATUS_STYLES = {
    "operational": ("Operational", "success"),               # green
    "degraded_performance": ("Degraded Performance", "warning"),  # yellow
    "partial_outage": ("Partial Outage", "warning"),         # yellow
    "major_outage": ("Major Outage", "danger"),              # red (down)
    "under_maintenance": ("Under Maintenance", "primary"),   # blue
}

# Incident "impact" values from the API that mean a service is down.
# Only these get a red alert; every other incident gets a yellow one.
DOWN_IMPACTS = ("major", "critical")


# --- Helper functions -----------------------------------------------------------

def describe(status):
    """Return (label, color) for an API status value, e.g. ("Operational", "success")."""
    # .get() returns ("Unknown", "secondary") (gray) for any value we don't recognize
    return STATUS_STYLES.get(status, ("Unknown", "secondary"))


def fetch_summary():
    """Call the Blackboard Status API.

    Returns the API's data as a Python dictionary, or None if anything went wrong
    (no internet, the site is down, it was too slow, or it sent back bad data).
    """
    # Read the API address from the app's settings if one is set, otherwise use the
    # real one. (Tests can point this at a fake address to pretend Blackboard is down.)
    url = current_app.config.get("BB_STATUS_URL", SUMMARY_URL)
    try:
        # Send the request; timeout stops waiting after TIMEOUT seconds
        resp = requests.get(url, timeout=TIMEOUT)
        # Turn an error code (like 404 or 500) into an exception we catch below
        resp.raise_for_status()
        # Convert the JSON text into Python dictionaries and lists
        return resp.json()
    # RequestException = any network problem; ValueError = the reply wasn't valid JSON
    except (requests.exceptions.RequestException, ValueError) as exc:
        # Write a note in the server log, then return None instead of crashing
        current_app.logger.warning("Blackboard Status API failed: %s", exc)
        return None


def save_snapshot(components):
    """Save the current status of each component, at most once per SNAPSHOT_EVERY."""
    db = get_db()
    # Find the time of the most recent saved snapshot (None if there are none yet)
    last = db.execute(
        "SELECT checked_at FROM status_snapshots ORDER BY checked_at DESC LIMIT 1"
    ).fetchone()

    # If we saved one less than an hour ago, skip saving this time
    if last is not None and datetime.now() - last["checked_at"] < SNAPSHOT_EVERY:
        return

    # Save one row per component. checked_at is filled in automatically
    # by the DEFAULT in schema.sql (the current local time).
    for component in components:
        db.execute(
            "INSERT INTO status_snapshots (component_id, component_name, status) VALUES (?, ?, ?)",
            (component["id"], component["name"], component["status"]),
        )
    # Actually save the rows
    db.commit()


def last_known_status():
    """Read the newest saved status for each component from the database.

    Used when the API is down. Returns a list of component dictionaries in the
    same order as FHSU_COMPONENTS, plus the time those rows were saved.
    """
    # For each component, MAX(id) is its newest row (ids only ever go up).
    # The outer query then fetches those newest rows.
    rows = get_db().execute(
        "SELECT component_id, status, checked_at FROM status_snapshots"
        " WHERE id IN (SELECT MAX(id) FROM status_snapshots GROUP BY component_id)"
    ).fetchall()

    # Turn the rows into a dictionary keyed by component id, for easy lookup
    saved = {row["component_id"]: row for row in rows}

    # Build the list in FHSU_COMPONENTS order, skipping any component never saved
    components = []
    for component_id, name in FHSU_COMPONENTS.items():
        if component_id in saved:
            components.append(make_component(component_id, name, saved[component_id]["status"]))

    # The oldest of the saved times is the honest "as of" time for the whole list
    times = [row["checked_at"] for row in rows]
    as_of = min(times) if times else None
    return components, as_of


def make_component(component_id, name, status):
    """Bundle one component's details into a dictionary for the templates."""
    label, color = describe(status)
    return {"id": component_id, "name": name, "status": status, "label": label, "color": color}


def affected_fhsu_components(item):
    """Return the names of FHSU components an incident or maintenance affects."""
    # Each incident/maintenance lists the components it touches. Keep only ours.
    return [
        FHSU_COMPONENTS[c["id"]]
        for c in item.get("components", [])
        if c.get("id") in FHSU_COMPONENTS
    ]


# --- The main function the pages call -------------------------------------------

def get_fhsu_status():
    """Get FHSU's Blackboard status: live from the API, or the last saved status.

    Returns a dictionary:
        live         True if the data came from the API just now, False if saved
        checked_at   when the data was checked (a datetime), or None
        components   list of {id, name, status, label, color} for FHSU's components
        incidents    open incidents that affect at least one FHSU component
        maintenances scheduled maintenance that affects at least one FHSU component
    """
    # Step 1: try the API
    data = fetch_summary()

    # Step 2: if it worked, keep only FHSU's components (matched by id)
    components = []
    if data is not None:
        # Make a quick lookup of {component id: status} from everything the API sent
        api_status = {c.get("id"): c.get("status") for c in data.get("components", [])}
        # Go through OUR list in order and pick out each one's status
        for component_id, name in FHSU_COMPONENTS.items():
            if component_id in api_status:
                components.append(make_component(component_id, name, api_status[component_id]))

    # Step 3a: the API worked and had our components -> save a snapshot and return live data
    if components:
        save_snapshot(components)

        # Keep only incidents that touch at least one FHSU component
        incidents = []
        for incident in data.get("incidents", []):
            affects = affected_fhsu_components(incident)
            if affects:
                incidents.append({
                    "name": incident.get("name"),
                    "status": incident.get("status"),    # e.g. "investigating", "identified"
                    "impact": incident.get("impact"),    # e.g. "minor", "major"
                    # Alert color: red only if the impact means something is down, else yellow
                    "color": "danger" if incident.get("impact") in DOWN_IMPACTS else "warning",
                    "url": incident.get("shortlink"),    # link to the full incident on Blackboard's site
                    "affects": affects,
                })

        # Same idea for scheduled maintenance (used for the conflict banner in Step 7)
        maintenances = []
        for maint in data.get("scheduled_maintenances", []):
            affects = affected_fhsu_components(maint)
            if affects:
                maintenances.append({
                    "name": maint.get("name"),
                    "scheduled_for": maint.get("scheduled_for"),      # start time (text with time zone)
                    "scheduled_until": maint.get("scheduled_until"),  # end time
                    "url": maint.get("shortlink"),
                    "affects": affects,
                })

        return {
            "live": True,
            "checked_at": datetime.now(),
            "components": components,
            "incidents": incidents,
            "maintenances": maintenances,
        }

    # Step 3b: the API failed (or sent nothing we recognize) -> use the last saved status
    components, as_of = last_known_status()
    return {
        "live": False,
        "checked_at": as_of,
        "components": components,
        "incidents": [],      # we can't know current incidents without the API
        "maintenances": [],
    }
