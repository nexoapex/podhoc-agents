import argparse
import json
import os
import re
import sys
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

HOSTS = {"prod": "https://api-ext.podhoc.com", "dev": "https://api-ext.dev.podhoc.com"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def podcast_id(value):
    try:
        return str(uuid.UUID(value))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Use the podcast UUID from the creation receipt") from exc


def parser():
    result = argparse.ArgumentParser(description="Podhoc API client; reads PODHOC_API_KEY from the environment")
    result.add_argument("--environment", choices=HOSTS, default="prod")
    commands = result.add_subparsers(dest="command", required=True)
    commands.add_parser("start", help="Get Podhoc account and agent setup instructions without credentials")
    commands.add_parser("balance")
    commands.add_parser("usage")
    estimate = commands.add_parser("estimate")
    estimate.add_argument("--minutes", type=int, required=True)
    estimate.add_argument("--sources", type=int, default=1)
    estimate.add_argument("--voices", type=int, choices=[1, 2], default=2)
    estimate.add_argument("--custom-weights", action="store_true")
    create = commands.add_parser("create")
    create.add_argument("--request", type=Path, required=True)
    create.add_argument("--key", required=True)
    for command in ("status", "details", "download", "publish", "retract", "delete"):
        sub = commands.add_parser(command)
        sub.add_argument("podcast_id", type=podcast_id)
        if command == "publish":
            sub.add_argument("--confirm-public-rights", action="store_true", required=True)
        if command == "delete":
            sub.add_argument("--confirm-delete", action="store_true", required=True)
    return result


def make_request(args, key):
    if args.command == "start":
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "get_started", "arguments": {}},
        }
        return Request(
            HOSTS[args.environment] + "/v1/mcp/start",
            data=json.dumps(payload).encode(),
            headers={"Accept": "application/json, text/event-stream", "Content-Type": "application/json"},
            method="POST",
        )
    if not key or any(ord(c) < 33 for c in key):
        raise ValueError("Set PODHOC_API_KEY securely before running the client")
    method, path, data = "GET", "/v1/account/credits", None
    headers = {"X-Api-Key": key, "Accept": "application/json", "Content-Type": "application/json"}
    if args.command == "estimate":
        if not 1 <= args.minutes <= 120 or not 1 <= args.sources <= 20:
            raise ValueError("Use 1–120 minutes and 1–20 sources; test keys have tighter limits")
        path = "/v1/estimate-cost?" + urlencode(
            {
                "duration_minutes": args.minutes,
                "source_count": args.sources,
                "voice_count": args.voices,
                "has_custom_weights": str(args.custom_weights).lower(),
            }
        )
    elif args.command == "create":
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{16,128}", args.key):
            raise ValueError("Save a UUID idempotency key and reuse it for uncertain retries")
        if args.request.stat().st_size > 128000:
            raise ValueError("Request file exceeds 128 KB")
        data = json.loads(args.request.read_text())
        if (
            not isinstance(data, dict)
            or type(data.get("max_credits")) is not int
            or not 1 <= data["max_credits"] <= 100000
        ):
            raise ValueError("The request must contain an approved integer max_credits budget")
        if type(data.get("auto_publish")) is not bool:
            raise ValueError("Choose auto_publish explicitly; production defaults to public")
        headers["Idempotency-Key"] = args.key
        method, path = "POST", "/v1/podcasts"
    elif args.command == "usage":
        path = "/v1/account/usage"
    elif args.command != "balance":
        path = "/v1/podcasts/" + args.podcast_id
        if args.command in ("status", "download"):
            path += "/" + args.command
        elif args.command in ("publish", "retract"):
            method, path = "PATCH", path + "/visibility"
            data = {"is_public": args.command == "publish", "rights_confirmed": args.command == "publish"}
        elif args.command == "delete":
            method = "DELETE"
    encoded = None if data is None else json.dumps(data, allow_nan=False).encode()
    return Request(HOSTS[args.environment] + path, data=encoded, headers=headers, method=method)


SAFE_ERRORS = frozenset(
    {
        "IDEMPOTENCY_CONFLICT",
        "INSUFFICIENT_CREDITS",
        "INTERNAL_ERROR",
        "INVALID_DURATION",
        "INVALID_REQUEST",
        "INVALID_SOURCE",
        "INVALID_STYLE",
        "NOT_FOUND",
        "ONBOARDING_REQUIRED",
        "PODCAST_NOT_FOUND",
        "QUOTE_CHANGED",
        "RATE_LIMITED",
        "TEST_TOKEN_RESTRICTED",
        "TIER_FEATURE_BLOCKED",
        "TIER_LOOKUP_UNAVAILABLE",
        "UNAUTHORIZED",
        "WALLET_UNAVAILABLE",
    }
)


def safe_http_error(error):
    result = {"status": error.code}
    try:
        raw = error.read(16385)
        body = json.loads(raw) if len(raw) <= 16384 else None
        if isinstance(body, dict):
            detail = body.get("error")
            code = detail.get("code") if isinstance(detail, dict) else None
            if isinstance(code, str) and code in SAFE_ERRORS:
                result["code"] = code
            meta = body.get("meta")
            identifier = meta.get("request_id") if isinstance(meta, dict) else None
            if isinstance(identifier, str):
                try:
                    result["request_id"] = str(uuid.UUID(identifier))
                except ValueError:
                    pass
    except (OSError, ValueError, UnicodeError):
        pass
    retry = (error.headers or {}).get("Retry-After", "")
    if isinstance(retry, str) and re.fullmatch(r"[0-9]{1,5}", retry) and 0 < int(retry) <= 86400:
        result["retry_after_seconds"] = int(retry)
    return result


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        request = make_request(args, os.environ.get("PODHOC_API_KEY", ""))
        with build_opener(NoRedirect()).open(request, timeout=30) as response:
            raw = response.read(1048577)
            if len(raw) > 1048576:
                raise ValueError("Unexpectedly large API response")
            result = json.loads(raw)
        if args.command == "start":
            if "result" not in result or result["result"].get("isError"):
                raise ValueError("Onboarding request failed")
            result = json.loads(result["result"]["content"][0]["text"])
        print(json.dumps(result, indent=2))
        return 0
    except HTTPError as exc:
        print(json.dumps(safe_http_error(exc)), file=sys.stderr)
        print(
            f"Podhoc returned HTTP {exc.code}. Check the account, limits and saved receipt. For an uncertain creation, reuse the original key and request.",
            file=sys.stderr,
        )
    except (URLError, TimeoutError):
        print(
            "No confirmed response. Preserve the request and idempotency key; do not start a replacement job.",
            file=sys.stderr,
        )
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        print(
            "Check the credential environment, request file, approved budget and documented arguments. No automatic retry was made.",
            file=sys.stderr,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
