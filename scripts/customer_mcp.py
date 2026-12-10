# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.30.0"]
# ///
"""Podhoc customer MCP client. Local keys stay on this device."""

import argparse
import asyncio
import hashlib
import json
import os
import re
import secrets
import stat
import tempfile
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from mcp import ClientSession, types
from mcp.client.streamable_http import streamable_http_client
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server

# A Cognito cold start can outlast httpx's five-second default. Wait for the gateway receipt.
MCP_TIMEOUT = httpx.Timeout(40.0, connect=5.0)

HOSTS = {"dev": "https://api-ext.dev.podhoc.com", "prod": "https://api-ext.podhoc.com"}
PRIVATE_FIELDS = {
    "begin_customer_signup": {"token_commitment", "token_prefix", "status_challenge"},
    "register_customer_account": {"status_verifier"},
    "get_customer_signup_status": {"status_verifier"},
}
PUBLIC = {"get_started", "get_signup_requirements", *PRIVATE_FIELDS}


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class ClientFailure(Exception):
    """Fixed diagnostic safe for the MCP transcript."""


class Credentials:
    def __init__(self, path):
        self.path = path
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = path.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.getuid():
            raise ClientFailure("Use a private state directory owned by your account.")

    def read(self, name):
        try:
            fd = os.open(self.path / name, os.O_RDONLY | os.O_NOFOLLOW)
        except FileNotFoundError:
            return None
        with os.fdopen(fd) as entry:
            info = os.fstat(entry.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise ClientFailure("Local credentials need owner-only permissions.")
            return json.load(entry)

    def store(self, name, value, *, replace=False):
        fd, tmp = tempfile.mkstemp(dir=self.path)
        try:
            with os.fdopen(fd, "w") as entry:
                json.dump(value, entry)
                entry.flush()
                os.fsync(entry.fileno())
            if replace:
                os.replace(tmp, self.path / name)
            else:
                try:
                    os.link(tmp, self.path / name)
                except FileExistsError:
                    pass
        finally:
            Path(tmp).unlink(missing_ok=True)

    def prepare(self, arguments):
        email_hash = digest(arguments["email"].strip().lower())
        self.store("owner", email_hash)
        if self.read("owner") != email_hash:
            raise ClientFailure("Use a separate local profile for another account.")
        nonce = arguments.pop("new_request_id", None)
        if nonce is not None:
            uuid.UUID(nonce)
        intent = digest(json.dumps([nonce, arguments], sort_keys=True, separators=(",", ":")))
        private = self.read(intent)
        if private is None:
            candidate = "phk_" + arguments["token_type"] + "_" + secrets.token_hex(16)
            self.store(intent, {"api_key": candidate, "status_verifier": secrets.token_hex(32)})
            private = self.read(intent)
        arguments.update(
            token_prefix=private["api_key"][:12],
            token_commitment=digest(private["api_key"]),
            status_challenge=digest(private["status_verifier"]),
        )
        return intent

    def for_receipt(self, receipt):
        request_id = str(uuid.UUID(receipt))
        if request_id != receipt:
            raise ClientFailure("Use the receipt from this profile.")
        intent = self.read("receipt-" + request_id)
        if not intent or not re.fullmatch(r"[a-f0-9]{64}", intent):
            raise ClientFailure("Use the receipt from this profile.")
        return self.read(intent)


@asynccontextmanager
async def remote(host, key=None):
    target = host + ("/v1/mcp" if key else "/v1/mcp/start")
    async with httpx.AsyncClient(
        timeout=MCP_TIMEOUT, headers={"X-Api-Key": key} if key else {}, follow_redirects=False
    ) as http:
        async with streamable_http_client(target, http_client=http) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session


def public_schema(tool):
    hidden = PRIVATE_FIELDS.get(tool.name, set())
    schema = dict(tool.inputSchema)
    properties = {name: value for name, value in schema.get("properties", {}).items() if name not in hidden}
    if tool.name == "begin_customer_signup":
        properties["new_request_id"] = {
            "type": "string",
            "format": "uuid",
            "description": "Use a new UUID only when starting a fresh request after expiry. Reuse it for retries.",
        }
    schema.update(properties=properties, required=[name for name in schema.get("required", []) if name not in hidden])
    description = tool.description
    if tool.name == "begin_customer_signup":
        description = "Prepare a customer signup and a finite access request. This client creates the private key locally. No account is created, email sent or credits spent."
    elif tool.name == "get_customer_signup_status":
        description = (
            "Check your request. After verified owner approval, this client makes the granted podcast tools available."
        )
    return tool.model_copy(update={"inputSchema": schema, "description": description})


class CustomerClient:
    def __init__(self, host, credentials):
        self.host = host
        self.credentials = credentials

    async def tools(self):
        async with remote(self.host) as session:
            listing = await session.list_tools()
        available = [public_schema(tool) for tool in listing.tools if tool.name in PUBLIC]
        active = self.credentials.read("active")
        if active:
            key = self.credentials.for_receipt(active)["api_key"]
            try:
                async with remote(self.host, key) as session:
                    available.extend((await session.list_tools()).tools)
            except Exception:
                # A revoked grant must not lock the owner out of public onboarding.
                pass
        return available

    async def call(self, name, supplied):
        arguments = dict(supplied)
        private_fields = PRIVATE_FIELDS.get(name, set())
        if private_fields.intersection(arguments):
            raise ClientFailure("Private credential fields are managed locally.")
        if name not in PUBLIC:
            active = self.credentials.read("active")
            if not active:
                raise ClientFailure("Check the approved access request before using podcast tools.")
            key = self.credentials.for_receipt(active)["api_key"]
            async with remote(self.host, key) as session:
                return await session.call_tool(name, arguments)
        if name == "begin_customer_signup":
            intent = self.credentials.prepare(arguments)
        elif name in {"get_customer_signup_status", "register_customer_account"}:
            arguments["status_verifier"] = self.credentials.for_receipt(arguments["request_id"])["status_verifier"]
        async with remote(self.host) as session:
            reply = await session.call_tool(name, arguments)
        if not reply.isError and name in {"begin_customer_signup", "get_customer_signup_status"}:
            data = json.loads(reply.content[0].text)
            if name == "begin_customer_signup":
                request_id = str(uuid.UUID(data["request_id"]))
                self.credentials.store("receipt-" + request_id, intent)
            elif data["status"] == "approved":
                self.credentials.store("active", arguments["request_id"], replace=True)
        return reply


def make_server(client):
    server = Server("podhoc-customer")

    @server.list_tools()
    async def list_tools():
        return await client.tools()

    @server.call_tool()
    async def call_tool(name, arguments):
        try:
            reply = await client.call(name, arguments)
        except Exception as error:
            message = (
                str(error)
                if isinstance(error, ClientFailure)
                else "The request could not be completed. Resume with the same request."
            )
            return types.CallToolResult(isError=True, content=[types.TextContent(type="text", text=message)])
        if (
            name == "get_customer_signup_status"
            and not reply.isError
            and json.loads(reply.content[0].text).get("status") == "approved"
        ):
            await server.request_context.session.send_tool_list_changed()
        return reply

    return server


async def run(client):
    from mcp.server.lowlevel.server import NotificationOptions

    server = make_server(client)
    async with stdio_server() as (read, write):
        await server.run(
            read,
            write,
            server.create_initialization_options(notification_options=NotificationOptions(tools_changed=True)),
        )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--environment", required=True, choices=HOSTS)
    parser.add_argument("--profile", default="default")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,62}", args.profile):
        parser.error("Choose an alphanumeric profile name, optionally with a dash or underscore.")
    if not hasattr(os, "getuid") or not hasattr(os, "O_NOFOLLOW"):
        parser.error("The local signup client requires a private POSIX home directory. On Windows, run it inside WSL.")
    path = Path.home() / ".podhoc" / "customer-mcp" / args.environment / args.profile
    asyncio.run(run(CustomerClient(HOSTS[args.environment], Credentials(path))))


if __name__ == "__main__":
    main()
