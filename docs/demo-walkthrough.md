# Demo walkthrough: sample models and steps

Three small ONNX files and a step-by-step script for presenting the full workflow. The pages and
step names below are the ones in the app's stepper (`frontend/src/flow.ts`).

## Sample files (`samples/onnx/`)

Regenerate any time with `backend/.venv/Scripts/python scripts/make_sample_onnx.py`.

| File | What it stands for | Input | Layers parsed | Params | Work per input |
|---|---|---|---|---|---|
| `tiny_cnn_cifar.onnx` | Small image classifier (camera, robot vision) | 1x3x32x32 | 9 | 0.14 M | 0.059 GFLOPs |
| `kws_dscnn.onnx` | Keyword spotter on an MFCC patch (voice command on a microcontroller) | 1x1x49x10 | 11 | 0.021 M | 0.005 GFLOPs |
| `anomaly_autoencoder.onnx` | Sensor anomaly detector (industrial monitoring) | 1x128 | 6 | 0.022 M | 0.00004 GFLOPs |

The "Layers parsed", "Params" and "Work per input" columns are what the platform's own ONNX parser
reported for these files. The weights are **random, not trained**: speed, memory, energy and heat
depend on the network's shape, not its weights, so predictions and local runs are meaningful, but
accuracy is not. Say so when you present. For a real-weights demo, use a library model (below) or
export your own network to ONNX.

Also in the repo: the app's built-in library models (`yolov8n/s/m`, `resnet-50`, `mobilenet-v2`,
`tiny-kws-dscnn`, `tiny-vww-mobilenet`, ...) and 22 devices, so a demo can run with no upload at all.

## Setup (once)

1. Start the app: double-click `Start The Green Computer.bat`, or `scripts/dev.ps1`. It opens
   http://localhost:8000. Or use the hosted beta: https://the-green-computer.onrender.com
2. Create an account. (Optional: `python scripts/demo_data.py` fills a demo account with three
   analysed projects, a saved plan, exports and a local run, if you want results ready beforehand.)

## Demo A (10 minutes): "Will this keyword spotter fit a battery-powered MCU?"

Uses `kws_dscnn.onnx`.

1. **Model and hardware** (stage 1). Upload `kws_dscnn.onnx`. Point out the graph summary: 11 layers,
   about 20 thousand parameters. Choose the hardware **STM32H743** from the library.
2. **Requirements and environment** (stage 1). Input rate 4 per second, ambient 30 C, maximum power
   0.5 W, maximum latency 250 ms.
3. **Check the inputs** (stage 2). Show the verification report: model and device found, weights fit
   in memory at the lowest precision, power limit against idle power. Note it never claims the design
   is electrically correct. Press **Analyse**.
4. **Analysis** (stage 3). Read the verdict and what limits the setup. Show the four figures (board
   heat map, warm-up curve, where the energy goes, power over one batch). Point at the `low..high`
   band and the "predicted" label on every number. Nothing has been changed yet.
5. **More detail** (optional views): *Memory map* (tensor lifetimes against capacity, which is
   usually the story on an MCU), *Execution timeline* (operator by operator), *System map* (layers
   placed on the hardware).
6. **Try changes** (stage 4). Pick a suggested change, for example INT8 quantisation, and show the
   analysis re-run with it next to today's. Note the accuracy effect is a stated prior, not a promise.
7. **Build and compare a plan** (stage 5). Combine two changes, compare against today and each change
   alone, then **save** the plan (kept as an immutable version).
8. **Predicted vs measured** (stage 5). Explain what is measured and what is predicted, and that the
   two are never mixed.
9. **Export** (stage 6). Download the engineering report (PDF) and the plan package; mention the
   hashed `MANIFEST.json` as the change receipt.

## Demo B (10 minutes): "Predicted vs measured on real hardware"

Uses `tiny_cnn_cifar.onnx` or a library model such as `resnet-50`.

1. Upload the model and choose **Jetson Orin Nano**; set 30 inputs per second, ambient 30 C.
2. Run the analysis; show predicted latency, power and temperature with bands.
3. **Predicted vs measured**: run the model on this server's CPU (ONNX Runtime, isolated and
   time-limited). Show the measured latency and operator trace labelled "measured" beside the
   prediction, never merged into it. Say plainly that a CPU run measures latency and operator time,
   not power or temperature.
4. Optional: import a measurement file (`nvidia-smi`, `tegrastats`, power CSV) or pair a real device
   through the remote agent (`docs/remote-agent.md`), then **calibrate**, which has a leave-one-out
   acceptance gate.
5. Export the comparison.

## Demo C (5 minutes): "No account, no upload"

Open the **Try** page and pick an example case: Smart camera (YOLOv8n on a Jetson Orin Nano, 35 C,
15 W budget), Robot vision, Voice command on a microcontroller, Inspection on an FPGA, GPU inference
server, or Cloud detection service. Each is analysed by the engine and shown read-only, labelled as a
prediction.

## Third sample: the anomaly autoencoder

Use `anomaly_autoencoder.onnx` on **ESP32-S3** or **nRF52840** with a tight power limit to show a
case where the model is tiny and the result is dominated by idle power and memory, not compute.

## What to say about honesty (the part that sets it apart)

- Every number has a range and a source: measured, calibrated, analytical (predicted) or assumed.
- It never falls back silently from measured to predicted.
- The engine computes every number; there is no AI assistant and no external provider.
- Unsupported inputs (schematics, PCB, RTL, netlists, firmware) get an honest "planned" answer.
- Chip and circuit ideas are directional what-ifs, not designs.

## Not verified here

I generated the three files and confirmed they pass the ONNX checker, run in ONNX Runtime and parse in
the platform's parser. I did not run the app end to end for these files, so the verdicts, numbers and
the exact suggested changes you will see are not recorded here. Do one dry run before presenting and
note the real figures.
