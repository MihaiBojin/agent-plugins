"""Communication guideline catalog and profile rendering."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "policy"
TYPES = ("structure", "brevity", "risk", "language")


def catalog():
    guidelines = json.loads((ROOT / "guidelines.json").read_text(encoding="utf-8"))
    profiles = json.loads((ROOT / "profiles.json").read_text(encoding="utf-8"))
    ids = [entry["id"] for entry in guidelines]
    if any(entry.get("type") not in TYPES for entry in guidelines):
        raise ValueError("invalid guideline type")
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate guideline ID")
    if any(len(set(profile["guidelines"])) != len(profile["guidelines"])
           or not set(profile["guidelines"]).issubset(ids)
           for profile in profiles.values()):
        raise ValueError("invalid profile guideline references")
    return guidelines, profiles


def names():
    return tuple(catalog()[1])


def effective_guidelines(profile, overrides=None, style='plain'):
    guidelines, profiles = catalog()
    selected = set(profiles[profile]["guidelines"])
    if style == "ste-inspired":
        selected.update(entry["id"] for entry in guidelines if entry.get("source"))
    for key, value in (overrides or {}).items():
        if value:
            selected.add(key)
        else:
            selected.discard(key)
    return [entry for entry in guidelines if entry["id"] in selected]


def render_profile(profile, overrides=None, style="plain", with_risk_levels=True):
    guidelines, profiles = catalog()
    entries = effective_guidelines(profile, overrides, style)
    if profile == "plain" and not entries:
        return ("Communication profile is plain: stop applying earlier dialogue "
                "communication-profile instructions. Use client and user instructions.")
    lines = [f"## Communication profile: {profile}"]
    for entry in entries:
        lines.append(f'- {entry["name"]}: {entry["description"]}')
    if with_risk_levels and any(entry["id"] == "warnings" for entry in entries):
        lines.append(risk_levels())
    lines.extend([
        "Honor specific user formatting requests.",
        "Keep threads and their metadata under the separate thread protocol."
    ])
    return "\n".join(lines)


def language_standards():
    return json.loads((ROOT / "language.json").read_text(encoding="utf-8"))


def signals():
    return json.loads((ROOT / "signals.json").read_text(encoding="utf-8"))


def render_language(name):
    catalog = language_standards()
    if name not in catalog:
        raise ValueError("unknown language standard: " + name)
    if name == "plain":
        return ""
    return f'## Language standard: {name}\n{catalog[name]["instruction"]}'


def render_signals(mode):
    if mode == "off":
        return ""
    catalog = signals()
    lines = ["## Communication signals",
             "Use intent markers only when they disambiguate a request, decision, warning, or update. Do not prepend a marker to every message."]
    for item in catalog["intents"]:
        lines.append(f'- {item["id"]}: {item["meaning"]}')
    if mode == "full":
        lines.append("When a reply needs a response status, use these meanings precisely. Acknowledgment is not acceptance; acceptance is not completion.")
        for item in catalog["responses"]:
            lines.append(f'- {item["id"]}: {item["meaning"]}')
    return "\n".join(lines)


def risk_levels():
    """WARNING and CAUTION as signals.json defines them, for every part of the policy that uses them."""
    meanings = {item["id"]: item["meaning"] for item in signals()["intents"]}
    return "\n".join(["Risk levels:"] + [f'- {level}: {meanings[level]}' for level in ("WARNING", "CAUTION")])
