# MCP server: predictions for AI assistants

The Green Computer answers AI assistants (Claude, ChatGPT and others) through the Model Context Protocol
at `/mcp`, for example `https://thegreencomputer.com/mcp`. No account or key is needed.

The assistant asks, the engine calculates. The Green Computer itself still calls no language model.

## Tools (all read only)

| Tool | Answers |
|---|---|
| `search_hardware` | Which devices are in the library, with memory, number formats and power modes |
| `list_models` | Which AI models are in the library |
| `analyse_deployment` | Speed, memory, power, temperature, running cost and carbon for one model on one device, now and with the recommended setup |
| `compare_devices` | The same model on two to five devices |
| `check_requirements` | Whether a setup meets its limits: yes, no or uncertain, with the smallest fixes |
| `estimate_llm` | A first estimate for a language model: tokens per second, memory, power |

Every figure is a prediction with a low to high range and its source. None is a measurement, and each answer
says so. Models and devices are the built-in ones only.

## Try it

The public guide is on the site at `/#/connect`.

- **Claude**: Customize > Connectors > Add > Add custom connector, paste the address, sign-in method "No sign-in".
- **Claude Code**: `claude mcp add --transport http green-computer https://thegreencomputer.com/mcp`
- **On your own computer**: start the app and use `http://localhost:8000/mcp` with a local client such as
  Claude Code. Claude on the web cannot reach your computer.

Example: "Can YOLOv8n run at 30 frames per second under 10 W on a Jetson Orin Nano? What should I change?"

## Claude plugin

`plugin/` holds the Claude plugin: this server's address plus a skill that helps Claude choose a tool, pass
the limits and explain ranges honestly. It runs no code. Check it with `claude plugin validate ./plugin` and
try it with `claude --plugin-dir ./plugin`. `backend/tests/test_plugin.py` keeps it in step with the server.

`.claude-plugin/marketplace.json` at the repository root lets people install it from this repository. To list
it in Claude's directory, submit this repository with the plugin path `plugin`. The directory refuses
repositories over 50 MiB, so keep large media out. Raise `version` in `plugin.json` with every release.

## Other AI apps

They all use the same server and the same skill. Keep the plugin version equal in every manifest;
`backend/tests/test_plugin.py` checks that.

| App | Files | To list it |
|---|---|---|
| ChatGPT and Codex | `openai-plugin/`, with the skill and icon from `plugin/` | Verify your identity with OpenAI, run `python scripts/plugin_zip.py`, upload the ZIP at platform.openai.com/plugins and pass the domain check. Review also needs a demo video |
| Cursor | `.cursor-plugin/marketplace.json`, `plugin/.cursor-plugin/plugin.json` | Submit the repository at cursor.com/marketplace/publish |
| Gemini CLI | `gemini-extension.json`, `skills/` (a copy, because Gemini reads only the top of the repository) | Add the topic `gemini-cli-extension` to the GitHub repository; the gallery finds it |
| Official MCP Registry | `server.json` (its version is the app's version) | `mcp-publisher login github`, then `mcp-publisher publish` |

For OpenAI's domain check, set `GC_OPENAI_APPS_CHALLENGE` to the token from their portal and release. The site
then serves it at `/.well-known/openai-apps-challenge`. The token is public.

## Privacy and safety

- It cannot reach accounts, projects, uploads, measurements or any workspace's own devices.
- Nothing a caller sends is stored. Recent answers stay in memory so repeats are quick. The rate limiter
  counts calls per address.
- Calls from other websites' pages are refused (Origin check), and a request may be at most 64 KB.

## Settings

| Variable | Meaning | Default on a shared server (off locally) |
|---|---|---|
| `GC_MCP` | `0` turns the server off | on (everywhere) |
| `GC_MCP_REQUESTS_PER_MIN` | Requests per address | 300 |
| `GC_MCP_RUNS_PER_MIN` | Analyses per address | 60 |
| `GC_MCP_TOTAL_RUNS_PER_MIN` | Analyses for everyone together | 120 |
| `GC_OPENAI_APPS_CHALLENGE` | OpenAI's domain check token | not set |

Hosted assistants call from their provider's servers, so many people can share one address. Analyses also
share the website's limit on how many run at once (`GC_MAX_CONCURRENT_ANALYSES`), and at most eight wait.

Code: `backend/app/mcp_server.py`. Tests: `backend/tests/api/test_mcp.py`.
