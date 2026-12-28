"""Generate the online rows. Use --schema PATH to refresh the manifest from the original schema.prisma."""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "tables.txt"
ROOT = HERE.parent / "rows"
# Boundaries in declaration order keep proof builds independent and changes local.
GROUPS = {
    "accounts": "accounts",
    "turn_banks": "items",
    "mob_templates": "world",
    "chat_messages": "events",
    "guilds": "guilds",
    "friendships": "support",
    "combat_templates": "quests",
}
OUTSIDE = set("""
    DiscordAccountLink DiscordLinkCode DiscordCommunityProfile DiscordXpEvent DiscordDuel SupportTicketDiscordThread
    DiscordBotAuditEvent DiscordNotificationPreference DiscordNotificationEvent PushSubscription
""".split())
TYPES = {
    "String": ("String", "text", "text"),
    "Int": ("i32", "integer", "int"),
    "BigInt": ("i64", "bigint", "big"),
    "Boolean": ("bool", "boolean", "flag"),
    "Date": ("String", "date", "text"),
    "DateTime": ("i64", "timestamp(3) without time zone", "ms"),
    "Float": ("f64", "double precision", "real"),
    "Json": ("String", "jsonb", "text"),
    "Decimal": ("String", "numeric(5,4)", "decimal"),
    "String[]": ("Vec<Option<String>>", "text[]", "array"),
}
IDENT = r"[A-Za-z_][A-Za-z_0-9]*"


def require(condition, detail):
    if not condition:
        raise ValueError(f"Unexpected schema: {detail}")


def extract(schema):
    """Keep only column and key facts. Reject new syntax instead of silently losing a column."""
    blocks = re.findall(r"^(model|enum) (\w+) \{\s*(.*?)^\}", schema, re.M | re.S)
    models = {name for tag, name, _ in blocks if tag == "model"}
    enums = {name for tag, name, _ in blocks if tag == "enum"}
    require(len(models) == 87 and OUTSIDE <= models and len(blocks) == 89, "expected 87 models and two enums")
    require(enums == {"ConditionType", "ResourceType"}, enums)
    out = ["# PocketRealm 49b2bb4e, packages/database/prisma/schema.prisma (MIT).",
           "# Model, table, primary key and unique keys. Fields use database names."]
    for tag, name, body in blocks:
        lines = [line.split("//")[0].strip() for line in body.splitlines()]
        if tag == "enum":
            require(all(re.fullmatch(IDENT, x) for x in lines if x), name)
            out.append("\nenum " + name + " " + " ".join(filter(None, lines)))
            continue
        table, pk, unique, fields, mapped = None, [], [], [], {}
        for line in filter(None, lines):
            if m := re.fullmatch(r'@@map\("(\w+)"\)', line):
                require(not table, line)
                table = m[1]
                continue
            if m := re.fullmatch(r"@@(id|index|unique)\(\[([\w, ]+)\](?:, map: \"\w+\")?\)", line):
                keys = [key.strip() for key in m[2].split(",")]
                if m[1] == "id":
                    require(not pk, line)
                    pk = keys
                elif m[1] == "unique":
                    unique.append(keys)
                continue
            m = re.fullmatch(r"(\w+)\s+(\w+(?:\[\])?)(\??)\s*(.*)", line)
            require(m, line)
            field, kind, opt, attrs = m.groups()
            if kind.removesuffix("[]") in models:
                require(not attrs or re.fullmatch(r"@relation\(.*\)", attrs), line)
                continue
            require(kind in TYPES or kind in enums, line)
            col, default, native = field, "", None
            while attrs:
                m = re.match(r'@(db\.\w+|\w+)(?:\(((?:[^()"]|"(?:\\.|[^"\\])*"|\(\))*)\))?(?:\s+|$)', attrs)
                require(m, line)
                attr, arg = m.groups()
                if attr.startswith("db."):
                    require(not native, line)
                    native = attr
                if attr == "map":
                    col = json.loads(arg)
                elif attr == "db.VarChar" and kind == "String" and arg.isdigit():
                    kind = f"varchar({arg})"
                elif attr == "db.Date" and kind == "DateTime" and not arg:
                    kind = "Date"
                elif attr == "db.Decimal" and kind == "Decimal" and arg == "5, 4":
                    pass
                elif attr == "db.Text" and kind == "String" and not arg:
                    pass
                elif attr == "id" and not pk and not arg:
                    pk = [field]
                elif attr == "unique" and not arg:
                    unique.append([field])
                elif attr == "default" and arg and not default:
                    default = arg
                elif attr == "updatedAt" and not arg and not default:
                    default = "updatedAt"
                else:
                    raise ValueError(line)
                attrs = attrs[m.end():]
            require(kind != "Decimal" or native == "db.Decimal", line)
            require(re.fullmatch(IDENT, col) and field not in mapped and col not in mapped.values(), line)
            mapped[field] = col
            fields.append(f"  {col} {kind}{opt}" + (f" {default}" if default else ""))
        require(table and pk, name)
        keys = ["+".join(mapped[f] for f in key) for key in [pk, *unique]]
        out.extend([f"\n{name} {table} " + " ".join(keys), *fields])
    return "\n".join(out) + "\n"


@dataclass
class Column:
    name: str
    kind: str
    optional: bool
    default: str

    @property
    def info(self):
        if self.kind.startswith("varchar("):
            return "String", self.kind.replace("varchar", "character varying"), "text"
        if self.kind in TYPES:
            return TYPES[self.kind]
        return self.kind, f'"{self.kind}"', self.kind


@dataclass
class Table:
    model: str
    name: str
    key: list[str]
    unique: list[str]
    columns: list[Column]


def parse(manifest):
    tables, enums = [], {}
    for block in manifest.strip().split("\n\n")[1:]:
        header, *fields = block.splitlines()
        model, name, *keys = header.split()
        if model == "enum":
            require(keys and not fields and all(re.fullmatch(IDENT, k) for k in keys), header)
            enums[name] = keys
            continue
        key, *unique = keys
        cols = []
        for line in fields:
            col, kind, *default = line.split(maxsplit=2)
            require(re.fullmatch(IDENT, col), col)
            cols.append(Column(col, kind.rstrip("?"), kind.endswith("?"), "".join(default)))
        names = {c.name for c in cols}
        require(len(names) == len(cols) and all(set(k.split("+")) <= names for k in keys), header)
        require(all(not c.optional for c in cols if c.name in key.split("+")), header)
        tables.append(Table(model, name, key.split("+"), unique, cols))
    require(len({t.name for t in tables}) == len(tables) == 87, "expected 87 distinct tables")
    require(OUTSIDE <= {t.model for t in tables}, "expected outside models")
    require(set(enums) == {"ConditionType", "ResourceType"}, "expected both enums")
    return tables, enums


def db_default(t, c):
    d = c.default
    if d in ("", "uuid()", "cuid()", "updatedAt"):
        return "-"
    if d == "now()":
        return "CURRENT_TIMESTAMP"
    if d == "autoincrement()":
        return f"nextval('{t.name}_{c.name}_seq'::regclass)"
    if d == "[]":
        return "ARRAY[]::text[]"
    if d.startswith('"'):
        value = json.loads(d)
        if c.kind == "Json":
            # jsonb orders object keys by byte length and then byte value.
            obj = json.loads(value)
            if isinstance(obj, dict):
                obj = dict(sorted(obj.items(), key=lambda pair: (len(pair[0].encode()), pair[0].encode())))
            value = json.dumps(obj)
        return "'" + value.replace("'", "''") + "'::" + c.info[1].split("(")[0]
    require(re.fullmatch(r"true|false|\d+", d), d)
    return d


def fill(c):
    return {"": "Required", "now()": "Now", "updatedAt": "Updated", "uuid()": "Uuid", "cuid()": "Cuid"}.get(c.default, "Database")


def projection(c):
    # ORDER BY must resolve to the indexed input, never a millisecond or text projection.
    if c.kind == "DateTime":
        return f"(extract(epoch from {c.name})*1000)::bigint AS rattle_{c.name}"
    if c.kind == "Decimal":
        return f"{c.name}::text AS rattle_{c.name}"
    if c.kind in ("Date", "Json", "ConditionType", "ResourceType"):
        return f"{c.name}::text AS {c.name}"
    return c.name


def literal(text, indent):
    lines = [""]
    for i, part in enumerate(text.split(",")):
        if i:
            lines[-1] += ","
        if len(lines[-1]) + len(part) > 104:
            lines.append("")
        lines[-1] += part
    return '"' + ("\\\n" + indent).join(lines) + '"'


TRIAL = ROOT / "trials" / "src" / "tables.rt"
HEADER = "// Generated by online/tools/rows.py. Edit the generator and regenerate.\n"


def render(manifest):
    tables, enums = parse(manifest)
    labels = [HEADER, "use super::*;"]
    exports = [HEADER, "use rowbase::Table;"]
    parts = {}
    out = None
    trial = [HEADER, "use super::*;", "", "pub fn all(db: &mut Trial) -> Work<usize> {", "    let mut count = 0usize;"]
    for name, words in enums.items():
        labels += ["", f"words!({name},", *(f'    {w.title().replace("_", "")} => "{w}",' for w in words), ");"]
    ordinary = [t for t in tables if t.model not in OUTSIDE]
    outside = [HEADER, "#![dialect(Rust)]"]
    for t in tables:
        require(re.fullmatch(IDENT, t.name) and re.fullmatch(IDENT, t.model), t.name)
        if t.name in GROUPS:
            group = GROUPS[t.name]
            out = [HEADER, "#![dialect(Rust)]"]
            parts[group] = out
            exports.append(f"pub use row{group}::*;")
        target = outside if t.model in OUTSIDE else out
        require(target is not None, "first table group")
        cols = literal(",".join(map(projection, t.columns)), "        ")
        target += ["", f"pub mod {t.name} {{", "    use rowbase::*;", f"    table!({t.model}, \"{t.name}\",",
                f"        {cols},", "        [" + ", ".join(map(json.dumps, t.unique)) + "];"]
        for i, c in enumerate(t.columns):
            ty, sql, decoder = c.info
            require(c.kind in TYPES or c.kind in enums or re.fullmatch(r"varchar\(\d+\)", c.kind), c.kind)
            key = t.key.index(c.name) + 1 if c.name in t.key else 0
            # The migrations allow NULL text[] as well as NULL array elements.
            opt = c.optional or c.kind == "String[]"
            if opt:
                ty = f"Option<{ty}>"
            definition = sql + (" NULL " if opt else " NOT NULL ") + db_default(t, c)
            cast = sql.split("(")[0]
            if c.kind == "DateTime":
                cast = "ms"
            elif c.kind.startswith("varchar("):
                cast = "text"
            if c.kind in enums:
                cast = "public." + sql
                decoder = {"ConditionType": "read_condition_type", "ResourceType": "read_resource"}[c.kind]
            field = "kind" if c.name == "type" else c.name
            mode = "opt" if opt else "req"
            line = f'        {i} {field} {c.name.upper()}: {ty}, {mode} {decoder}, "{c.name}", {json.dumps(cast)}, {key}, {fill(c)},'
            spec = json.dumps(definition)
            target.append(line + (" " if len(line) + len(spec) < 137 else "\n            ") + spec + ";")
        target += ["    );", "}"]
        if t.model not in OUTSIDE:
            trial.append(f"    count = count.saturating_add(rewrite::<rows::{t.name}::{t.model}>(db)?);")
    require(list(parts) == list(GROUPS.values()), "table group boundaries")
    parts["outside"] = outside
    exports += ["", "pub const TABLES: &[&Table] = &[", *(f"    &{t.name}::TABLE," for t in ordinary), "];",
            "", "pub const ENUMS: &[(&str, &str)] = &[",
            *(f'    ("{name}", "{",".join(words)}"),' for name, words in enums.items()), "];"]
    trial += ["    Ok(count)", "}"]
    files = {ROOT / "src/generated.rt": exports, ROOT / "common/src/labels.rt": labels, TRIAL: trial}
    for group, lines in parts.items():
        files[ROOT / group / "src/lib.rt"] = lines
        files[ROOT / group / "BUILD.bazel"] = [
            HEADER.replace("//", "#"), 'load("@rattle//bazel:rules.bzl", "rattle_library")', "",
            "rattle_library(", f'    name = "row{group}",', "    const_eval = True,",
            '    deps = ["//realm/online/rows/common:rowbase", "@rattle//library/std"],', ")",
        ]
    return {path: "\n".join(lines) + "\n" for path, lines in files.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", type=Path, help="read original packages/database/prisma/schema.prisma")
    parser.add_argument("--check", action="store_true", help="compare bytes instead of writing")
    args = parser.parse_args()
    manifest = extract(args.schema.read_text(encoding="utf8")) if args.schema else MANIFEST.read_text(encoding="utf8")
    files = {MANIFEST: manifest, **render(manifest)}
    for path, content in files.items():
        data = content.encode()
        if args.check:
            if not path.exists() or path.read_bytes() != data:
                raise SystemExit(f"Regenerate {path.name}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)


if __name__ == "__main__":
    main()
