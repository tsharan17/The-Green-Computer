"""The MCP server: lets AI assistants ask the engine for predictions at /mcp, without an account.

Read only. It sees built-in models and devices and nothing else: no account, project, upload or
measurement is read, and nothing a caller sends is stored. The engine computes every number and each
one keeps its range and source. No language model is called here; the caller's assistant is the only one.

Stateless (each request stands alone), so it needs no memory between calls and survives restarts.
Limits on a shared server, all changeable: GC_MCP_REQUESTS_PER_MIN per address, GC_MCP_RUNS_PER_MIN
analyses per address and GC_MCP_TOTAL_RUNS_PER_MIN for everyone together (many people can share one
address, because hosted assistants call from their provider's servers). GC_MCP=0 turns it off.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any, Literal

import anyio.to_thread
from fastapi import HTTPException
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import Field
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app import __version__
from app.config import Settings
from app.data_loader import load_devices, load_models
from app.engine.llm import LAYERS_DEFAULT, estimate_llm
from app.engine.optimise import baseline_config, optimise
from app.schemas.config import Config
from app.schemas.hardware import HardwareProfile
from app.schemas.metrics import Metric
from app.schemas.model import ModelProfile
from app.schemas.project import Constraints, ProjectSpec, Workload
from app.schemas.results import EvaluationResult, OptimisationResult
from app.security import LIMITER, _int_env, analysis_slot, client_ip
from app.services.advisor_service import BUILTIN_ONLY, enrich_builtin

PATH = "/mcp"
MAX_BODY_BYTES = 64 * 1024
MAX_COMPARED = 5
SLOT_WAIT_S = 30.0
MAX_WAITING = 8  # calls held at once; the website shares the same worker threads
NO_POWER_LIMIT_W = 1e9  # the engine needs a figure; a limit nobody gave is never reported as a check
HIDDEN_DEVICES = {"host-cpu"}  # the development computer: "this computer" means nothing to a remote caller

BASIS = (
    "Predicted by an analytical model, not measured. low and high are the model's best and worst case, and "
    "real results can fall outside them. The only real checks so far, on one computer, found predicted times "
    "about two to three times too long; power and heat are unchecked. "
    "Benchmark on the device before relying on a number."
)
INSTRUCTIONS = (
    "Predicts how an AI model would run on a hardware device: speed, memory, power, temperature, running cost "
    "and carbon. Device and model ids are the ones in the library's hardware and model lists. Every figure is a prediction "
    "with a low to high range, not a measurement."
)
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)

Precision = Literal["fp32", "fp16", "int8"]
Kind = Literal["edge_soc", "datacenter_gpu", "sbc", "accelerator", "mcu", "fpga", "laptop_soc"]
ModelId = Annotated[str, Field(max_length=120, description="Id of a model in the library, e.g. yolov8n")]
DeviceId = Annotated[str, Field(max_length=120, description="Id of a device in the library, e.g. jetson-orin-nano")]
Fps = Annotated[float, Field(gt=0, le=1e6, allow_inf_nan=False, description="Inputs (such as video frames) to process each second")]
Ambient = Annotated[float, Field(ge=-60, le=125, allow_inf_nan=False, description="Air temperature around the device in °C")]
MaxPower = Annotated[float | None, Field(gt=0, le=1e6, allow_inf_nan=False, description="Highest acceptable average power in watts")]
MaxLatency = Annotated[float | None, Field(gt=0, le=1e9, allow_inf_nan=False, description="Longest acceptable time per input in ms")]
MaxMemory = Annotated[float | None, Field(gt=0, le=1e6, allow_inf_nan=False, description="Most memory the model may use in GB")]
MinAccuracy = Annotated[float, Field(gt=0, le=1, description="Share of the model's original accuracy that must be kept (0.9 = 90%)")]
CurrentPrecision = Annotated[Precision | None, Field(description="Number format used today. Default: the device's most precise supported format")]
CurrentBatch = Annotated[int, Field(ge=1, le=1024, description="Inputs processed together today")]
CurrentMode = Annotated[str | None, Field(max_length=120, description="Id of one of the device's power modes, e.g. 7W. Default: the highest power mode")]


# --- shaping results ------------------------------------------------------------------------


def _sig(v: float) -> float:
    return float(f"{v:.4g}")


def _metric(m: Metric) -> dict[str, Any]:
    return {"value": _sig(m.value), "low": _sig(m.low), "high": _sig(m.high), "unit": m.unit, "source": m.provenance.value}


METRICS = {
    "latency": "latency", "throughput": "capacity_fps", "average_power": "power_avg", "peak_power": "power_peak",
    "energy_per_input": "energy_per_inference", "memory": "memory", "temperature": "temperature",
    "accuracy_kept": "accuracy", "running_cost": "cost_per_day", "carbon": "carbon_per_day",
}  # fmt: skip
SHORT = ("latency", "throughput", "average_power", "energy_per_input", "memory", "temperature")


def _metrics(r: EvaluationResult, names: tuple[str, ...] = tuple(METRICS)) -> dict[str, Any]:
    return {n: _metric(r.metrics[METRICS[n]]) for n in names}


def _setup(c: Config, hw: HardwareProfile) -> dict[str, Any]:
    out: dict[str, Any] = {
        "precision": c.precision, "batch": c.batch,
        "power_mode": c.power_mode_id, "cooling": hw.cooling(c.cooling_id).name,
    }  # fmt: skip
    if c.clock_trim < 1:
        out["clock_percent"] = round(c.clock_trim * 100)
    if c.resolution_scale < 1:
        out["input_resolution_percent"] = round(c.resolution_scale * 100)
    if c.sparsity > 0:
        out["pruned_percent"] = round(c.sparsity * 100)
    return out


def _checks(r: EvaluationResult, spec: ProjectSpec) -> list[dict[str, Any]]:
    """One line per requirement. A power limit the caller did not give is left out."""
    no_power = spec.constraints.max_power_w >= NO_POWER_LIMIT_W
    return [
        {"requirement": c.name, "must_be": f"{c.sense} {c.limit:.4g} {c.unit}", "best_case": _sig(c.optimistic),
         "worst_case": _sig(c.pessimistic), "result": c.status}
        for c in r.checks if not (no_power and c.name == "power (average)")
    ]  # fmt: skip


def _about(model: ModelProfile, hw: HardwareProfile) -> dict[str, Any]:
    return {"model": {"id": model.id, "name": model.name}, "device": {"id": hw.id, "name": hw.name}}


# --- looking things up ----------------------------------------------------------------------


def _devices() -> dict[str, HardwareProfile]:
    return {k: d for k, d in load_devices(BUILTIN_ONLY).items() if k not in HIDDEN_DEVICES}


def _device(device_id: str) -> HardwareProfile:
    known = _devices()
    if device_id not in known:
        raise ToolError(f"Unknown device_id. Known ids: {', '.join(sorted(known))}.")
    return known[device_id]


def _model(model_id: str) -> ModelProfile:
    known = load_models()
    if model_id not in known:
        raise ToolError(f"Unknown model_id. Known ids: {', '.join(sorted(known))}.")
    return known[model_id]


def _precisions(hw: HardwareProfile) -> list[str]:
    return sorted(p for p, v in hw.peak_tflops.items() if v > 0)


def _spec(
    model: ModelProfile, hw: HardwareProfile, workload: Workload, *, max_power_w: float | None,
    max_latency_ms: float | None, max_memory_gb: float | None, min_accuracy: float,
    precision: str | None = None, batch: int = 1, power_mode: str | None = None,
) -> ProjectSpec:  # fmt: skip
    current = baseline_config(hw, None).model_dump()
    if precision is not None:
        if precision not in _precisions(hw):
            raise ToolError(f"{hw.name} does not run {precision}. It supports: {', '.join(_precisions(hw))}.")
        current["precision"] = precision
    if power_mode is not None:
        modes = [m.id for m in hw.power_modes]
        if power_mode not in modes:
            raise ToolError(f"Unknown power mode for {hw.name}. Known ids: {', '.join(modes)}.")
        current["power_mode_id"] = power_mode
    current["batch"] = batch
    return ProjectSpec(
        name="mcp", model_id=model.id, device_id=hw.id, baseline=Config.model_validate(current), workload=workload,
        constraints=Constraints(
            max_power_w=NO_POWER_LIMIT_W if max_power_w is None else max_power_w, max_latency_ms=max_latency_ms,
            max_memory_gb=max_memory_gb, min_accuracy=min_accuracy,
        ),
    )  # fmt: skip


# --- running the engine, within limits ------------------------------------------------------

_CACHE: OrderedDict[tuple[str, bool], OptimisationResult] = OrderedDict()
_CACHE_LOCK = threading.Lock()
_CACHE_MAX = 128
_WAITING = threading.BoundedSemaphore(MAX_WAITING)
BUSY = "The service is busy with other analyses. Try again in a moment."


def _limit_runs(ctx: Context) -> None:
    request = ctx.request_context.request
    who = client_ip(request) if isinstance(request, Request) else "unknown"
    for key, limit in ((f"mcp-run:{who}", _int_env("GC_MCP_RUNS_PER_MIN", 60)),
                       ("mcp-run-all", _int_env("GC_MCP_TOTAL_RUNS_PER_MIN", 120))):  # fmt: skip
        wait = LIMITER.check(key, limit, 60.0)
        if wait is not None:
            raise ToolError(f"Too many analyses right now. This free service limits usage; try again in about {int(wait) + 1} seconds.")


def _search(spec: ProjectSpec, model: ModelProfile, hw: HardwareProfile, advice: bool) -> OptimisationResult:
    """Assistants often send several calls at once, so wait a little for a free slot before refusing."""
    if not _WAITING.acquire(blocking=False):
        raise ToolError(BUSY)
    try:
        deadline = time.monotonic() + SLOT_WAIT_S
        while True:
            try:
                with analysis_slot():
                    res = optimise(spec, model, hw)
                    return enrich_builtin(spec, model, hw, res) if advice else res
            except HTTPException:  # no free slot
                if time.monotonic() > deadline:
                    raise ToolError(BUSY) from None
                time.sleep(0.1)
    finally:
        _WAITING.release()


def _run(ctx: Context, spec: ProjectSpec, model: ModelProfile, hw: HardwareProfile, advice: bool = False) -> OptimisationResult:
    """The same question gives the same answer, so repeats come from memory and count towards no limit."""
    key = (spec.model_dump_json(), advice)
    with _CACHE_LOCK:
        if key in _CACHE:
            _CACHE.move_to_end(key)
            return _CACHE[key]
    _limit_runs(ctx)
    res = _search(spec, model, hw, advice)
    res.points, res.top = [], []  # thousands of candidates that no tool returns
    with _CACHE_LOCK:
        _CACHE[key] = res
        while len(_CACHE) > _CACHE_MAX:
            _CACHE.popitem(last=False)
    return res


# --- the tools ------------------------------------------------------------------------------


def search_hardware(
    query: Annotated[str, Field(max_length=100, description="Words from a name, vendor or id, e.g. 'jetson' or 'raspberry pi'. Empty lists all")] = "",
    kind: Annotated[Kind | None, Field(description="Only this type of device")] = None,
    max_power_w: Annotated[float | None, Field(gt=0, allow_inf_nan=False, description="Only devices with a power mode at or below this many watts")] = None,
    min_memory_gb: Annotated[float | None, Field(ge=0, allow_inf_nan=False, description="Only devices with at least this much memory in GB")] = None,
) -> dict[str, Any]:
    """List the hardware devices in the library (edge boards, microcontrollers, FPGAs, laptop chips, data-centre GPUs), with memory, number formats and power modes. Each device's id is included."""
    words = query.lower().replace("-", " ").split()
    found = []
    for d in sorted(_devices().values(), key=lambda d: d.name):
        text = f"{d.id} {d.name} {d.vendor} {d.kind}".lower().replace("-", " ").replace("_", " ")
        if not all(w in text for w in words) or (kind and d.kind != kind):
            continue
        if max_power_w is not None and min(m.cap_w for m in d.power_modes) > max_power_w:
            continue
        if min_memory_gb is not None and d.mem_gb < min_memory_gb:
            continue
        found.append({
            "id": d.id, "name": d.name, "vendor": d.vendor, "kind": d.kind, "memory_gb": _sig(d.mem_gb),
            "precisions": _precisions(d), "power_modes": [{"id": m.id, "max_w": _sig(m.cap_w)} for m in d.power_modes],
        })  # fmt: skip
    return {"count": len(found), "devices": found,
            "note": "Specifications come from published figures and stated assumptions, not from our own measurements."}  # fmt: skip


def list_models() -> dict[str, Any]:
    """List the AI models in the library (image classification, object detection, small audio and sensor models), with each model's id, size and work per input. Language models are not in this list."""
    return {"models": [
        {"id": m.id, "name": m.name, "task": m.task, "input": m.input_desc, "parameters_million": m.params_m,
         "gflops_per_input": m.gflops}
        for m in sorted(load_models().values(), key=lambda m: m.name)
    ]}  # fmt: skip


def analyse_deployment(
    ctx: Context,
    model_id: ModelId,
    device_id: DeviceId,
    fps: Fps = 30.0,
    ambient_c: Ambient = 25.0,
    max_power_w: MaxPower = None,
    max_latency_ms: MaxLatency = None,
    max_memory_gb: MaxMemory = None,
    min_accuracy: MinAccuracy = 0.9,
    precision: CurrentPrecision = None,
    batch: CurrentBatch = 1,
    power_mode: CurrentMode = None,
    hours_per_day: Annotated[float, Field(ge=0, le=24, description="Hours in use each day")] = 24.0,
    price_per_kwh: Annotated[float, Field(ge=0, le=100, allow_inf_nan=False, description="Electricity price per kWh in your own currency")] = 0.15,
    grid_gco2_per_kwh: Annotated[float, Field(ge=0, le=5000, allow_inf_nan=False, description="Grams of CO2e per kWh of electricity")] = 400.0,
) -> dict[str, Any]:
    """Predict speed, memory, power, temperature, running cost and carbon for one model on one device, for the current setup and for the lowest-energy setup that meets the limits, with suggested changes. Takes about a second."""
    model, hw = _model(model_id), _device(device_id)
    wl = Workload(fps=fps, ambient_c=ambient_c, hours_per_day=hours_per_day, price_per_kwh=price_per_kwh, grid_gco2_per_kwh=grid_gco2_per_kwh)
    spec = _spec(model, hw, wl, max_power_w=max_power_w, max_latency_ms=max_latency_ms, max_memory_gb=max_memory_gb,
                 min_accuracy=min_accuracy, precision=precision, batch=batch, power_mode=power_mode)  # fmt: skip
    res = _run(ctx, spec, model, hw, advice=True)

    def side(r: EvaluationResult) -> dict[str, Any]:
        return {"setup": _setup(r.config, hw), "outcome": r.feasibility.value, "metrics": _metrics(r),
                "bottleneck": r.bottleneck, "throttle_risk": r.throttle_risk, "checks": _checks(r, spec)}  # fmt: skip

    return {
        **_about(model, hw), "summary": res.verdict.summary if res.verdict else res.message,
        "current": side(res.baseline), "recommended": side(res.best) if res.best else None,
        "suggestions": [{"change": a.title, "effect": a.gain, "why": a.why, "trade_offs": a.tradeoffs,
                         "confidence": a.confidence, "effort": a.effort} for a in res.advice[:5]],
        "assumptions": {"inputs_per_second": fps, "ambient_c": ambient_c, "hours_per_day": hours_per_day,
                        "price_per_kwh": price_per_kwh, "grid_gco2_per_kwh": grid_gco2_per_kwh},
        "basis": BASIS,
    }  # fmt: skip


def compare_devices(
    ctx: Context,
    model_id: ModelId,
    device_ids: Annotated[list[Annotated[str, Field(max_length=120)]], Field(min_length=2, max_length=MAX_COMPARED, description="Two to five ids of devices in the library")],
    fps: Fps = 30.0,
    ambient_c: Ambient = 25.0,
    max_power_w: MaxPower = None,
    max_latency_ms: MaxLatency = None,
    max_memory_gb: MaxMemory = None,
    min_accuracy: MinAccuracy = 0.9,
) -> dict[str, Any]:
    """Compare one model on two to five devices under the same workload and limits. Each device is shown with the lowest-energy setup found for it, and devices that cannot meet the limits say why."""
    model = _model(model_id)
    devices = [_device(d) for d in dict.fromkeys(device_ids)]
    if len(devices) < 2:
        raise ToolError("Give at least two different device ids.")
    rows: list[dict[str, Any]] = []
    for hw in devices:
        spec = _spec(model, hw, Workload(fps=fps, ambient_c=ambient_c), max_power_w=max_power_w,
                     max_latency_ms=max_latency_ms, max_memory_gb=max_memory_gb, min_accuracy=min_accuracy)  # fmt: skip
        res = _run(ctx, spec, model, hw)
        shown = res.best or res.baseline
        rows.append({
            "device": {"id": hw.id, "name": hw.name}, "meets_limits": bool(res.best and res.verdict and res.verdict.improved and res.verdict.improved.ok),
            "outcome": shown.feasibility.value, "setup": _setup(shown.config, hw), "metrics": _metrics(shown, SHORT),
            "problems": [c["requirement"] for c in _checks(shown, spec) if c["result"] != "pass"],
        })  # fmt: skip
    ok = [r for r in rows if r["meets_limits"]]
    # Only a device that clearly meets the limits is named, so say which others would use less energy but might not.
    energy = lambda r: r["metrics"]["energy_per_input"]["value"]  # noqa: E731
    lowest = min(ok, key=energy) if ok else None
    unsure = sorted((r for r in rows if not r["meets_limits"] and r["outcome"] == "uncertain"), key=energy)
    return {"model": {"id": model.id, "name": model.name}, "devices": rows, "lowest_energy_that_meets_limits": lowest["device"]["id"] if lowest else None,
            "lower_energy_but_uncertain": [r["device"]["id"] for r in unsure if lowest is None or energy(r) < energy(lowest)],
            "assumptions": {"inputs_per_second": fps, "ambient_c": ambient_c, "min_accuracy": min_accuracy},
            "basis": BASIS + " Ranges that overlap do not show a clear winner. Purchase price is not included."}  # fmt: skip


def check_requirements(
    ctx: Context,
    model_id: ModelId,
    device_id: DeviceId,
    fps: Fps,
    ambient_c: Ambient = 25.0,
    max_power_w: MaxPower = None,
    max_latency_ms: MaxLatency = None,
    max_memory_gb: MaxMemory = None,
    min_accuracy: MinAccuracy = 0.9,
    precision: CurrentPrecision = None,
    batch: CurrentBatch = 1,
    power_mode: CurrentMode = None,
) -> dict[str, Any]:
    """Check whether one specific setup is predicted to meet its requirements, such as 30 inputs per second under 10 W. Each requirement passes, fails or is uncertain (the range crosses the limit). When it falls short, the smallest changes that would fix it are listed."""
    model, hw = _model(model_id), _device(device_id)
    spec = _spec(model, hw, Workload(fps=fps, ambient_c=ambient_c), max_power_w=max_power_w, max_latency_ms=max_latency_ms,
                 max_memory_gb=max_memory_gb, min_accuracy=min_accuracy, precision=precision, batch=batch, power_mode=power_mode)  # fmt: skip
    res = _run(ctx, spec, model, hw)
    checks = _checks(res.baseline, spec)
    results = {c["result"] for c in checks}
    answer = "no" if "fail" in results else "uncertain" if "uncertain" in results or not (res.verdict and res.verdict.baseline.ok) else "yes"
    out = {**_about(model, hw), "predicted_to_meet_all": answer, "setup": _setup(res.baseline.config, hw), "checks": checks,
           "notes": res.baseline.notes, "basis": BASIS}  # fmt: skip
    if answer != "yes" and res.repair:
        out["fixes"] = [{"changes": p.changes, "outcome": p.feasibility.value} for p in res.repair.plans[:3]]
        out["fixes_note"] = res.repair.message
    return out


def estimate_language_model(
    device_id: DeviceId,
    parameters_million: Annotated[float, Field(gt=0, le=5_000_000, allow_inf_nan=False, description="Model size in millions of parameters, e.g. 8000 for an 8B model")],
    precision: Annotated[Precision, Field(description="Number format of the weights")] = "int8",
    prompt_tokens: Annotated[int, Field(ge=1, le=1_000_000, description="Tokens in the prompt")] = 256,
    context_tokens: Annotated[int, Field(ge=1, le=2_000_000, description="Most tokens kept in memory (prompt plus answer)")] = 2048,
    layers: Annotated[int, Field(ge=1, le=500, description="Transformer layers, used for the memory cache size")] = LAYERS_DEFAULT,
) -> dict[str, Any]:
    """Give a first estimate of tokens per second, time to first token, memory, power and energy for a language model of a given size on one device, and whether it fits in memory. For one user at a time. 4-bit weights are not covered."""
    hw = _device(device_id)
    try:
        r = estimate_llm(hw, parameters_million, precision, prompt_tokens, context_tokens, layers)
    except ValueError as e:
        raise ToolError(str(e)) from None
    metrics = {k: _metric(Metric.model_validate(r[k])) for k in ("tokens_per_s", "first_token_s", "memory_gb", "power_w", "energy_per_token_j")}
    memory, usable = r["memory_gb"], r["usable_memory_gb"]
    fits = "yes" if memory["high"] <= usable else "no" if memory["low"] > usable else "uncertain"
    if fits == "no":
        # A speed for a model that cannot be loaded would mislead.
        metrics = {"memory_gb": metrics["memory_gb"]}
    return {"device": {"id": hw.id, "name": hw.name}, "precision": precision, "power_mode": r["power_mode"],
            "predicted_to_fit_memory": fits, "usable_memory_gb": usable, "metrics": metrics,
            "limited_by": r["limit"], "notes": r["notes"], "basis": BASIS}  # fmt: skip


def build_server() -> MCPServer:
    server = MCPServer(
        name="the-green-computer", title="The Green Computer", version=__version__, instructions=INSTRUCTIONS,
        website_url="https://www.thegreencomputer.com", log_level=None,  # the app sets up logging
    )  # fmt: skip
    for name, title, fn in (
        ("search_hardware", "Search hardware", search_hardware),
        ("list_models", "List models", list_models),
        ("analyse_deployment", "Analyse a deployment", analyse_deployment),
        ("compare_devices", "Compare devices", compare_devices),
        ("check_requirements", "Check requirements", check_requirements),
        ("estimate_llm", "Estimate a language model", estimate_language_model),
    ):
        server.tool(name=name, title=title, annotations=READ_ONLY)(fn)
    return server


# --- serving it from the web app ------------------------------------------------------------


class McpEndpoint:
    """The /mcp route. The server inside is made at start-up, because each one can only be started once."""

    def __init__(self) -> None:
        self.inner: ASGIApp | None = None

    @asynccontextmanager
    async def running(self, settings: Settings) -> AsyncIterator[None]:
        server = build_server()
        # Browsers send Origin: only our own pages may call. The Host check guards private servers against
        # rebinding; everything here is public, and the app is reached under several names.
        security = TransportSecuritySettings(validate_host=False, allowed_origins=[settings.public_url, *settings.allowed_origins])
        inner = server.streamable_http_app(
            streamable_http_path=PATH, stateless_http=True, json_response=True,
            max_request_body_size=MAX_BODY_BYTES, transport_security=security,
        )  # fmt: skip
        async with server.session_manager.run():
            self.inner = inner
            try:
                yield
            finally:
                self.inner = None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if self.inner is None:
            await JSONResponse({"detail": "Starting. Try again in a moment."}, 503)(scope, receive, send)
            return
        limit = _int_env("GC_MCP_REQUESTS_PER_MIN", 300)
        key = f"mcp:{client_ip(Request(scope))}"
        # The limiter can use the database, so keep it off the event loop.
        wait = await anyio.to_thread.run_sync(LIMITER.check, key, limit, 60.0)
        if wait is not None:
            seconds = str(int(wait) + 1)
            await JSONResponse({"detail": f"Too many requests. Try again in about {seconds} seconds."}, 429,
                               headers={"Retry-After": seconds})(scope, receive, send)  # fmt: skip
            return
        await self.inner(scope, receive, send)
