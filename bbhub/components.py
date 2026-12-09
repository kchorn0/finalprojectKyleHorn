# INF601G - Advanced Programming in Python
# Kyle Horn
# Final Project

"""The 10 Blackboard components FHSU uses, picked by their API id.

Names repeat across regions in the Blackboard Status API (for example,
"Blackboard - Institution Page" appears 5 times), so we match each
component by its unique id and use our own display names.

The order below is the order they appear on the site (most important
first). Python dictionaries keep the order they are written in.
"""

# {API id: display name}. The number is the order on the site and the
# group is the section it belongs to on status.blackboard.com.
FHSU_COMPONENTS = {
    # 1 (Americas group)
    "5phdkkhqhvk1": "Blackboard - SaaS (US)",
    # 2 (Americas group)
    "ws8rt2vbgv87": "BB Annotate (Americas)",
    # 3 (Americas group)
    "ts4vjz263b6d": "Blackboard - Institution Page (Americas)",
    # 4 (Americas group)
    "r1k7txgh9495": "Ally - North America",
    # 5 (Americas group)
    "s92ztfgrgm4t": "Blackboard - Mobile Services (Americas)",
    # 6 (Global group)
    "5h24bz6ry2ps": "Blackboard Help (Website)",
    # 7 (Global group)
    "s7922nyb31zf": "Illuminate",
    # 8 (Global group)
    "1y8dvtyh3j0l": "SafeAssign",
    # 9 (Global group)
    "f5xmjtqxd7ys": "Blackboard - SaaS - Global",
    # 10 (Global group)
    "kpkf58h9s5gd": "Blackboard - Institution Page (Global)",
}
