# The Amazing Race

**A toy car, one camera, and a track it has to follow by itself.**

The car sends its camera picture to a laptop. The laptop finds the dashed line, works out
where to steer, and sends the command back, about 25 times a second.

[![The car driving a lap of the white mat, filmed from above](docs/media/final_run.gif)](docs/media/final_run_phone.mp4)

*One lap of our final run, at double speed.*

### [▶ Watch the full run](docs/media/final_run_phone.mp4) &nbsp;·&nbsp; [▶ See what the car saw](docs/media/final_run.mp4)

## Results
In the final run the car drove for the full **60 seconds** and never lost the line.

| Lap 1 | Lap 2 | Lap 3 | Average |
|---:|---:|---:|---:|
| **17.1 s** | 18.2 s | 19.0 s | 18.1 s |

Our first full lap, earlier the same day, took about 22 seconds.

**Still to improve:** it runs a little close to the inside edge in left bends.

## How it drives
```mermaid
flowchart LR
  C["Car camera"] -->|"picture, over Wi-Fi"| F["Find the dashes"]
  F --> A["Aim at a point ahead"]
  A --> S["Set the speed"]
  S -->|"steering and throttle"| C
```

1. **Find the dashes.** It looks for dark marks of the right size on a bright mat and joins them into a path.
2. **Aim ahead.** It steers towards a point further along that path, like looking up the road
   instead of at your feet. This is called *pure pursuit*.
3. **Set the speed.** It judges its speed from how fast the dashes go by, and slows for bends.

There's no trained model: every step is a rule we can read, test and tune. If it loses the line
for more than a few frames, it stops.

## The race page
Start, stop and follow a run from the browser:

![The race page: camera view with the detected line, time left, lap times and a large Stop button](docs/media/race_page.png)

**Space** or **Esc** stops the car. The page also counts laps and can replay a recorded run.

## Run it
You need **Python 3.12+**. You don't need the car to run the tests or try a video.

```bash
git clone https://github.com/ShloTC/I2SE_EX4
cd I2SE_EX4
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'

# run the tests (a few seconds)
python -m pytest -q

# find the line in a video filmed from the car
python -m racer video --video path/to/input.mp4 --config config/white_mat.json
```

The last command saves a video with the line drawn on it in a new folder under `runs/`. For a clip
to try, see the [course videos](https://drive.google.com/drive/folders/1zMIV-rVv_wuREcIlwvaJFOS4YzLVBvpX).
Each track needs its own settings, and these are for the white mat.

<details>
<summary><b>On Windows</b></summary>

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest -q
```

In the other commands, use `.\.venv\Scripts\python.exe` instead of `python`.

</details>

<details>
<summary><b>What a run saves</b></summary>

| File | What's in it |
|---|---|
| `original.mp4` | The camera picture |
| `overlay.mp4` | The same, with the detected line and commands drawn on it |
| `commands.csv` | Steering and throttle for each frame. `speed` is the throttle sent, in percent, not the car's real speed |
| `telemetry.csv` | Measurements from the simulator, when there are any |
| `summary.json` | Number of frames, duration and why the run ended |

</details>

## Drive the car
> **Before the first drive,** check steering, stop and throttle with the wheels off the ground.
> Keep a hand near the car: if the Wi-Fi drops, it can take a few seconds to stop.

On Linux, switch the car on, plug the laptop in and run:

```bash
scripts/present.sh
```

It joins the car's Wi-Fi and opens the race page. Put the car on the dashes and press **Start driving**.

<details>
<summary><b>On Windows, or without the script</b></summary>

Join the car's Wi-Fi first. To open the race page from PowerShell:

```powershell
$env:RACER_WEB_TOKEN = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(16))"
$env:RACER_WEB_TOKEN
.\.venv\Scripts\python.exe -m racer serve --serve-mode car --arm --config config/white_mat.json --car-config config/car.white_mat.json --seconds 60
```

Open `http://127.0.0.1:8000` and paste in the token it printed. The car doesn't move until you press Start.

To drive without the page:

```bash
python -m racer car --config config/white_mat.json --car-config config/car.white_mat.json --arm --seconds 60
```

**This one starts driving as soon as it sees the line.** Stop it with Ctrl+C.

</details>

<details>
<summary><b>Other tracks</b></summary>

- **Hill map:** `RACE_CONFIG=config/hill.json CAR_SETTINGS=config/car.hill.json scripts/present.sh`.
  The car can back up when a corner is too tight. It hasn't completed a lap here.
- **Pink map:** `RACE_CONFIG=config/pink.json scripts/present.sh`. It finds the dashes in our
  recordings, but we haven't driven it with these settings.

</details>

<details>
<summary><b>In the Donkey Car simulator</b></summary>

```bash
pip install '.[sim]'
python -m racer sim --exe /path/to/donkey_sim --config config/sim.example.json --seconds 60
```

You need the simulator program and Git installed. See the [simulation review](docs/SIMULATION_REVIEW.md).

</details>

## What we learned on the track
- **It followed people's shoes.** On another map the car left the mat and chased dark shoes across the
  floor. It now ignores marks that aren't on a bright surface.
- **Recording slowed the driving.** Saving two full-size videos took 34 of the 40 milliseconds we have
  for each frame. We made one of them smaller.
- **Steering is late.** A command takes about a quarter of a second to act, so the car has to aim ahead.

The measurements are in [car findings](docs/CAR_FINDINGS.md).

## Documents
- **[Requirements (SRS)](docs/SRS.md):** what it must do
- **[Architecture](docs/ARCHITECTURE.md):** the parts and how they fit together
- **[Test plan](docs/TEST_PLAN.md):** what the tests cover, and the checks on the real car
- **[Tuning and benchmarks](docs/TRAINING_BENCHMARK.md):** how to tune and measure it
- **[Simulation review](docs/SIMULATION_REVIEW.md):** using the simulator, and its limits
- **[Car findings](docs/CAR_FINDINGS.md):** every run, and what we measured on the car

Course material: [the brief](https://docs.google.com/document/d/14_jicoe6Cy0URttLHZS8wWPrPN0YX39p/edit) ·
[car control example](https://github.com/naomital/my-car-control/tree/master) ·
[Donkey simulator guide](https://docs.donkeycar.com/guide/deep_learning/simulator/)

<details>
<summary><b>Where the code is</b></summary>

- `src/racer/vision/`: finds the line, counts laps and draws the overlay
- `src/racer/control/`: steering and speed
- `src/racer/core/`: the main loop, and backing up when stuck
- `src/racer/adapters/`: connections to the car, the simulator and video files
- `src/racer/recording/`: saves each run
- `src/racer/web/`: the race page
- `config/`: settings for each track and car
- `scripts/`: opening the race page and recording laps
- `tests/`: the test suite

</details>

---
Introduction to Software Engineering, Exercise 4.
