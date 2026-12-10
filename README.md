# Podhoc for AI agents

Turn sources you choose into a private podcast of a specified length. Ask your agent to quote the credits before generation, then follow the episode through to the finished audio. The public connection provides setup, account and pricing links. Creating podcasts requires a delegated key from a Podhoc Pro account. [Podhoc installation guide](https://podhoc.com/integrations/ai-agents/)

## Connect without a key

Choose your client and ask it to call `get_started`.

| Client | Install or connect |
| --- | --- |
| Gemini CLI | `gemini extensions install https://github.com/nexoapex/podhoc-agents --ref v1.2.0` |
| Claude Code | Run `/plugin marketplace add nexoapex/podhoc-agents`, then `/plugin install podhoc@podhoc-agents`. |
| Codex CLI | Run `codex plugin marketplace add nexoapex/podhoc-agents --ref codex-marketplace-v1`, then `codex plugin add podhoc@podhoc-agents`. |
| GitHub Copilot CLI | Run `copilot plugin marketplace add nexoapex/podhoc-agents`, then `copilot plugin install podhoc@podhoc-agents`. |
| VS Code | `code --add-mcp '{"name":"podhoc-start","type":"http","url":"https://api-ext.podhoc.com/v1/mcp/start"}'` |
| Cursor | [Add the public Podhoc connection](https://cursor.com/install-mcp?name=podhoc-start&config=eyJ1cmwiOiJodHRwczovL2FwaS1leHQucG9kaG9jLmNvbS92MS9tY3Avc3RhcnQifQ%3D%3D). |
| Other MCP clients | Add `https://api-ext.podhoc.com/v1/mcp/start` as a Streamable HTTP server. |

To add the public setup tool on its own, run `copilot mcp add --transport http podhoc-start https://api-ext.podhoc.com/v1/mcp/start` in GitHub Copilot CLI or `codex mcp add podhoc-start --url https://api-ext.podhoc.com/v1/mcp/start` in Codex CLI.

Install the skill alone with `npx skills add nexoapex/podhoc-agents --skill podhoc`. Connect your MCP client using the public endpoint above, then add your delegated key for podcast tools.

## Create an episode

The official MCP Registry lists the authenticated service as `io.github.nexoapex/podhoc`. Its entry gives the production endpoint and the header for an owner-issued key. [Official MCP Registry entry](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.nexoapex%2Fpodhoc/versions/latest)

1. Sign in to Podhoc and create a delegated key. Choose the scopes, lifetime and credit ceiling for this agent. A read-only grant can check a balance, library or quote. [Manage API access](https://app.podhoc.com/account/api-access)
2. Add `https://api-ext.podhoc.com/v1/mcp` to your client with the `X-Api-Key` header. Keep the key in the client's local secret settings. The public setup connection works on its own. [Claude configuration](clients/claude-mcp.json) · [Codex configuration](clients/codex-mcp.toml) · [Cursor configuration](clients/cursor-mcp.json)
3. Try this request with an account that has generation access.

> Use NASA’s [Moon facts](https://science.nasa.gov/moon/facts/) to make a five-minute English briefing with one voice. Keep it private. Show me the quote and wait for my approval before spending credits. When the episode is ready, give me the audio link.

The client sends a paid request after the owner approves its budget. The owner chooses separately whether to publish a private episode. Keep the request and its idempotency key if the connection times out. [Podhoc agent skill](skills/podhoc/SKILL.md)

## Source and release

Nexo Apex SL maintains this repository for Podhoc’s public client scripts, skill and plugin metadata. The authenticated service runs at Podhoc. The portable bundle has SHA-256 `f19a426027402450005fa86c0c6ea8f495a1be727821d33418f2517f7b4c1137`. This repository also supplies host-specific manifests and a standalone skill entry point for clients that copy only the skill folder. [Download the portable bundle](https://podhoc.com/downloads/podhoc-agents/podhoc-agents-1.2.0.zip) · [Published checksum](https://podhoc.com/downloads/podhoc-agents/podhoc-agents-1.2.0.zip.sha256) · [Portable setup and recovery](docs/portable-bundle.md) · [MIT license](LICENSE)

The published client passed installation checks in GitHub Copilot CLI and Codex CLI. [Copilot release check](https://github.com/github/awesome-copilot/issues/7018#issuecomment-7593654916) · [Codex release check](https://github.com/nexoapex/podhoc-agents/actions/runs/48599499638)
