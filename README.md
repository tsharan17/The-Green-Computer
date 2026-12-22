<div align="center">

<img src="docs/images/banner.svg" alt="The Green Computer" width="100%">

# The Green Computer

## ***"Will your AI model run on your hardware? Find out before you build it."***

**A vendor-neutral platform for designing AI models and hardware together.**<br>
Predict latency, memory, power, energy, heat, throttling, cost and carbon. Try changes. Verify. Export.

[![Live](https://img.shields.io/badge/live-open%20the%20app-2ea44f?style=for-the-badge)](https://the-green-computer.onrender.com)

[![license: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)
![python: 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)
![React: TypeScript](https://img.shields.io/badge/React-TypeScript-61dafb?logo=react&logoColor=white)
![backend tests: 365 passing](https://img.shields.io/badge/backend%20tests-365%20passing-brightgreen)
![API keys: none needed](https://img.shields.io/badge/API%20keys-none%20needed-2ea44f)
![status: public beta](https://img.shields.io/badge/status-public%20beta-orange)

**[Try it online](#try-it-online)** · **[Architecture](docs/architecture.md)** · **[Run it yourself](#run-it-yourself)**

<table>
  <tr>
    <td align="center" width="25%"><h3>🔮 Predict</h3><sub>Power, heat and throttling solved together, <b>before the hardware exists</b></sub></td>
    <td align="center" width="25%"><h3>💡 Recommend</h3><sub>Ranked changes to the model, software, settings, board and cooling</sub></td>
    <td align="center" width="25%"><h3>⚡ See the impact</h3><sub>Click a change and the engine <b>re-runs everything</b></sub></td>
    <td align="center" width="25%"><h3>🛡️ Trust it</h3><sub>Every number has a range and a source</sub></td>
  </tr>
</table>

> **What is new:** one deterministic engine covers the model, the software, the chip and the cooling, so every
> recommendation comes with its own computed before and after. No AI provider is involved.

</div>

---

## Contents

[The problem](#the-problem) · [See it](#see-it) · [Try it online](#try-it-online) · [Why it is different](#why-it-is-different) · [What you can do](#what-you-can-do) · [Hardware and models included](#hardware-and-models-included) · [How it works](#how-it-works) · [Run it yourself](#run-it-yourself) · [Tests](#tests) · [What is and is not verified](#what-is-and-is-not-verified) · [Repository map](#repository-map) · [Related](#related) · [Tech stack](#tech-stack) · [Licence](#licence)

## The problem

> [!IMPORTANT]
> Teams put AI on cameras, robots and small boards, then discover **too late** that the model overheats, slows itself down, breaks the power
> budget or sits on the wrong chip. Fixing it takes weeks of trial and error.

**The Green Computer shows it before anything is built.** From the built-in *Smart camera* example, YOLOv8n on a Jetson Orin Nano 8GB, 30 inputs a
second at 35 °C:

| | Today | With the recommended changes |
|---|:---:|:---:|
| **Outcome** | ⚠️ Uncertain | ✅ Predicted feasible |
| **Latency** | 12.4 ms | 10.8 ms |
| **Power** | 9.63 W | **4.35 W** (55% less) |
| **Temperature** | 73.5 °C | 52.4 °C |
| **Energy per input** | 321 mJ | 145 mJ |

<sub>These are predictions from the engine, not measurements on a device.</sub>

## See it

<table>
  <tr>
    <td width="50%"><a href="docs/images/home.jpg"><img src="docs/images/home.jpg" alt="Home page: Will your AI model run on your hardware?"></a><br><sub><b>Start here.</b> The home page explains it and needs no account.</sub></td>
    <td width="50%"><a href="docs/images/example.jpg"><img src="docs/images/example.jpg" alt="Worked example: smart camera, before and after"></a><br><sub><b>Try an example.</b> A plain answer, what limits it, and which changes help.</sub></td>
  </tr>
</table>

## Try it online

Open **[the-green-computer.onrender.com](https://the-green-computer.onrender.com)**. It is free in early access. The first visit can take a minute while the free server wakes up.

1. **Try an example:** six worked analyses, no account needed.
2. **Create a free account** to analyse your own model and hardware.
3. **Global impact** shows what planning AI for energy could save.
4. **Install it:** *Install the app* in Chrome, Edge or Android, or *Share → Add to Home Screen* on iPhone and iPad. It still needs a connection.

On the hosted service, models are analysed and **never executed**. Timed runs happen on a device you pair yourself. Operated by T Sharan; Terms and Privacy are linked on every page.

## Why it is different

<table>
  <tr>
    <td width="25%" valign="top"><h3>📏 Honest numbers</h3>Every metric has a <code>low..high</code> range and a source: analytical, calibrated, measured, vendor specification or assumed.</td>
    <td width="25%" valign="top"><h3>🧭 Vendor-neutral</h3>From microcontrollers to data-centre GPUs, or describe your own hardware.</td>
    <td width="25%" valign="top"><h3>🔒 Yours</h3>Run it entirely on your own machine, with no keys, no vendor accounts and no AI provider.</td>
    <td width="25%" valign="top"><h3>🚧 Clear about gaps</h3>Unsupported files get a “planned” message and what to send instead, never a fake success.</td>
  </tr>
</table>

## What you can do

```mermaid
flowchart LR
    A[1 Workspace] --> B[2 Model and<br/>hardware] --> C[3 Limits and<br/>environment] --> D[4 Analysis<br/>of today] --> E[5 Try<br/>changes] --> F[6 Plan, compare,<br/>measure] --> G[7 Report<br/>and export]
    E -->|re-run| D
```

<details open>
<summary><b>The seven steps</b></summary>

1. **Workspace.** Private or team projects. Every change of inputs is a version; every analysis, plan, upload and export is in the history.
2. **Model and hardware.** Upload an ONNX model or pick from the library. Pick a board, microcontroller, FPGA or accelerator, or describe your own. Accepted files include device profiles
   (YAML/JSON), Vivado, ST Edge AI and Vela reports, power logs, firmware ELF files and datasheets (read offline; you confirm each value).
3. **Limits and environment.** Throughput, power, latency, memory and accuracy; room temperature, cooling, hours of use, electricity price and grid carbon.
4. **Analysis of today's setup.** The verdict, what limits it, and four figures: board heat map, warm-up curve, where the energy goes, and power over one batch. More detail: system map, execution
   timeline, memory map, cooling charts and every metric with its source.
5. **Recommendations.** Changes at five levels: the model, how it runs, hardware settings, hardware or cooling, and directional chip or board ideas.
6. **Plan, compare, measure.** Combine changes; the engine analyses today, each change alone, and all together. Run the model on your own CPU for measured latency, or import measurements
   (JSON, CSV, nvidia-smi, tegrastats), then compare and calibrate.
7. **Export.** Report (Markdown, HTML, PDF), plan, comparisons, traces, hardware change specification, deployment configuration, scripts, and an INT8 ONNX model when its outputs match the original.

</details>

<details>
<summary><b>Honesty rules</b></summary>

- Predicted traces are labelled predicted. Only real runs or imported logs are measured, and the two are never mixed.
- Exports are labelled *generated and validated*, *generated* or *template*. No changed PCB, RTL or chip-design file is ever produced.
- Accuracy effects of quantisation or pruning are estimates with stated risk, never promises.
- Schematics, PCBs, RTL, netlists and assembly are planned, not supported.

</details>

## Hardware and models included

| | In the library |
|---|---|
| **Edge boards** | Jetson Orin Nano, Orin NX and AGX Orin · Raspberry Pi 5, with or without Hailo-8L · Qualcomm QCS6490 · Kria KV260 |
| **Accelerators** | Hailo-8 · Coral Edge TPU |
| **Microcontrollers** | ESP32-S3 · nRF52840 · STM32H743 · STM32N6 |
| **PCs** | Apple M4 · Ryzen AI 9 HX 370 · Core Ultra 7 258V · Snapdragon X Elite · this computer |
| **Data-centre GPUs** | T4 · L4 · L40S · H100 SXM |
| **Models** | YOLOv8 n, s and m · ResNet-50 · MobileNetV2 · four tiny models for microcontrollers |

## How it works

```mermaid
flowchart LR
    U([Browser<br/>React + Vite]) -->|/api/v1| API[FastAPI]
    API --> AUTH[Accounts and<br/>workspaces]
    API --> ENG[Engine<br/>roofline model + power,<br/>heat and throttling solver]
    API --> TWIN[Digital twin<br/>predicted and<br/>measured traces]
    API --> EXEC[Isolated worker<br/>ONNX Runtime]
    API --> DB[(SQLite or<br/>PostgreSQL)]
    AG([Device agent<br/>on your hardware]) -.->|measurements| API
```

The engine is pure and deterministic: no network and no language model. Full description: [docs/architecture.md](docs/architecture.md).

## Run it yourself

You need Python 3.11+ and Node.js 20+.

| System | Start |
|---|---|
| **Windows** | Double-click **`Start The Green Computer.bat`** |
| **macOS / Linux** | `./start.sh` |

It opens http://localhost:8000. The first start takes a few minutes; later starts take seconds. Press Ctrl+C to stop. Your data stays in `green_computer.db` and `gc_data/`.
Options: `--port 8080`, `--rebuild`, `--no-browser`.

<details>
<summary><b>Developer setup and Docker</b></summary>

```powershell
scripts/dev.ps1          # Windows
```
```bash
scripts/dev.sh           # macOS / Linux / Git Bash
```

`python scripts/demo_data.py http://localhost:8000` fills a demo account with projects, a plan and exports.

With PostgreSQL: `docker compose up --build`. Settings are environment variables, all listed in `.env.example`. Never commit `.env`.

To host your own copy on Render, Neon and Cloudflare R2, or on one machine, see [docs/deploy.md](docs/deploy.md).

</details>

## Tests

```bash
cd backend && .venv/bin/python -m pytest -q
cd backend && .venv/bin/python -m ruff check . && .venv/bin/python -m mypy app
cd frontend && npm run lint && npm run build && npx playwright test
python scripts/acceptance.py http://localhost:8000
```

On Windows use `.venv/Scripts/python`. On 22 Dec 2026 the backend suite gave **365 passed, 3 skipped**.

## What is and is not verified

| Piece | Status |
|---|---|
| Engine, API, accounts, intake, twin, plans, exports | Tested: backend tests, browser journeys, accessibility checks and an acceptance script |
| Predictions | Analytical, with stated assumptions. **Not validated on every board.** The measurements so far are CPU latencies on the development machine |
| PostgreSQL | Migrations and a full journey tested on PostgreSQL 16 |
| Local runs | Real ONNX Runtime CPU runs: latency and operator time, not power or temperature |
| CUDA and TensorRT | Detected and gated; never run here (no NVIDIA GPU) |
| Datasheet PDFs | Tested with generated PDFs; every value must be confirmed by a person |
| OCR for scans | Written, untested |
| Docker Compose stack | Written, not run |
| Recipes and deployment files | Templates; syntax-checked, not run on devices |
| Chip and board ideas | Directional what-ifs, not designs |
| Terms, privacy and acceptable use | **Draft; needs professional legal review** |

More: [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) · [API](docs/api.md) · [Security](docs/security.md) · [Assumptions](docs/assumptions.md) · [For engineers](docs/for-engineers.md) · [Launch plan](docs/LAUNCH_PLAN.md)

## Repository map

| Path | What is in it |
|---|---|
| `backend/app/engine/` | Physics, search, advice and reports |
| `backend/app/twin/` | Execution traces and memory timeline |
| `backend/app/auth/`, `api/`, `services/`, `db/` | Accounts, API, orchestration and data |
| `backend/app/providers/`, `execution/` | Storage, email, and isolated model runs |
| `frontend/src/`, `frontend/e2e/` | React app and browser tests |
| `agent/` | Device agent that measures on your own hardware |
| `bench/` | Benchmark scripts for GPU hosts |
| `scripts/`, `docs/` | Development tools and documentation |

## Related

**[The-Green-Computer-Nebius-Nvidia](https://github.com/tsharan17/The-Green-Computer-Nebius-Nvidia)** is the hackathon edition, where NVIDIA Nemotron explains the engine's results.

## Tech stack

Python · FastAPI · SQLAlchemy + Alembic · NumPy · ONNX Runtime · React · TypeScript · Vite · Playwright · Docker · Render · Neon PostgreSQL · Cloudflare R2

## Licence

[Apache-2.0](LICENSE).
