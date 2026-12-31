# The timing test on a public benchmark: task Lift

Technical notes for this folder: what the test is, what the folder contains, how to run the test again, and what it does not show.

## What the test asks

The test asks whether a model learns worse from demonstrations whose streams carry a timing error, and whether it learns as well as from perfect data once the error is known and removed.

The demonstrations are those of the public benchmark *robomimic*, task *Lift*, in which a simulated robot arm lifts a cube. One person gave 200 demonstrations by steering the arm. The data file has one row every 50 ms. A row contains what a model sees (the position and orientation of the hand, how far the fingers are open, the position and orientation of the cube, and its position relative to the gripper) and the command that was given at that instant.

The test has five steps.

1. **Replay.** Each demonstration is replayed in the benchmark's simulator. Within one step of 50 ms the simulator performs 25 steps of 2 ms, and the replay reads every stream after each of them. Every stream is therefore known every 2 ms, on the simulator's single clock.
2. **Training sets.** A training set pairs each command with readings from a chosen instant. If this is the instant of the command, the set contains the file's own rows, and the timing is perfect. Any other instant gives a set with a timing error of known size. There are 41 sets: perfect timing, and 4 kinds of error in 5 sizes and 2 setups. Every set has the same rows: all rows of a demonstration except its last one.
3. **Training.** The same small model is trained on each set with the same seed, so that nothing but the timing differs between two models of one seed. The main run does this for ten seeds, and the repeat for five.
4. **Trials.** Each trained model attempts the task 50 times in the simulator, from the same 50 starting states for every model of a run. A trial counts as solved when the task's own check reports success within 400 steps. In a trial the model receives all readings from one and the same instant, so the robot in use has no timing error.
5. **Tables.** Each trained model is one line of `results/runs_lift.jsonl`. `report_round3.py` creates the tables and the chart from those lines.

The kinds of error (`sets.py`):

| Kind | What it is |
|---|---|
| `aligned` | No error: perfect timing |
| `fixed` | The same error in every demonstration. The readings are *older* than the command |
| `fixed_neg` | The same error in every demonstration. The readings are from *after* the command, so they show a part of what the command did |
| `random` | A different error in each demonstration, anywhere between −size and +size. The trainer is not told of it |
| `corrected` | What remains of such an error once it is known and removed: a small error, different in each demonstration, anywhere between −1 and +1 ms. The programs correct nothing: they draw the small error itself, and the size only states which draw it is |

The sizes are 5, 10, 20, 50 and 100 ms.

The two setups, called way 1 and way 2 in the result files, differ in the readings that are shifted. In setup 1, only the readings of the cube are shifted, and the robot's own readings are from the instant of the command. In setup 2, everything that the model sees is shifted relative to the command.

## What is needed

- **Python 3.11 and these packages**, in the versions that produced the results: robosuite 1.5.2, mujoco 3.3.7, numpy 1.26.4, scipy 1.17.1, numba 0.68.1, llvmlite 0.50.0, h5py 3.16.0, opencv-python-headless 4.11.0.86, pillow 13.0.0, termcolor 3.4.0, tqdm 4.70.2, absl-py 2.5.1, etils 1.15.0, fsspec 2026.9.0, glfw 2.11.1, PyOpenGL 4.0.0, typing_extensions 4.16.0, zipp 4.1.2. No images are rendered. PyTorch is not needed, because the model is written in numpy (`policy_np.py`). The other dependencies of robosuite were not installed for these runs. With them the programs should run the same, but this was not tested.
- **The benchmark's data file for Lift** ("ph", low-dimensional, version 1.5): `low_dim_v15.hdf5`, 21 084 088 bytes, SHA-256 `2067777cb8b532e9263dd09fd6448c41cc31224bb27be4a3b734010ae13eb540`. It was downloaded on 29 December 2026 from `https://huggingface.co/datasets/robomimic/robomimic_datasets/resolve/main/v1.5/lift/ph/low_dim_v15.hdf5`. It is not part of this folder. Put it at `data/lift/low_dim_v15.hdf5`, or set the environment variable `TRAINING_TEST_DATA` to the folder that contains `lift/low_dim_v15.hdf5`.
- The replay (about 40 MB) is derived from the data file. It is written to `cache/`, or to the folder named by `TRAINING_TEST_CACHE`. It is not part of this folder either.

**Licences, as their sources stated them on 29 December 2026.**

- The data files (their page, `https://huggingface.co/datasets/robomimic/robomimic_datasets`): "mit".
- robomimic, the benchmark's own programs (`https://github.com/ARISE-Initiative/robomimic`, file `LICENSE`): MIT License, Copyright (c) 2021 Stanford Vision and Learning Lab. This test does not use them.
- robosuite 1.5.2 (the file `LICENSE` of the installed package): MIT License, Copyright (c) 2022 Stanford Vision and Learning Lab and UT Robot Perception and Learning Lab.
- mujoco 3.3.7 (the installed package's own statement): Apache-2.0.

This folder contains no copy of the data file and none of those packages. Three places in `sim_env.py` closely follow robosuite's own code. `fine_step` is the simulator's `step`, written out so that the simulator can be read after every inner step. `reset_to` makes the same calls in the same order as robosuite's function of that name, and it follows robomimic's function of that name as well. The two formulas in `FilePace.apply` are those with which robosuite moves the gripper. The notices of robosuite and robomimic are in [`LICENSE`](../LICENSE).

## How to run it again

Python is started with `-I` because the data file comes from an outside source. With this option, Python leaves the current folder and the user's own Python settings out of its search for modules. Each program adds one folder to that search: its own, which contains the other programs. `-B` prevents Python from writing compiled files. These three settings give each worker one core:

    export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1

Run the programs in this order:

1. `python -I -B inspect_data.py data/lift/low_dim_v15.hdf5` prints what the data file contains.
2. `python -I -B replay.py lift` replays the 200 demonstrations, in about two minutes. It writes the replay to the cache folder and a few lines to `results/replay_lift.txt`.
   `python -I -B replay.py lift plain` does the same with the installed gripper as it is, for comparison. It keeps only `results/replay_lift_plain.txt`.
3. `python -I -B check_sets.py lift` checks the training sets against the data file. Every check line must end in "pass", and the last line must be ALL PASS (`results/check_sets_lift.txt`).
4. `python -I -B speeds.py lift` reports how fast the hand and the cube move (`results/speeds_lift.txt`).
5. `python -I -B run_round3.py lift 0 10 6` trains the models of seeds 0 to 9 and runs their trials, six models at a time. This is the main run, with 410 models.
   `python -I -B run_round3.py lift 0 5 4 1 20,50,100` is the repeat, with 125 models for the sizes 20, 50 and 100 ms and with everything drawn again except the 200 demonstrations.
   A model that is already in `results/runs_lift.jsonl` is not made again. To make all of them again, move that file away first.
6. `python -I -B spot_check3.py lift 37 4` makes every 37th model of the result file again, 15 of 535, and compares every field of the stored line except the two times (`results/spot_check_lift.txt`).
7. `python -I -B probe_tryobs.py lift` shows to which instant the readings belong that the simulator returns after its own step (`results/tryobs_lift.txt`).
8. `python -I -B diagnose.py lift 0 30` shows what one model of each of the worst sets does in 30 trials (`results/diagnose_lift.txt`).
9. `python -B report_round3.py` needs only numpy, and no simulator. It writes the tables, `results/summary.json` and the chart.

One model takes about a minute and a half on one core of a laptop (Apple M1, 16 GB of memory). When four workers were monitored, a worker used up to 1.4 GB of memory. The main run took about 10 hours of computing time in total, and the repeat about 3.6 hours.

On the machine that produced the results, a model that is made again gives the same line to the last digit, except for the two times. This was the case for all 15 that were made again. On another machine, or with other versions of the packages, the last digits of the physics may differ, and a trial can then end differently. This was not tested.

## The files

| File | What it is |
|---|---|
| `sim_env.py` | A wrapper for the simulator: loading a stored state, reading the observation, one step read every 2 ms (`fine_step`), the gripper at the pace of the data file (`FilePace`), one trial (`rollout`), fixed starting states (`set_start`) |
| `inspect_data.py` | Prints what a data file contains |
| `replay.py` | Replays the demonstrations and stores every stream every 2 ms |
| `sets.py` | Builds the training sets from the 2 ms streams: the two setups, the kinds, the split into training and held-out demonstrations |
| `check_sets.py` | Checks the sets against the data file and against the 2 ms streams |
| `policy_np.py` | The model and its training, in numpy: the average of five small networks, each with two hidden layers |
| `model_config.json` | The settings of the model. They were chosen with training sets of perfect timing only, by the number of trials solved. The record of that choice is not in this folder |
| `run_round3.py` | Trains the models and runs their trials; one line per model in `results/runs_lift.jsonl` |
| `spot_check3.py` | Makes single models again and compares them with the stored lines |
| `report_round3.py` | Tables, summary and chart from the result lines; the rule for "shown" |
| `speeds.py` | Speeds of the hand and the cube, and the time from which the cube lies still |
| `probe_tryobs.py` | To which instant the readings belong that the simulator returns after its own step |
| `diagnose.py` | What the models of the worst sets do in a trial |
| `results/runs_lift.jsonl` | The results: 535 lines, one per trained model, of which 410 are from the main run and 125 from the repeat |
| `results/tables_lift.md`, `tables_lift_repeat.md`, `tables_lift_repeat_compare.md` | The tables: main run, repeat, and the two side by side |
| `results/summary.json` | Every number of the tables, and a few more per set |
| `results/chart-benchmark.svg`, `.png` | The chart of the main run |
| `results/replay_lift.txt`, `replay_lift_plain.txt`, `check_sets_lift.txt`, `speeds_lift.txt`, `tryobs_lift.txt`, `spot_check_lift.txt`, `diagnose_lift.txt` | The output of the programs above |

The names `run_round3.py`, `report_round3.py` and `spot_check3.py` keep a "3" because this test was the third round of a larger test of timing.

## One line of `results/runs_lift.jsonl`

Each line describes one trained model.

| Field | Meaning |
|---|---|
| `task` | `lift` |
| `way` | 0 for perfect timing, otherwise the setup, 1 or 2 |
| `kind`, `size` | The kind of timing error and its size in ms |
| `seed` | The number of the seed: 0 to 9 in the main run, 0 to 4 in the repeat. The training is seeded with 1000 × `world` + `seed`, which determines the initial weights and the order of the training rows |
| `world` | 0 for the main run, 1 for the repeat |
| `success`, `tries` | The number of trials solved, and the number of trials performed (50) |
| `outcomes` | One character per trial, in the order of the starting states: 1 for solved, 0 for not solved |
| `val_true` | Error of the predicted command on the held-out demonstrations, on rows with perfect timing |
| `val_own` | The same on held-out rows whose timing is like that of the training set. This is the score that a team sees if it does not know about the error |
| `train_rmse` | The same error on the training rows |
| `grip_wrong_true` | In how many of 100 held-out rows the sign of the gripper command is wrong |
| `steps_ok_mean` | Mean number of steps of a solved trial. `null` where no trial was solved (5 lines) |
| `rows` | Number of training rows |
| `train_s`, `roll_s` | Seconds for training and for the trials, on the machine that produced the results |
| `variant` | `clean` in every line. The label stands for the two things of the section "Two things this test does that the plain simulator does not" |

## How a number in a table is made

The success rate of one model is the share of its 50 trials that the simulator counts as solved. A cell of a table is the mean over the seeds. Only seeds that have every set of the run are used, so every cell is based on the same seeds.

"Loss" compares each model with the model of the same seed that was trained on perfect timing: the success rate with perfect timing minus that of the model in question, in percentage points. The table gives the mean of these differences over the seeds, and its standard error.

A loss is marked "shown" if the set has at least 5 models, the loss is at least 3 percentage points, and it is at least t standard errors. Here t is the two-sided 1% point of Student's t for that number of models: 3.25 for ten models, 4.60 for five.

"Loss against the steadier yardstick" compares each model with the mean of the other models of the same seed whose timing is perfect or corrected to 1 ms. Otherwise, all sets of one seed are compared with one and the same perfect model, so a chance deviation of that one model shifts them all together. The second yardstick is a check on this effect.

## Two things this test does that the plain simulator does not

1. **In a replay, the gripper command is moved at the pace of the simulator that produced the data file** (`sim_env.FilePace`). The installed simulator moves it at a different pace. With the installed pace, the fingers at the end of a replayed step miss the file's next row by more than 1 mm in one row of 100. With the file's pace, they end within 0.02 mm of it in 99 rows of 100. `results/replay_lift.txt` and `results/replay_lift_plain.txt` give the numbers for every stream.
2. **In a trial, the simulator is made to compute all positions before they are read** (`sim.forward()`, in `sim_env.rollout`). Every number that the model receives is then from the end of the step. Without that call, the hand and the cube are read as they were 2 ms before the end of the step, and the fingers as they are at its end. The call does not change the simulator's state (`probe_tryobs.py`, `results/tryobs_lift.txt`).

Between two rows of the file, the values are those of the replay. A replayed step does not end exactly on the file's next row, so the 2 ms values of each step are adjusted so that they end on it (`sets.Fine`; `results/check_sets_lift.txt` states by how much). The perfect set uses only rows of the file. The sets with a constant error of 50 or 100 ms also use only rows of the file, with one exception: where the readings are from 100 ms after the command, the last row that a set takes from a demonstration reads the end of the replayed last step.

## What this test does not show

1. **It is a simulation.** A person gave the demonstrations, but in a simulator. The test involves no real robot, no real camera and no real clock. We introduced the timing errors on purpose, at chosen sizes.
2. **It says nothing about any recorder.** Nothing here states how large the timing errors of a real device are.
3. **The model sees no images.** The "camera" is the simulator's knowledge of where the cube is. A model that reads images may behave differently.
4. **The model is small and has no memory.** It decides from a single row. The benchmark's own models are larger and are trained far longer, and some of them remember earlier rows. They may be more or less sensitive.
5. **One task, one person.** The task has no moving target. The cube moves by itself only at the start: in the first step of every demonstration it drops 12 mm onto the table. From 0.2 s on it is slower than 1 cm/s in every demonstration. From then on it moves by at most 1.6 mm until it next moves faster, and at that point the gripper is within 35 mm of it (`results/speeds_lift.txt`). The demonstrations are those of one practised operator.
6. **The robot in use has perfect timing.** A constant error is in the training data only.
7. **Sizes in steps.** The error at which the task begins to suffer can only be placed between two of the sizes that were tested.
8. **The success rate is close to its maximum.** With perfect timing the task is solved in nearly all trials (94.8% in the main run). A set that made the model better could hardly show it.
9. **The simulator of the trials is not quite the simulator of the demonstrations.** In a trial, the gripper command moves at the pace of the installed simulator, whereas in the demonstrations it moved at the pace of the simulator that produced the data file. This is the same for every model, but no model here is tested under exactly the conditions of its training data.

## What was checked, and what was not

- `check_sets.py` compares the sets with the data file: 35 check lines, all "pass".
- `spot_check3.py` made 15 of the 535 models again. All 15 reproduced their stored lines, to the last digit in every field except the two times.
- The result lines were written before the programs were given the form they have here. For this folder, paths of the machine that ran them were replaced, comments were reworded, and code that these runs do not use was removed. Four small things were added: a new name for the file of the replay, a wider comparison in `spot_check3.py`, three lines of output in `speeds.py`, and a test for the tool that creates the PNG. After that the replay was made again, and it was equal to the replay behind the results, to the last digit. Every training set had the same checksum as before, and the tables were the same, byte for byte. The files that these comparisons used, the earlier replay and the lists of checksums, are not in this folder.
- An earlier run of this task is not in this folder. It was made before the programs contained the two things of the section "Two things this test does that the plain simulator does not". It was stopped, and the runs that are here replaced it.
- Not checked: another machine, and other versions of the packages. With the programs in the form they have here, only 15 of the 535 models were made again.
