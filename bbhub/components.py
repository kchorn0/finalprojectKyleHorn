# INF601 - Advanced Programming in Python
# Kyle Horn
# Final Project

# The Blackboard components FHSU uses, picked by their unique API id.
# Names repeat across regions in the API (for example, "Blackboard - Institution
# Page" appears 5 times), so we match by id and use our own display names.
#
# The order below is the order they appear on the site (most important first).
# Python dictionaries keep the order they are written in.

FHSU_COMPONENTS = {
    "5phdkkhqhvk1": "Blackboard - SaaS (US)",                   # 1 (Americas group)
    "ws8rt2vbgv87": "BB Annotate (Americas)",                   # 2 (Americas group)
    "ts4vjz263b6d": "Blackboard - Institution Page (Americas)",  # 3 (Americas group)
    "r1k7txgh9495": "Ally - North America",                     # 4 (Americas group)
    "s92ztfgrgm4t": "Blackboard - Mobile Services (Americas)",  # 5 (Americas group)
    "5h24bz6ry2ps": "Blackboard Help (Website)",                # 6 (Global group)
    "s7922nyb31zf": "Illuminate",                               # 7 (Global group)
    "1y8dvtyh3j0l": "SafeAssign",                               # 8 (Global group)
    "f5xmjtqxd7ys": "Blackboard - SaaS - Global",               # 9 (Global group)
    "kpkf58h9s5gd": "Blackboard - Institution Page (Global)",   # 10 (Global group)
}
