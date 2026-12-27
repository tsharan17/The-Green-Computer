# The Green Computer for AI assistants

Ask your AI assistant whether an AI model will run on a piece of hardware before you buy or build it. It gets
predicted speed, memory, power, temperature, running cost and carbon, each with a low to high range, and
suggestions for what to change.

## Ask things like

- Can YOLOv8n run at 30 frames per second under 10 W on a Jetson Orin Nano? What should I change?
- Compare a Raspberry Pi 5, a Hailo-8 and a Jetson Orin Nano for YOLOv8n at 30 frames per second.
- Would an 8-billion-parameter language model fit on a Jetson AGX Orin?

## What is inside

- **A connection** to The Green Computer's MCP server at `https://thegreencomputer.com/mcp`. It has six
  read-only tools and needs no account or key.
- **A skill**, `predict-hardware-fit`, that helps the assistant pick the right tool, pass your limits and explain
  the result honestly.

The plugin runs no code on your computer: no hooks, scripts or installs.

## Install

In Claude Code:

```
/plugin marketplace add tsharan17/The-Green-Computer
/plugin install the-green-computer@green-computer-plugins
```

In the Claude app, add the plugin, then turn on its connector on the plugin's page.

In Codex:

```
codex plugin marketplace add tsharan17/The-Green-Computer
codex plugin add the-green-computer@green-computer-plugins
```

In Gemini CLI:

```
gemini extensions install https://github.com/tsharan17/The-Green-Computer
```

Any other assistant that accepts a remote MCP server can use the address above.

## Know the limits

- Every figure is a **prediction, not a measurement**. In the only real checks so far, on one computer,
  predicted times were about two to three times too long. Power and heat have not been checked. Test on
  the real device before you decide.
- It covers built-in devices and models, plus a first estimate for a language model of any size. To
  analyse your own model, use the website.

## Data

When the assistant uses a tool, it sends the values for that question to thegreencomputer.com, such as the model,
the device and your limits. It does not send your conversation or files. The server keeps recent answers in
memory only, and counts requests by IP address for a short time to limit overuse.
[Privacy Policy](https://thegreencomputer.com/#/legal/privacy)

## Help and license

Report a problem in [the project's issues](https://github.com/tsharan17/The-Green-Computer/issues).
Licensed under Apache 2.0.
