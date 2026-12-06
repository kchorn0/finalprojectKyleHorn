# INF601 - Advanced Programming in Python
# Kyle Horn
# Final Project

# This file talks to the Blackboard Status API (https://status.blackboard.com).
# It gets the current status and keeps only the 10 components FHSU uses.
# If the API can't be reached, it says so instead of crashing the page.

# datetime gives us the current time (to show when the status was checked)
from datetime import datetime

# requests is the library that calls web APIs from Python (same as MP1 and MP7)
import requests

# current_app is the running Flask app (lets us write to its log)
from flask import current_app

# The dictionary of FHSU's 10 components: {API id: display name}
from .components import FHSU_COMPONENTS

# --- Settings -----------------------------------------------------------------

# The API address. "summary.json" returns components, incidents, and
# scheduled maintenance all in one call. No API key is needed.
SUMMARY_URL = "https://status.blackboard.com/api/v2/summary.json"

# Give up if the API takes longer than this many seconds, so a slow
# Blackboard status site can never freeze our pages
TIMEOUT = 5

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
    try:
        # Send the request; timeout stops waiting after TIMEOUT seconds
        resp = requests.get(SUMMARY_URL, timeout=TIMEOUT)
        # Turn an error code (like 404 or 500) into an exception we catch below
        resp.raise_for_status()
        # Convert the JSON text into Python dictionaries and lists
        return resp.json()
    # RequestException = any network problem; ValueError = the reply wasn't valid JSON
    except (requests.exceptions.RequestException, ValueError) as exc:
        # Write a note in the server log, then return None instead of crashing
        current_app.logger.warning("Blackboard Status API failed: %s", exc)
        return None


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
    """Get FHSU's Blackboard status from the API.

    Returns a dictionary:
        live         True if the API answered, False if it couldn't be reached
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

    # Step 3a: the API failed (or sent nothing we recognize) -> return an empty
    # result with live=False, and the pages show a "can't be reached" message
    if not components:
        return {
            "live": False,
            "checked_at": None,
            "components": [],
            "incidents": [],
            "maintenances": [],
        }

    # Step 3b: the API worked. Keep only incidents that touch at least one FHSU component.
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

    # Same idea for scheduled maintenance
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
