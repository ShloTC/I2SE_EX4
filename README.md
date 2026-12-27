# The Amazing Race

An autonomous RC racing project for Assignment 4. The system reads the front camera, estimates a path from the track markings, and sends steering and throttle commands to a simulator or the course car. It can also analyze a video without driving a vehicle.

## Results

The final white-mat run lasted 60 seconds. The race page counted three laps of 17.1, 18.2 and 19.0 seconds. The team reported that the car stayed close to the edge. See [car findings](docs/CAR_FINDINGS.md) for earlier runs, limitations and the distinction between lane detection and staying inside the physical lane.

- [Final run replay](docs/media/final_run.mp4)
- [Final run filmed on a phone](docs/media/final_run_phone.mp4)

## Setup

Use Python 3.12 or newer. From the repository root, create a virtual environment and install the project and test dependencies.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest -q
```

If your installed Python is newer than 3.12, use that interpreter to create the environment. The commands below use `python` from an activated environment. On Windows you can instead use `.\.venv\Scripts\python.exe`.

### Linux or macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m pytest -q
```

The simulator is optional. Install `.[sim]` with Git available if you need Donkey Car integration. Running the simulator also requires a compatible simulator executable and environment.

## Run on a video

This reads a local video and saves results under `runs/`. Replace the example path with a real video file.

```bash
python -m racer video --video path/to/input.mp4 --config config/white_mat.json
```

The output folder contains `original.mp4`, `overlay.mp4`, `commands.csv`, `telemetry.csv` and `summary.json`. The overlay is downscaled to at most 640 pixels wide. The CSV `speed` column is commanded throttle in percent, not measured vehicle speed.

## Run in Donkey Car

```bash
python -m pip install '.[sim]'
python -m racer sim --exe /path/to/donkey_sim --config config/sim.example.json --seconds 60
```

Replace the executable path for your system. `--env` can select another installed Gymnasium environment. The example configuration targets a yellow divider. See [simulation review](docs/SIMULATION_REVIEW.md) for setup and limitations.

## Run the physical car

Connect the laptop to the car's Wi-Fi. Check the camera, steering direction, neutral, stop behavior and configured throttle on a controlled track before arming. Keep a physical cutoff accessible. The white-mat configuration contains settings for the tested car and mat. Review them before using another car or track.

```bash
python -m racer car --config config/white_mat.json --car-config config/car.white_mat.json --arm --seconds 60
```

`--arm` and `safety_confirmed` in the car configuration are both required. The adapter sends neutral commands on a detected timeout, but the car's response to a lost connection can be delayed. Stop the run with Ctrl+C and be ready to switch the car off.

## Race page

On Linux, `scripts/present.sh` joins the configured car Wi-Fi profile and opens the race page. It expects NetworkManager (`nmcli`), `ip`, `ping`, a browser opener and a virtual environment at `.venv`. Plug in the laptop for a long run.

```bash
scripts/present.sh
```

The page shows the camera overlay, commands, processed frame rate and lap times. Press **Start driving** to begin and **Stop** to request a stop. A replay is available when a recorded `original.mp4` is found or supplied with `REPLAY`. `--replay-only` skips the Wi-Fi join; the page is still configured with a car drive option, so use Replay for a non-driving demo.

The server binds to `127.0.0.1` by default. For a manual Windows launch, generate a private token and start the page after verifying the car settings.

~~~powershell
$env:RACER_WEB_TOKEN = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(16))"
.\.venv\Scripts\python.exe -m racer serve --serve-mode car --arm --config config/white_mat.json --car-config config/car.white_mat.json --seconds 60
~~~

Open `http://127.0.0.1:8000` and enter the token from `$env:RACER_WEB_TOKEN` when prompted. Starting the server alone does not start driving. A phone needs network access to the laptop and an explicitly configured `--host` address. Use a trusted network and keep the token private.

## Project layout

```text
src/racer/
  adapters/   Video, Donkey and Wi-Fi car connections
  control/    Steering, pursuit and optional visual speed hold
  core/       Shared types, processing loop and recovery
  vision/     Marking detection, overlays and lap detection
  recording/  Video and CSV recording
  web/        Race page and run manager
config/       Track and car settings
scripts/      Presentation and recording helpers
tests/        Automated checks
docs/         Design, evaluation and run findings
```

## Documentation

- [Requirements](docs/SRS.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Simulation review](docs/SIMULATION_REVIEW.md)
- [Tuning and benchmarks](docs/TRAINING_BENCHMARK.md)
- [Test plan](docs/TEST_PLAN.md)
- [Car findings](docs/CAR_FINDINGS.md)

## Course resources

- [Assignment 4](https://docs.google.com/document/d/14_jicoe6Cy0URttLHZS8wWPrPN0YX39p/edit)
- [Course FPV videos](https://drive.google.com/drive/folders/1zMIV-rVv_wuREcIlwvaJFOS4YzLVBvpX)
- [Course RC control example](https://github.com/naomital/my-car-control/tree/master)
- [Donkey simulator guide](https://docs.donkeycar.com/guide/deep_learning/simulator/)
