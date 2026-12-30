"""PlacePilot practice rules for the historical TCS profile."""

# Each pair shares a skill and a difficulty band. The two concepts must differ.
SKILLS = {
    "A3b": ("Arithmetic", "Proportional reasoning", "Data interpretation", "Rates", "Measurement"),
    "A3c": ("Grammar", "Vocabulary", "Reading", "Editing", "Coherence"),
    "A3d": ("Deduction", "Ordering", "Patterns", "Spatial reasoning", "Constraints"),
    "A3f": ("Algebra", "Counting", "Probability", "Optimization", "Logical reasoning"),
    "A3g": ("Sequence processing", "State tracking"),
}
TIMING = {"A3b": 25, "A3c": 25, "A3d": 25, "A3f": 25, "A3g": 90}
PER_FORM = {
    (section, band, skill): 1
    for section, skills in SKILLS.items() if section != "A3g"
    for skill in skills
    for band in ("easy", "medium", "hard")
}
# Coding has one medium and one hard task per form.
PER_FORM["A3g", "medium", "Sequence processing"] = 1
PER_FORM["A3g", "hard", "State tracking"] = 1
COUNTS = {section: sum(n for key, n in PER_FORM.items() if key[0] == section) for section in SKILLS}
