# Podhoc agent bundle 1.2.0

Create learning podcasts with an explicit publication choice, check credit quotes and follow generation through your own Podhoc account. Pro API access is required, including for test keys. Test generation consumes account credits. This package does not purchase anything, run install hooks or change account settings on installation.

Use the [dev installation guide](https://dev.podhoc.com/integrations/ai-agents/) when testing in dev and the [production installation guide](https://podhoc.com/integrations/ai-agents/) for published releases. Download the ZIP and SHA-256 file from the same guide, verify the checksum, then extract it. Updates are manual: download and verify the next version. Install the skill once per client; do not also copy it into the same client's skills directory.

## Add Podhoc to your agent

Choose the command for your client. The public connection needs no API key:

```sh
claude mcp add --transport http podhoc-start https://api-ext.podhoc.com/v1/mcp/start
codex mcp add podhoc-start --url https://api-ext.podhoc.com/v1/mcp/start
```

Other Streamable HTTP clients can use that same URL. Ask the agent to call `get_started`. It returns Podhoc’s signup, pricing, owner checkout and API access links. You can also run `python3 scripts/podhoc.py start` without a key. For dev, use `https://api-ext.dev.podhoc.com/v1/mcp/start` or `--environment dev start`. Payments take place in the owner's Podhoc checkout.

After you authorize a delegated key, connect the authenticated service using the client files below. Ask, for example: “Create a private five-minute English briefing from https://science.nasa.gov/moon/facts/ using one voice. Show me the quote, wait for my budget approval, then give me the finished audio.” For a two-source production briefing, add https://science.nasa.gov/moon/exploration/ and request a new quote for both sources.

## Customer signup from an MCP client

Signup from an MCP client is a preview on the dev service. The production service does not list these tools yet. If the public server lists `get_signup_requirements`, customers can start signup, propose a credit limit and request a delegated key from their MCP client. The private key stays on the client device. Podhoc activates it only after the verified owner reviews the grant. Marketing is off. New customers can confirm their email and choose a password on Podhoc. Existing customers can sign in with their usual provider.

For the dev service, install [uv](https://docs.astral.sh/uv/) and configure this stdio MCP server. Replace the example path with the absolute path to the downloaded script.

```toml
[mcp_servers.podhoc_customer_dev]
command = "uv"
args = ["run", "--script", "/absolute/path/podhoc-agents-1.2.0/scripts/customer_mcp.py", "--environment", "dev"]
```

On Windows, run the signup client in Windows Subsystem for Linux (WSL). Install uv and extract the bundle in your Linux home directory so the client can protect its credentials with Linux file permissions. From a Windows MCP host, use the configuration below with your distribution name and the absolute Linux paths reported by `command -v uv` and `pwd`. [Microsoft's WSL guide](https://learn.microsoft.com/en-us/windows/wsl/basic-commands)

```toml
[mcp_servers.podhoc_customer_dev]
command = "wsl.exe"
args = ["--distribution", "Ubuntu", "--exec", "/home/you/.local/bin/uv", "run", "--script", "/home/you/podhoc-agents-1.2.0/scripts/customer_mcp.py", "--environment", "dev"]
```

Ask for `get_signup_requirements`, then `begin_customer_signup`. Supply the email, client name, country, interface language, discovery source, current terms revision, token type and exact scopes, lifetime and credit ceiling. A read-only grant can have a limit of zero. The local client generates the key and a separate verifier. Keep the receipt. A new customer calls `register_customer_account` to request email verification. If the code expires or the email gets lost, call that tool on the same receipt with `resend_confirmation=true` after the one-minute cooldown. A new customer then signs in to Podhoc and accepts or declines the displayed terms and profile on the approval page. This works on a Free account. Existing customers skip that step.

The owner reviews the receipt on the Podhoc approval page returned by `begin_customer_signup`, after a normal Podhoc sign-in. The page shows the requested scopes, lifetime and credit ceiling and requires an explicit approval or refusal. Never give a Podhoc password, sign-in session or sign-in token to an agent or MCP client. Only the delegated key is meant for agents. Pro eligibility applies to approval. Subscription and credit purchases have their own checkout consent. After approval, call `get_customer_signup_status` on the original connection to activate the podcast tools. For another account, configure a distinct local `--profile`.

## Local installation

| Client                                                      | Setup                                                                                                          | Scope of verification                                                                                              |
| ----------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| Claude Code                                                 | Start `claude --plugin-dir /absolute/path/podhoc-agents-1.2.0`                                                 | Local manifest validator and protocol contract tests                                                               |
| Codex                                                       | `codex plugin marketplace add /absolute/path/podhoc-agents-1.2.0`, then `codex plugin add podhoc@podhoc-local` | Installed CLI supports local marketplace sources; manifest/configuration checks, no public marketplace publication |
| GitHub Copilot                                              | Install this extracted directory as a local plugin using your client's plugin manager                          | Agent Plugins 1.0 manifest; no live Copilot session verified                                                       |
| Gemini CLI                                                  | `gemini extensions link /absolute/path/podhoc-agents-1.2.0`                                                    | Extension manifest/skill layout; no live Gemini CLI session verified                                               |
| Cursor, OpenCode, Devin, Windsurf, Amp, Pi and other agents | Read `skills/podhoc/SKILL.md` with the complete package available, or use the OpenAPI file and REST client     | Generic REST contract; client-specific installation is not claimed                                                 |

Keep the whole extracted directory together: the skill references its sibling REST client and OpenAPI contract. If copying only a skill is required by a client, update those references to the complete package location. No private GitHub repository access is needed.

## Credentials and first read-only check

Create a Podhoc test API key in your Pro account's API settings and enable the agent grant. Start with read permission, then explicitly approve generation and a finite credit allowance when needed. Choose an expiry of 1–30 days. Publishing and deletion require their own permissions; no grant permits purchases. MCP requires a delegated token, and the same limits apply on REST. Rotating preserves spending and expiry; a new allowance needs an owner-approved grant. Failed/refunded generation does not replenish this delegation budget. Load it into `PODHOC_API_KEY` through your password manager or secret environment; do not paste it into chat or a command that will enter shell history. The script reads it from that environment variable and never displays it.

```sh
python3 scripts/podhoc.py balance
python3 scripts/podhoc.py estimate --minutes 5 --sources 1 --voices 1
```

Test keys allow two requests per minute. Space every request by at least 60 seconds, including balance, estimate and create, and honor `retry_after_seconds` on a 429. If an estimate uses custom source weights, add `--custom-weights`; weighted generation requires a production token.

For the dev service, add `--environment dev` before the command and use a dev account/key. Dev and production credentials are separate. The script never accepts an arbitrary API host.

A five-minute, one-source, single-voice request has a 36-credit base. Default API multipliers are 2× for test and 3.5× for production; the server's live quote is authoritative. The web tariff is different. Test limits: 2 requests/minute, 20/hour, one concurrent generation, five minutes, one public HTTPS source, English. Production defaults: 30/minute, 300/hour and five concurrent generations.

## One explicitly approved creation

Create a local JSON file with only permitted public source URLs:

```json
{
  "urls": ["https://science.nasa.gov/moon/facts/"],
  "target_duration_minutes": 5,
  "auto_publish": false,
  "language": "en",
  "voice_config": { "voice_count": 1, "voices": { "speaker1": "Kore" } },
  "max_credits": 72
}
```

After checking the live quote and approving its cost, save one UUID key, then run:

```sh
python3 scripts/podhoc.py create --request request.json --key YOUR_SAVED_UUID
python3 scripts/podhoc.py status PODCAST_UUID
python3 scripts/podhoc.py download PODCAST_UUID
```

The client makes one request per invocation. It never automatically retries or polls. Retain the key and request after a timeout; repeat them unchanged. Do not replace the key. Use the skill's bounded polling intervals. A queued receipt is not completed audio. Failures print only an allowlisted error code, a validated request ID and numeric retry delay when present. A 409 `IDEMPOTENCY_CONFLICT` requires preserving and inspecting the original request; do not create a replacement. A 409 `QUOTE_CHANGED` means the approved maximum is insufficient; re-estimate before changing it. A failed generation's refund must be verified from the service/account, not inferred from a network error.

```sh
python3 scripts/podhoc.py publish PODCAST_UUID --confirm-public-rights
python3 scripts/podhoc.py retract PODCAST_UUID
python3 scripts/podhoc.py delete PODCAST_UUID --confirm-delete
```

Run these only after the corresponding explicit user decision. Publishing exposes generated content; deleting cannot remove copies somebody already downloaded.

## Authenticated remote MCP

Endpoint: `https://api-ext.podhoc.com/v1/mcp` (dev: `https://api-ext.dev.podhoc.com/v1/mcp`). Authentication: `X-Api-Key`. Protocol: `2025-06-18`, JSON over Streamable HTTP POST; GET returns 405 because no persistent SSE stream is offered. Send `Accept: application/json, text/event-stream` and `Content-Type: application/json`.

The public onboarding URL returns setup guidance; send the delegated key only to the authenticated URL. `clients/codex-mcp.toml` uses an environment-backed header; merge it into your existing configuration rather than replacing that file. Claude users can pass `--mcp-config clients/claude-mcp.json` after exporting the secret environment variable. Do not configure both an equivalent plugin MCP and a second copy of that server. Other clients must support custom authentication headers; OAuth-only integrations are not supported.

References, checked 12 October 2026: [Codex MCP](https://developers.openai.com/codex/mcp/), [OpenAI plugins](https://developers.openai.com/plugins/build/plugins), [Claude plugins](https://code.claude.com/docs/en/plugins-reference), [Copilot plugin reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-plugin-reference), [Gemini extensions](https://geminicli.com/docs/extensions/reference/).
