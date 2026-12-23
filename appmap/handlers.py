"""Index the literal Express registrations used by the pinned route modules."""
from collections import defaultdict
import re

ROUTES = "apps/api/src/routes/"
ENTRY = re.compile(r"^[ \t]*(router|\w+Router)\.(get|post|patch|put|delete|options|head|all|route)\(", re.M)


def registrations(text):
    for match in ENTRY.finditer(text):
        name, verb = match.groups()
        arg = re.match(r"\s*'(/[^'\n]*)'\s*,", text[match.end():])
        if arg is None or verb == "route":
            raise ValueError(f"Unsupported route registration {match.group()}")
        yield name, verb.upper(), arg[1], text.count("\n", 0, match.start()) + 1


def handlers(files, mounts):
    # admin.ts and combat/index.ts call registration functions. Exploration
    # re-exports its index. Only the crafting subrouters add path components.
    bases = {m["source"]: m["mount"] for m in mounts}
    nested = {
        "admin": bases[ROUTES + "admin.ts"],
        "combat": bases[ROUTES + "combat/index.ts"],
        "exploration": bases[ROUTES + "exploration.ts"],
        "crafting": bases[ROUTES + "crafting.ts"],
    }
    crafting = dict(re.findall(r"^craftingRouter\.use\('(/[^']+)', (\w+Router)\);",
                               files[ROUTES + "crafting.ts"], re.M))
    prefixes = {router: path for path, router in crafting.items()}
    if len(prefixes) != 4 or len(crafting) != 4:
        raise ValueError("Unexpected crafting subrouters")
    result = {}
    for path, text in files.items():
        group = path.removeprefix(ROUTES).split("/")[0]
        for router, verb, suffix, line in registrations(text):
            base = bases[path] if path in bases else nested[group]
            middle = prefixes[router] if group == "crafting" else ""
            full = base.rstrip("/") + middle + suffix
            key = f"{verb} {full.rstrip('/') or '/'}"
            if key in result:
                raise ValueError(f"Duplicate handler {key}")
            result[key] = [base, path, line]
    if set(bases.values()) != {base for base, _, _ in result.values()}:
        raise ValueError("Router without a handler")
    return dict(sorted(result.items()))


def render(data):
    groups = defaultdict(list)
    paths = set(data["surfaces"]["api_routes"])
    mounts = {m["mount"] for m in data["mounts"]}
    for item, (base, path, line) in data["handlers"].items():
        method, route = item.split(" ")
        if (path not in paths or type(line) is not int or line <= 0 or base not in mounts
                or not re.fullmatch(r"GET|POST|PUT|PATCH|DELETE", method)
                or not (route == base or route.startswith(base.rstrip("/") + "/"))):
            raise ValueError(f"Inconsistent registration for {item}")
        url = f"https://github.com/Clar17y/PocketRealm/blob/{data['revision']}/{path}#L{line}"
        groups[base].append(f"| {method} | [`{route}`]({url}) |")
    if set(groups) != mounts:
        raise ValueError("Missing handler group")
    lines = ["# HTTP handlers in the pinned game", "",
             f"These {len(data['handlers'])} method and path pairs link to the original declarations. "
             "A declaration does not establish that a request is reachable, authorized or ported. "
             "See the [application map](README.md) for the limits of this inventory.", ""]
    for base in sorted(groups):
        rows = groups[base]
        lines += [f"## {base} ({len(rows)})", "", "| Method | Source |", "|---|---|", *rows, ""]
    return "\n".join(lines)
