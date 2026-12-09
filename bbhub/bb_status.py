# INF601G - Advanced Programming in Python
# Kyle Horn
# Final Project

"""Talk to the Blackboard Status API (https://status.blackboard.com).

Gets the current status and keeps only the 10 components FHSU uses.
If the API can't be reached, it says so instead of crashing the page.
"""

# datetime gives us the current time (when the status was checked)
from datetime import datetime

# requests calls web APIs from Python (same as MP1 and MP7)
import requests
# current_app is the running Flask app (lets us write to its log)
from flask import current_app

# The dictionary of FHSU's 10 components: {API id: display name}
from .components import FHSU_COMPONENTS

# --- Settings ---------------------------------------------------------

# The API address. "summary.json" returns every component and open
# incident in one call. No API key is needed.
SUMMARY_URL = "https://status.blackboard.com/api/v2/summary.json"

# Give up if the API takes longer than this many seconds, so a slow
# Blackboard status site can never freeze our pages
TIMEOUT = 5

# How each API status value is shown on our site: (label, Bootstrap
# color). Red is saved for when a service is actually down (a major
# outage). Problems where things mostly still work are yellow.
STATUS_STYLES = {
    # green
    "operational": ("Operational", "success"),
    # yellow
    "degraded_performance": ("Degraded Performance", "warning"),
    # yellow
    "partial_outage": ("Partial Outage", "warning"),
    # red (down)
    "major_outage": ("Major Outage", "danger"),
    # blue
    "under_maintenance": ("Under Maintenance", "primary"),
}

# Incident "impact" values from the API that mean a service is down.
# Only these get a red alert; every other incident gets a yellow one.
DOWN_IMPACTS = ("major", "critical")


# --- Helper functions -------------------------------------------------

def describe(status):
    """Return (label, color) for an API status value.

    Args:
        status: an API status value, e.g. "operational".

    Returns:
        tuple: e.g. ("Operational", "success").
    """
    # Look up the style; .get() gives ("Unknown", "secondary") (gray)
    # for any value we don't recognize
    return STATUS_STYLES.get(status, ("Unknown", "secondary"))


def fetch_summary():
    """Call the Blackboard Status API.

    Returns:
        dict or None: the API's data, or None if anything went wrong
        (no internet, the site is down, it was too slow, or it sent
        back bad data).
    """
    # Try the request; any problem jumps to the except below
    try:
        # Send the request; timeout stops waiting after TIMEOUT seconds
        resp = requests.get(SUMMARY_URL, timeout=TIMEOUT)
        # Turn an error code (like 404 or 500) into an exception
        resp.raise_for_status()
        # Convert the JSON text into Python dictionaries and lists
        return resp.json()
    # RequestException = any network problem;
    # ValueError = the reply wasn't valid JSON
    except (requests.exceptions.RequestException, ValueError) as exc:
        # Write a note in the server log
        current_app.logger.warning("Blackboard Status API failed: %s",
                                   exc)
        # Return None instead of crashing
        return None


def make_component(component_id, name, status):
    """Bundle one component's details into a dictionary.

    Args:
        component_id: the component's API id.
        name: our display name for it.
        status: its API status value, e.g. "operational".

    Returns:
        dict: {id, name, status, label, color} for the templates.
    """
    # Get the label and color for this status
    label, color = describe(status)
    # Put everything the templates need in one dictionary
    return {
        "id": component_id,
        "name": name,
        "status": status,
        "label": label,
        "color": color,
    }


def affected_fhsu_components(item):
    """Return the names of FHSU components an incident affects.

    Args:
        item: one incident from the API.

    Returns:
        list: our display names of the FHSU components it touches.
    """
    # Each incident lists the components it touches. Keep only ours.
    return [
        # Use our own display name for the component
        FHSU_COMPONENTS[c["id"]]
        # Go through every component the incident lists
        for c in item.get("components", [])
        # Keep it only if its id is one of FHSU's
        if c.get("id") in FHSU_COMPONENTS
    ]


# --- The main function the pages call ---------------------------------

def get_fhsu_status():
    """Get FHSU's Blackboard status from the API.

    Returns:
        dict: with these keys
            live        True if the API answered, False if not
            checked_at  when it was checked (a datetime), or None
            components  {id, name, status, label, color} for each
                        FHSU component
            incidents   open incidents that affect FHSU
    """
    # Step 1: try the API
    data = fetch_summary()

    # Step 2: if it worked, keep only FHSU's components (matched by id)
    components = []
    # Only look at the data if the API answered
    if data is not None:
        # A quick lookup of {component id: status} for everything the
        # API sent
        api_status = {
            c.get("id"): c.get("status")
            for c in data.get("components", [])
        }
        # Go through OUR list in order
        for component_id, name in FHSU_COMPONENTS.items():
            # Skip any component the API didn't send
            if component_id in api_status:
                # Add its details to our list
                components.append(make_component(
                    component_id, name, api_status[component_id]
                ))

    # Step 3a: the API failed (or sent nothing we recognize), so the
    # pages will show a "can't be reached" message
    if not components:
        # An empty result with live=False
        return {
            "live": False,
            "checked_at": None,
            "components": [],
            "incidents": [],
        }

    # Step 3b: the API worked. Keep only incidents that touch at least
    # one FHSU component.
    incidents = []
    # Go through every open incident the API sent
    for incident in data.get("incidents", []):
        # Which FHSU components it affects (empty list if none)
        affects = affected_fhsu_components(incident)
        # Keep it only if it affects at least one of ours
        if affects:
            # Add the details the pages need
            incidents.append({
                # The incident's title
                "name": incident.get("name"),
                # e.g. "investigating", "identified"
                "status": incident.get("status"),
                # e.g. "minor", "major"
                "impact": incident.get("impact"),
                # Alert color: red only if the impact means something
                # is down, otherwise yellow
                "color": ("danger"
                          if incident.get("impact") in DOWN_IMPACTS
                          else "warning"),
                # Link to the full incident on Blackboard's site
                "url": incident.get("shortlink"),
                # Our names of the FHSU components it affects
                "affects": affects,
            })

    # Return the live result
    return {
        "live": True,
        "checked_at": datetime.now(),
        "components": components,
        "incidents": incidents,
    }
