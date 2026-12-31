# The training test

**What this folder is.** [The standard](../sync-fusion-standard-v0.1.md) summarises a test of our own, and [`details/training.md`](../details/training.md) gives slightly more detail. The test examines three questions: whether a model learns worse from recordings that break a rule of the standard, whether the loss is gone when the rule is kept, and whether fewer recordings are then enough. This folder contains the results of that test, its programs, and at least one line for every model behind the numbers.

Read [`RESULTS.md`](RESULTS.md) first. It describes the two tasks, what was compared, the results, and what the test does not show. This file states where each number comes from and how to check it.

Both parts of the test are simulations. They contain no real recording and no device of any maker.

## What is here

| | |
|---|---|
| [`RESULTS.md`](RESULTS.md) | The results in words, with their tables |
| [`HOW-TO-TEST.md`](HOW-TO-TEST.md) | How to run such a test for a task of your own, with real recordings |
| [`first-part-belt/`](first-part-belt/) | The first part: a task of our own, in which a hand picks a block from a moving belt. The folder contains the test of timing, the tests of the other rules, and a test of how many recordings are needed. Each was run twice. Only Python and numpy are needed. Its [`README.md`](first-part-belt/README.md) describes each file and how to run the test again |
| [`second-part-lift/`](second-part-lift/) | The second part: the test of timing repeated on the task *Lift* of the public benchmark robomimic, in which a robot arm lifts a cube from a table. Running it again requires the benchmark's simulator and its data file, which are not in this folder. Its [`NOTES.md`](second-part-lift/NOTES.md) states where to get them, how to run the test again, and what it does not show |
| [`check_numbers.py`](check_numbers.py) | Compares the tables of `RESULTS.md`, the two tables of `details/training.md` and the numbers in the standard and on the front page with the result files |

## Check the tables

Run this command from the top folder, which contains the standard:

    python3 training-test/check_numbers.py

The program needs Python 3.9 or later and nothing else. It recomputes every number from the result files and compares it with the number in the text. It only reads files and writes none. It prints one line for every table and every group of sentences, and `ALL THE SAME` at the end.

If a number in the text differed from the files, the program would name it and end with `DIFFERENT`.

## Where each number comes from

**The two tables of `details/training.md`.** They give numbers of the first part, in the first setup, as the mean over the three belts. The table with the eight faults is from the first run, whereas the table with the number of recordings gives the lowest and the highest result of both runs and, for clocks that are 20 ms apart, of both directions.

**The numbers in the standard itself, and on the front page.** The success rates with and without the rules are from the table with the eight faults. The numbers after 20 and after 2,000 recordings are the mean of both runs and, for clocks that are 20 ms apart, also of both directions. The number after four times as much training is from the first run, the only one in which this was tried. The other numbers in section 11 of the standard come from the same files: the repeat is the second run, the second setup has a column of its own in the tables of `RESULTS.md`, the duplicates are point 5 below its first table, and *Lift* is the second part. The function `check_standard` in `check_numbers.py` states how each of them is calculated.

**The first part.** All files are in `first-part-belt/`.

| In `RESULTS.md`, section 1 | Where it comes from |
|---|---|
| The rows of the table on U3 | `results/runs.csv` for the first run and `results_world1/runs.csv` for the second. The column is `success_pct`. A number in the table is the mean of the ten models of one belt, one setup (column `wiring`) and one training set |
| The other rows of the table | `results_arms/` for the first run and `results_arms_world1/` for the second: `holes.csv` for F5, `incomplete.csv` for the longer missing interval (F5), `gap.csv` for U5, `calib.csv` for F6, `future.csv` for U6 and `delay.csv` for U8. The column is the same |
| How far beside the block the models grasped (point 1 below the table) | `runs.csv`, column `grasp_x_mean_mm` |
| The usual score (point 4) | `runs.csv`, column `held_same_rmse_mm` |
| The split by row, and the copies (point 5) | `split.csv`, columns `test_rmse_mm` and `unseen_rmse_mm`. For each model, the percentage by which the first is below the second is computed from them. A number in `RESULTS.md` is the mean of these percentages over the 30 models of one set, which are three belts times ten seeds |
| How many recordings are needed | `results_how_many/runs.csv` for the first run and `results_how_many_world1/runs.csv` for the second. A number in the two tables is the mean of `success_pct` over 15 models: three belts times five seeds. The small table with more training is computed in the same way from `results_how_many/longer_training.csv` |
| The second robot | The columns whose names end in `_n03_pct` |
| The errors of 5 and 10 ms, in section 3 | `runs.csv`, the lines with a `shift_ms` of 5 or 10 |

The list `BELT_ROWS`, near the top of `check_numbers.py`, states which set, which size and which robot make up a row of the table.

`python3 first-part-belt/belt_numbers.py` prints all of these numbers from the result files. The file `first-part-belt/belt_numbers.txt` contains what it printed.

**The second part.** All files are in `second-part-lift/results/`.

| In `RESULTS.md`, section 2 | Where it comes from |
|---|---|
| The table | `runs_lift.jsonl`: the lines of the main run, which have a `world` of 0. A number in the table is `success` out of `tries`, as the mean of the ten models of one setup (field `way`) and one training set. `tables_lift.md` has the same numbers with one decimal, in the column "Solved" |
| The losses in points 1 and 2 below the table | `tables_lift.md`, column "Loss against perfect, points". For the repeat: `tables_lift_repeat_compare.md` |
| The usual score (point 5) | `tables_lift.md`, column "The same, rows timed like the training set" |
| The repeat set against the main run | `tables_lift_repeat_compare.md` |
| The speeds of the hand and the cube | `speeds_lift.txt` |

`report_round3.py` in `second-part-lift/` generates these tables from the result lines. It needs numpy and no simulator.

## What the test does not show

`RESULTS.md` states this in section 4. Each part adds what is known about its own programs: `first-part-belt/README.md` under "Known flaws", and `second-part-lift/NOTES.md` under "What this test does not show".

## Licence

The programs and the result files in this folder are under the MIT licence: [`LICENSE`](LICENSE). Three places in `second-part-lift/sim_env.py` follow the code of robosuite, the simulator of the public benchmark, and one of the three also follows robomimic, the benchmark itself. Both projects are under the MIT licence as well. `LICENSE` names the places and contains the notices of both projects.

The second part uses a public benchmark. Its data file and its simulator are not in this folder, and they have licences of their own, which `second-part-lift/NOTES.md` names as their sources stated them.
