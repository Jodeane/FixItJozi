"""Deterministic application-schema documentation; never reads database rows."""
import hashlib
import json
from html import escape

from django.apps import apps
from django.contrib.auth import get_user_model
from django.db.models import NOT_PROVIDED
from django.utils.translation import override


DOMAIN = ("User", "UserProfile", "TeamMember", "Report", "ReportPhoto", "ReportUpdate", "ResolutionFeedback", "Vote", "CommunityVerification", "RegisteredAsset", "ReportEditReceipt")
ACCESS = ("User", "JWTSession", "TeamAudit", "OTP", "TeamLoginAttempt", "ServiceGate")
# SVGs show relationship keys and important workflow fields. The Markdown
# dictionary and JSON manifest include every concrete field.
KEY_FIELDS = {
    "User": ("id", "username", "password", "is_staff", "is_superuser", "is_active"),
    "Report": ("id", "reference_number", "user", "assigned_to", "priority_assessed_by", "priority_assessed_at", "priority", "status", "issue_type", "latitude", "longitude", "resolution_version", "resolved_at", "asset_label"),
}


def model_schema():
    with override("en"):
        result = []
        for model in [get_user_model(), *apps.get_app_config("core").get_models()]:
            fields = []
            for field in model._meta.local_fields:
                default = field.default
                default = None if default is NOT_PROVIDED else (
                    f"{default.__module__}.{default.__qualname__}" if callable(default) else default)
                item = {"name": field.name, "column": field.column, "type": field.get_internal_type(),
                    "primary_key": field.primary_key, "unique": field.unique, "nullable": field.null,
                    "blank": field.blank, "indexed": field.db_index, "max_length": field.max_length,
                    "default": default, "choices": [[value, str(label)] for value, label in field.flatchoices],
                    "auto_now": getattr(field, "auto_now", False), "auto_now_add": getattr(field, "auto_now_add", False)}
                if field.is_relation:
                    item["relation"] = {"target": field.related_model.__name__, "one_to_one": field.one_to_one,
                        "on_delete": field.remote_field.on_delete.__name__}
                fields.append(item)
            result.append({"name": model.__name__, "label": model._meta.label, "table": model._meta.db_table,
                "fields": fields, "constraints": [repr(c) for c in model._meta.constraints],
                "unique_together": [list(group) for group in model._meta.unique_together],
                "indexes": [repr(index) for index in model._meta.indexes]})
        return sorted(result, key=lambda model: model["label"])


def relations(models):
    names = {model["name"] for model in models}
    for child in models:
        for field in child["fields"]:
            relation = field.get("relation")
            if relation and relation["target"] in names:
                yield relation["target"], child["name"], field


def mermaid(models):
    lines = ["erDiagram"]
    for parent, child, field in relations(models):
        parent_end = "|o" if field["nullable"] else "||"
        child_end = "o|" if field["relation"]["one_to_one"] else "o{"
        lines.append(f'    {parent} {parent_end}--{child_end} {child} : "{field["name"]}"')
    for model in models:
        lines.append(f'    {model["name"]} {{')
        for field in model["fields"]:
            keys = [key for key, flag in [("PK", field["primary_key"]), ("FK", "relation" in field),
                ("UK", field["unique"] and not field["primary_key"])] if flag]
            kind = field["type"].replace("Field", "")
            suffix = " " + ",".join(keys) if keys else ""
            lines.append(f'        {kind} {field["column"]}{suffix}')
        lines.append("    }")
    return "\n".join(lines) + "\n"


def diagram_svg(models, title, fingerprint, domain=True):
    positions = ({"User": (45, 110), "UserProfile": (45, 450), "TeamMember": (45, 800), "RegisteredAsset": (45, 1080),
        "Report": (540, 255), "ReportEditReceipt": (540, 900), "ReportPhoto": (1080, 100), "ReportUpdate": (1080, 310),
        "ResolutionFeedback": (1080, 690), "Vote": (1080, 1010), "CommunityVerification": (1080, 1230)} if domain else
        {"User": (45, 110), "JWTSession": (540, 110), "TeamAudit": (1080, 110),
        "OTP": (45, 590), "TeamLoginAttempt": (540, 590), "ServiceGate": (1080, 590)})
    boxes = {}
    known_bottoms = [positions[model["name"]][1] + 77 + 25 * len(model["fields"])
        for model in models if model["name"] in positions]
    extra_row = max(known_bottoms, default=90) + 110
    extra_index = 0
    for model in models:
        fields = [f for f in model["fields"] if model["name"] not in KEY_FIELDS
            or f["name"] in KEY_FIELDS[model["name"]] or "relation" in f]
        if model["name"] not in positions:
            # New application tables appear automatically. Give each an
            # uncluttered row until a deliberate layout is added above.
            positions[model["name"]] = (540, extra_row + extra_index)
            extra_index += 25 * len(fields) + 175
        x, y = positions[model["name"]]
        boxes[model["name"]] = (x, y, 410, 77 + 25 * len(fields), fields)
    height = max(1280 if domain else 1010, max(y + h for x, y, w, h, fields in boxes.values()) + 105)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1540" height="{height}" viewBox="0 0 1540 {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)}</title>',
        '<desc id="desc">Entity relationship diagram generated from Django models. PK: primary key, FK: foreign key, UK: unique key. Lines connect a parent to its child foreign key; cardinalities appear beside each key.</desc>',
        '<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0 0L8 4L0 8" fill="none" stroke="#187865"/></marker></defs>',
        '<style>text{font-family:Segoe UI,Arial,sans-serif;fill:#153c37}.heading{font-size:27px;font-weight:700}.sub{font-size:14px;fill:#526e68}.name{font-size:19px;font-weight:700;fill:white}.table{font-size:12px;fill:#c0e7dc}.field{font-family:Consolas,monospace;font-size:13px}.key{fill:#08765d;font-weight:700}.edge{fill:none;stroke:#23856e;stroke-width:1.7;opacity:.8;marker-end:url(#arrow)}.box{fill:#fff;stroke:#b9d3ca;stroke-width:1.4}</style>',
        f'<rect width="1540" height="{height}" fill="#f3f8f5"/>',
        f'<text x="45" y="40" class="heading">{escape(title)}</text>',
        f'<text x="45" y="68" class="sub">Model-generated ERD · schema {fingerprint[:12]} · keys and workflow fields shown</text>']
    for index, (parent, child, field) in enumerate(relations(models)):
        px, py, pw, ph, _ = boxes[parent]
        cx, cy, cw, ch, child_fields = boxes[child]
        row = next(i for i, f in enumerate(child_fields) if f["name"] == field["name"])
        ty = cy + 78 + row * 25 - 5
        sy = py + 60 + (index % 4) * 14
        if px == cx:
            via = px - 15 - (index % 3) * 7
            points = f'M{px},{sy} H{via} V{ty} H{cx}'
        else:
            via = px + pw + 20 + (index % 6) * 9
            blockers = [box for box in boxes.values() if px < box[0] < cx]
            if blockers:
                # A long link must go around intervening entities: drawing
                # through a box can falsely imply that entity owns the FK.
                bypass_y = max(box[1] + box[3] for box in blockers) + 24 + (index % 4) * 8
                points = f'M{px+pw},{sy} H{via} V{bypass_y} H{cx-35} V{ty} H{cx}'
            else:
                points = f'M{px+pw},{sy} H{via} V{ty} H{cx}'
        parent_count = "0..1" if field["nullable"] else "1"
        child_count = "0..1" if field["relation"]["one_to_one"] else "0..*"
        label = f'{parent} ({parent_count}) → {child}.{field["name"]} ({child_count}); {field["relation"]["on_delete"]}'
        out.append(f'<path class="edge" d="{points}"><title>{escape(label)}</title></path>')
    for model in models:
        x, y, width, box_height, fields = boxes[model["name"]]
        out.extend([f'<rect class="box" x="{x}" y="{y}" width="{width}" height="{box_height}" rx="12"/>',
            f'<path d="M{x+12},{y} H{x+width-12} Q{x+width},{y} {x+width},{y+12} V{y+54} H{x} V{y+12} Q{x},{y} {x+12},{y}" fill="#164c40"/>',
            f'<text x="{x+16}" y="{y+24}" class="name">{model["name"]}</text>',
            f'<text x="{x+16}" y="{y+43}" class="table">{model["table"]}</text>'])
        for index, field in enumerate(fields):
            yy = y + 78 + index * 25
            key = "PK" if field["primary_key"] else "FK" if "relation" in field else "UK" if field["unique"] else ""
            relation = field.get("relation")
            if relation:
                # Number of parent rows referenced by one child row.
                detail = f' → {relation["target"]} [{"0..1" if field["nullable"] else "1"}]'
            else:
                detail = f' : {field["type"].replace("Field", "")}'
            out.extend([f'<text x="{x+12}" y="{yy}" class="field key">{key}</text>',
                f'<text x="{x+43}" y="{yy}" class="field">{escape(field["name"] + detail)}</text>'])
    yy = height - 70
    out.extend([f'<text x="45" y="{yy}" class="sub">PK primary key · FK foreign key · UK unique key · [1] required parent · [0..1] optional parent</text>',
        f'<text x="45" y="{yy+23}" class="sub">A parent can have 0..* child rows; OneToOne links (UserProfile / TeamMember) allow 0..1. Hover a line for its relationship.</text>',
        f'<text x="45" y="{yy+46}" class="sub">Full columns, constraints, deletion rules and Mermaid diagrams: docs/ERD.md. Refresh: python manage.py export_erd</text>', '</svg>'])
    return "\n".join(out) + "\n"


def artifacts():
    schema = model_schema()
    raw = json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    fingerprint = hashlib.sha256(raw.encode()).hexdigest()
    by_name = {model["name"]: model for model in schema}
    new_names = tuple(model["name"] for model in schema if model["name"] not in {*DOMAIN, *ACCESS})
    groups = [("reporting", "FixIt Jozi · reporting and roles", (*DOMAIN, *new_names)),
        ("access", "FixIt Jozi · authentication and operations", ACCESS)]
    output = {"erd/schema.json": raw}
    sections = ["# FixIt Jozi entity relationship diagram", "",
        "Generated from the Django models. Do not edit generated files by hand.", "",
        f"Schema fingerprint: `{fingerprint}`.", "",
        "## Scope and update process", "",
        "All application-owned tables in `core` and the shared Django authentication user are included. "
        "Role apps share these tables; they do not duplicate users or reports. Django framework groups, permissions, "
        "sessions and admin-log tables are outside this application diagram. `User.password` and `OTP.code` contain hashes; "
        "`JWTSession` stores revocation metadata, not token text. This export contains schema only, never account data.", "",
        "Run `python manage.py export_erd` after a model change and `python manage.py export_erd --check` during validation. "
        "Append every iteration, including changes without a new table, to [ITERATIONS.md](ITERATIONS.md). "
        "Version the diagrams, manifest and migrations together. SVG previews show keys and workflow fields; "
        "the Mermaid diagrams and dictionary below contain every concrete field.", ""]
    for slug, title, names in groups:
        models = [by_name[name] for name in names if name in by_name]
        source = mermaid(models)
        output[f"erd/{slug}.mmd"] = source
        output[f"erd/{slug}.svg"] = diagram_svg(models, title, fingerprint, slug == "reporting")
        sections += [f"## {title}", "", f"![{title}](erd/{slug}.svg)", "",
            f"[Open SVG](erd/{slug}.svg) · [Mermaid source](erd/{slug}.mmd)", "", "```mermaid", source.rstrip(), "```", ""]
    sections += ["## Workflow and relationship rules", "",
        "- Residents describe an issue. New reports have `priority=unreviewed`. Only admins assess Low, Medium or High; "
        "the report stores the latest assessor/time and its update stores the assessed value as history.",
        "- COJ operational access follows `is_staff`/`is_superuser` compatibility and `TeamMember.role`; System Administrator "
        "access requires the separate `PlatformAdministrator` marker. Account/team governance and report operations are "
        "enforced by separate services and endpoints; Django superuser status alone never grants system governance.",
        "- `TeamMember.team` preserves its legacy routing key and `team_record` links it to the configured Team registry. "
        "Migration 0018 imports existing team keys into demonstration Team rows without changing report or worker assignments.",
        "- `UserProfile.auth_user` is optional for legacy profiles. Reports retain their history when a resident, assignee "
        "or assessor is removed (`SET_NULL`). Evidence, votes and feedback belong to their report (`CASCADE`).",
        "- `Vote` and `ResolutionFeedback` each allow one row per resident/report pair. Feedback's `resolution_version` "
        "ties it to the latest repair attempt. The first issue photo is `Report.photo`; extra images are `ReportPhoto`. "
        "The maximum of three issue pictures is enforced by form/service validation, not a database count constraint.",
        "- `CommunityVerification` allows one observation per neighbour/report/repair-version triple. Active observations "
        "count for 30 days and only for the current repair version. Observations do not change votes, status, priority "
        "or the original reporter's repair feedback. A repaired issue with current observations is flagged for administrator review.",
        "- `RegisteredAsset` stores the current project registry entry and an immutable public UUID for QR links. Reports "
        "reference the asset optionally and keep `asset_label` plus their saved location as a submission snapshot. "
        "Retiring or moving an asset does not rewrite its existing reports. Scanning a code opens an information page; "
        "only an explicit authenticated submission creates a report.",
        "- `ReportEditReceipt` acknowledges an owner's edit under a client UUID without storing draft contents. "
        "New-report receipts use the existing unique `Report.submission_key`. These receipts let offline clients "
        "check delivery and safely retry after losing an HTTP response; browser drafts and blobs stay in IndexedDB.",
        "- `OTP.phone`, `OTP.session_key` and hashed login-attempt identifiers are values, not foreign keys. "
        "`ServiceGate` is an independent external-service rate-limit reservation table.", "", "## Full data dictionary", ""]
    for model in schema:
        sections += [f'### {model["name"]} — `{model["table"]}`', "",
            "| Column | Type | Keys / relationship | Null | Default / choices |", "| --- | --- | --- | --- | --- |"]
        for field in model["fields"]:
            keys = [key for key, flag in [("PK", field["primary_key"]), ("UNIQUE", field["unique"] and not field["primary_key"])] if flag]
            if "relation" in field:
                relation = field["relation"]
                keys.append(f'FK → {relation["target"]}; {relation["on_delete"]}' + ("; one-to-one" if relation["one_to_one"] else ""))
            detail = []
            if field["default"] is not None:
                detail.append(f'default `{field["default"]}`')
            if field["auto_now"] or field["auto_now_add"]:
                detail.append("auto-updated time" if field["auto_now"] else "creation time")
            if field["choices"]:
                detail.append(" / ".join(f'`{value}`' for value, _ in field["choices"]))
            kind = field["type"] + (f'({field["max_length"]})' if field["max_length"] else "")
            sections.append(f'| `{field["column"]}` | {kind} | {"; ".join(keys) or "—"} | {"Yes" if field["nullable"] else "No"} | {"; ".join(detail) or "—"} |')
        if model["constraints"]:
            sections += ["", "Constraints:", "", *[f"- `{constraint}`" for constraint in model["constraints"]]]
        sections.append("")
    output["ERD.md"] = "\n".join(sections)
    return output
