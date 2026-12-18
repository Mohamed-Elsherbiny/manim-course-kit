"""Opt-in online sync. Manim only reads the verified local cache."""

import json
import os
import re
import time
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from course_kit.registry import project_root
from course_kit.visuals import _directory, cached_canva, import_canva


def _identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("Invalid Canva identifier.")
    return value


def _request(host, path, *, token=None, body=None, limit=1 << 20):
    headers = {}
    if token:
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    for attempt in range(3):
        connection = HTTPSConnection(host, timeout=15)
        try:
            if body is None:
                connection.request("GET", path, headers=headers)
            else:
                connection.request("POST", path, json.dumps(body), headers)
            response = connection.getresponse()
            if response.status in (401, 403):
                raise ValueError("Canva denied this operation. Check token permissions and account access.")
            if 200 <= response.status < 300:
                data = response.read(limit + 1)
                if len(data) > limit:
                    raise ValueError("Canva response exceeds the size limit.")
                return data
            if response.status not in (429, 500, 502, 503, 504):
                raise ValueError(f"Canva request failed (HTTP {response.status}).")
        except (HTTPException, OSError):
            pass
        finally:
            connection.close()
        if body is not None or attempt == 2:
            raise ValueError("Canva unavailable. Check existing jobs before retrying.") from None
        time.sleep(2**attempt)


def api(route, body=None):
    token = os.environ.get("CANVA_ACCESS_TOKEN")
    if not token:
        raise ValueError("Set CANVA_ACCESS_TOKEN privately or use import-canva.")
    return json.loads(_request("api.canva.com", "/rest/v1/" + route, token=token, body=body))


def job(route, payload):
    current = api(route, payload)["job"]
    for attempt in range(31):
        if current["status"] == "success":
            return current
        if current["status"] != "in_progress" or attempt == 30:
            raise ValueError(f"Canva {route} job failed or timed out.")
        time.sleep(2)
        current = api(f"{route}/{_identifier(current['id'])}")["job"]


def autofill(template, fields):
    """Create a new design from explicit text fields on an accessible brand template."""
    _identifier(template)
    if not isinstance(fields, dict) or not fields or not all(isinstance(v, str) for v in fields.values()):
        raise ValueError("Autofill needs a JSON object of text fields.")
    dataset = api(f"brand-templates/{template}/dataset")["dataset"]
    if any(dataset.get(k, {}).get("type") != "text" for k in fields):
        raise ValueError("Template does not expose all requested text fields.")
    payload = {
        "type": "create_from_brand_template",
        "brand_template_id": template,
        "data": {key: {"type": "text", "text": value} for key, value in fields.items()},
    }
    return _identifier(job("autofills", payload)["result"]["design"]["id"])


def sync(root, name, design, page, rights):
    manifest = _directory(root, name) / "manifest.json"
    route = f"designs/{_identifier(design)}"
    metadata = api(route)["design"]
    revision = metadata["updated_at"]
    if type(revision) is not int or page < 1 or page > metadata.get("page_count", page) or not rights.strip():
        raise ValueError("Check design revision, page and permitted reuse.")
    if manifest.exists():
        previous = json.loads(manifest.read_text(encoding="utf-8"))
        if all(
            previous.get(k) == v for k, v in dict(design_id=design, page=page, revision=revision, rights=rights).items()
        ):
            cached_canva(root, name, lambda path: None)
            return manifest
    export = job("exports", {"design_id": design, "format": {"type": "png", "pages": [page]}})
    (url,) = export["urls"]
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc not in {"export-download.canva.com", "document-export.canva.com"}:
        raise ValueError("Unexpected export host. Use manual import.")
    path = parsed.path + ("?" + parsed.query if parsed.query else "")
    data = _request(parsed.netloc, path, limit=32 << 20)
    if api(route)["design"]["updated_at"] != revision:
        raise ValueError("The design changed during export. Retry the sync.")
    with TemporaryDirectory() as folder:
        source = Path(folder) / f"{name}.png"
        source.write_bytes(data)
        return import_canva(root, name, source, design, page, rights, revision=revision)


def command(args):
    try:
        root = project_root()
        _directory(root, args.name)
        if args.page < 1 or not args.rights.strip():
            raise ValueError("Provide a positive page number and reuse rights.")
        if args.template:
            if not args.fields:
                raise ValueError("Supply --fields for a new template design.")
            design = autofill(args.template, json.loads(args.fields.read_text(encoding="utf-8")))
            print("Created Canva design", design)
        else:
            if args.fields:
                raise ValueError("Use --fields only with --template.")
            design = args.design_id
        print(sync(root, args.name, design, args.page, args.rights))
        return 0
    except (OSError, KeyError, TypeError, AttributeError, ValueError) as error:
        print(
            "Canva sync failed.", str(error) if type(error) is ValueError else "Check the input and provider response."
        )
        return 1


def add_parsers(sub):
    parser = sub.add_parser("sync-canva", help="Export one Canva design page to the offline cache")
    parser.add_argument("name")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--design-id")
    source.add_argument("--template", help="Create a new design using this brand template")
    parser.add_argument("--fields", type=Path, help="Local JSON file of template text fields")
    parser.add_argument("--rights", required=True)
    parser.add_argument("--page", type=int, default=1)
    parser.set_defaults(func=command)
