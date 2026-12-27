---
name: predict-hardware-fit
description: Predict how an AI model would run on a hardware device, using The Green Computer's tools. Use when someone asks whether a model will fit or run fast enough on a board, chip or GPU (Jetson, Raspberry Pi, microcontroller, FPGA, data-centre GPU), which device to choose, how much power, heat, cost or carbon it would use, or how to meet a speed, power or memory limit.
---

# Predict whether an AI model fits a device

The tools come from the `green-computer` MCP server. They calculate; you choose the inputs and explain the result. If they are not available, say that the green-computer connector needs to be turned on. Do not make up figures in their place.

## Choose the tool

| The question | Tool |
|---|---|
| Will this model run on this device, and what should change? | `analyse_deployment` |
| Which of these devices is better? | `compare_devices` (two to five) |
| Does this exact setup meet these limits? | `check_requirements` |
| Will a language model fit, and how fast? | `estimate_llm` |
| Which devices or models are known? | `search_hardware`, `list_models` |

If you do not know an id, find it with `search_hardware` or `list_models`.

## Set the inputs

- Pass every limit the person gave: speed, power, latency, memory, air temperature.
- Pass the precision, batch and power mode they use today, if they said. Otherwise the tool assumes the most precise format and the highest power mode.
- If they gave no speed, the default is 30 inputs per second. That suits video but not, for example, a keyword spotter or a sensor. Pick a sensible figure and say what you picked.
- For running cost, pass their electricity price. The default is 0.15 per kWh in no particular currency, so do not add a currency symbol to it.
- Ask a question first only when the answer would change which model or device you look up.

## When the model or device is not in the library

Say so. You may offer the closest one that is, but name it as a stand-in and say how it differs. Never present its result as the result for the thing they asked about. They can analyse their own model at https://thegreencomputer.com with a free account.

`estimate_llm` works for any size, but it has no 4-bit option. If they plan to use 4-bit weights, say that INT8 is the lowest it covers and that 4-bit weights need roughly half the memory. A `no` at INT8 is then not a no for their plan.

## Read the result

- `predicted_feasible`, or `yes`: the whole range meets the limits.
- `uncertain`: the range crosses a limit. This is not a yes. Name the limit.
- `infeasible`, or `no`: even the best case misses a limit.
- `current` is the setup as described. `recommended` is the lowest-energy setup found that meets the limits, so it may be slower than `current` on purpose.
- When ranges for two devices overlap, there is no clear winner on that measure.
- `lowest_energy_that_meets_limits` is about energy only, and names only a device that clearly meets every limit. `lower_energy_but_uncertain` lists devices predicted to use less energy that may miss a limit. Mention them and the limit in doubt.

## Explain it

1. Start with the answer: yes, no or uncertain, and the reason in one sentence.
2. Give the figures that matter for the question, with units and the low to high range, for example "about 13 ms (10 to 17 ms)".
3. List the changes worth making and their trade-offs. Lower precision, such as INT8, can reduce accuracy, and that loss is assumed, not tested.
4. State the assumptions you chose.
5. Say once that these are predictions, not measurements, and that they should test on the real device before buying or building. The `basis` text in each result says how far the predictions have been checked. Use it.

Do not call a figure measured, benchmarked or guaranteed. If you add something from your own knowledge, such as a price, keep it separate from the tool's figures.

## If a tool fails

- Unknown id: the message lists the valid ones. Choose the match and try again.
- Busy or too many analyses: wait as long as it says, then try once more. If it still fails, tell the person.
