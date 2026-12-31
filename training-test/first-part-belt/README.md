# The first part: a block on a moving belt

This folder contains the programs and the results of the first part of the training test. Read [`RESULTS.md`](../RESULTS.md), one folder up, first: it describes the task, what was compared, the results, and what the test does not show. This file describes what each file here is, how to run the test again, what the columns of the result files mean, and which small flaws of the programs are known.

The test is a simulation. It uses no real recording and no device of any maker.

## What it needs

The programs need Python 3 and numpy, and nothing else: the model and its training are implemented in numpy (`policy.py`), and no machine-learning library is used. We produced the results with Python 3.13.5 and numpy 2.1.3, on an Apple M1 with 16 GB of memory. `belt_numbers.py` needs Python 3 only.

## The files

| File | What it is |
|---|---|
| `sim.py` | The task, on the simulator's single clock. It contains the scripted demonstrator, and the robot that runs a trained model. The robot's hand lands exactly where the model asks, or slightly beside it |
| `data.py` | Derives the recordings of the two devices from the simulator's ground truth, and the training sets from the recordings. This is where a timing error is introduced |
| `policy.py` | The model, which consists of two small neural networks, and its training |
| `run_experiment.py` | The test of timing: 3 belts × 2 setups × 21 training sets × 10 seeds, which gives 1260 models |
| `arms.py` | The tests of the other rules. There are ten, one for each group of rules, and the head of the program lists them |
| `how_many.py` | The test of the number of recordings: 3 belts × 2 setups × 5 training sets × 8 numbers of recordings × 5 seeds, which gives 1200 models |
| `checks.py`, `arms_checks.py` | Checks of the programs themselves. These checks say nothing about the result. They test training sets and robots against the simulator's ground truth, and the two files `checks.txt` state what was tested. The end of this file names the main things that have no such test |
| `spot_check.py`, `arms_spot.py` | Train a sample of the models again and compare every entry with the result files |
| `belt_numbers.py` | Computes, from the result files, the numbers that `RESULTS.md` gives for the first part, and prints them. `belt_numbers.txt` is its output |
| `results/` | The first run of the test of timing. `runs.csv` has one line for each of the 1260 models. `meta.json` contains the settings, the versions and the run time. It has no entry `world`, which the program writes today, because the file dates from before that entry was added. `demo_stats.json` gives the speeds that occur in the demonstrations. `checks.txt` and `spot_check.txt` are the output of the two check programs |
| `results_world1/` | The second run of the test of timing: `runs.csv`, `meta.json`, `demo_stats.json` |
| `results_arms/` | The first run of the other tests. For each of the ten, `<name>.csv` contains the results, and `<name>.meta.json` the settings and the run time. `checks.txt` and `spot_check.txt` are the output of the two check programs |
| `results_arms_world1/` | The second run of the other tests: the same twenty files |
| `results_how_many/`, `results_how_many_world1/` | The first and the second run of the test of the number of recordings. `runs.csv` has one line for each of the 1200 models, and `meta.json` contains the settings, the versions and the run time. The first folder has three further files: `longer_training.csv` and `longer_training.meta.json` cover the sets of 20 and of 2000 recordings, except those with perfect timing (`aligned`), with four times as much training, and `spot_check.txt` is the output of `how_many.py check` |

We ran the whole test twice. For the second run, the demonstrations, the recordings, the starting states of the trials, the faults that are drawn at random (the random timing errors, the lost rows and so on) and the initial weights of each model were all drawn again. One thing was not drawn again: the random deviations with which the second robot lands beside its target position are the same in both runs. In `RESULTS.md`, the numbers in brackets are from the second run. The programs call the first run world 0 and the second world 1.

## See the numbers

    python3 belt_numbers.py

This prints every number that `RESULTS.md` gives for the first part, and in addition the smaller errors, both robots, and the forms of a rule that the table there leaves out. The program reads the result files and writes nothing. In its output, a setup is called a way. A label that begins with the name of a rule, such as `U3` or `F5`, belongs to the rows of that rule in the table.

One folder up, `check_numbers.py` compares the numbers in the texts with the result files.

## Run it again

    python3 checks.py                # a few seconds
    python3 run_experiment.py 6      # the first run of the test of timing, with 6 processes
    python3 spot_check.py            # trains every 30th model of the first run once more
    TIMING_WORLD=1 TIMING_OUT=$PWD/results_world1 python3 run_experiment.py 6      # the second run

    python3 arms_checks.py           # a few seconds
    python3 arms.py 6                # the first run of the other tests
    python3 arms.py 6 holes gap      # or single tests, by their names
    python3 arms_spot.py 20 6        # trains every 20th model of every test once more
    TIMING_WORLD=1 python3 arms.py 6 # the second run; it writes to results_arms_world1/

    python3 how_many.py 6            # the first run of the test of the number of recordings
    python3 how_many.py longer 6     # 20 and 2000 recordings, with four times as much training
    python3 how_many.py check        # trains every 21st model of the first run once more
    TIMING_WORLD=1 python3 how_many.py 6      # the second run; it writes to results_how_many_world1/

**A run overwrites the files of its result folder.** To keep the files that are here, copy the folder first and run the programs in the copy.

When we produced the results, the two runs of the test of timing took 1219 and 1413 seconds with 6 processes. The ten other tests together took 3068 seconds in the first run and 1777 seconds in the second. The two runs of the test of the number of recordings took 1051 and 962 seconds, with 3 processes and with other programs running at the same time. These times are in the `meta.json` files.

Every random choice is fixed by a seed in the programs. On the machine that produced the results, a model that is trained again gives the same entries, to the four decimal places of the files. `spot_check.py` trained 42 of the 1260 models of the first run again and `arms_spot.py` 203 models of the other tests, and no entry differed (`results/spot_check.txt`, `results_arms/spot_check.txt`). All 1200 models of the first run of `how_many.py` were trained twice, with two earlier versions of the program, and `how_many.py check` trained 57 of them again with the version that is here (`results_how_many/spot_check.txt`). Here too, no entry differed.

When we put this folder together, we trained further models again from a copy of it, on the same machine: 9 models of the test of timing, 46 of the other tests, and the 120 models behind the two rows on U8 of the table (for the third flaw below). Again no entry differed, and the output of the two check programs matched the two files `checks.txt` to the last character. On another machine, or with another version of numpy, the last digits may differ. This was not tested.

## The lines of `runs.csv`

Each line describes one trained model.

| Column | Meaning |
|---|---|
| `speed` | The nominal belt speed, in m/s: 0.2, 0.5 or 1.0. Each session has its own speed, up to 20% slower or faster |
| `wiring` | The setup, as described in `RESULTS.md`. 1: the image gives the position of the block, and the hand device gives the position of the hand, the state of the gripper and the command. 2: the image gives the block, the hand and the gripper, and the hand device gives only the command |
| `kind`, `shift_ms` | The timing error of the training set, and its size in ms. `aligned`: none. `fixed`: the same in every session, and the rows of the hand device are newer than the image. `fixed_neg`: the same in every session, and the rows are older. `random`: a different error in each session, anywhere between −size and +size, which the reader does not know. `corrected`: what remains when such an error is known to within 1 ms and removed, which is an error between −1 and +1 ms, different in each session |
| `seed` | 0 to 9. It determines the initial weights of the model and the order in which the training steps are shown. For `random` and `corrected` it also determines the errors of the sessions |
| `train_steps` | The number of training steps. A step is one image together with what the hand did next |
| `success_pct` | Exact robot. The success rate: in how many of 100 trials the block was lifted, which means to a height of 10 cm within 3 seconds. Each model has 500 trials |
| `held_pct` | Exact robot. The percentage of trials in which the gripper held the block at some instant |
| `never_closed_pct` | Exact robot. The percentage of trials in which the fingers never met |
| `grasp_x_mean_mm`, `grasp_x_sd_mm` | Exact robot. The position of the hand along the belt when the fingers first met, measured from the centre of the block: the mean and the standard deviation over the trials |
| `grasp_z_mean_mm`, `grasp_z_sd_mm` | The same in height |
| `held_true_rmse_mm`, `held_true_cmd_err_pct` | On the 50 sessions that were held out of training, with perfect timing: the error of the predicted movement of the hand relative to the recorded one (the root-mean-square distance, in mm for each step), and the percentage of steps in which the gripper command is wrong |
| `held_same_rmse_mm`, `held_same_cmd_err_pct` | The same on the 50 held-out sessions, built with the same kind of timing error as the training set. This is the score that a team sees if it has only the faulty recordings. `RESULTS.md` calls it the usual score |
| `stalled_pct` | Exact robot. The percentage of trials in which the fingers never met and the hand moved by less than 2 mm relative to the block during the last half second |
| `success_n01_pct`, `held_n01_pct`, `never_closed_n01_pct`, `stalled_n01_pct` | The same four values on a robot whose hand lands, at every step, 0.1 mm beside the position that the model asks for (one standard deviation, along the belt and in height). The 500 trials are run three times, each time with different random deviations, and the value covers all 1500 |
| `success_n03_pct`, `held_n03_pct`, `never_closed_n03_pct`, `stalled_n03_pct` | The same on a robot whose hand misses that position by a random amount at every step (standard deviation 0.3 mm). This is the second robot of `RESULTS.md` |
| `seconds` | The time that the training and the trials of this model took |

The two files `runs.csv` of the test of the number of recordings have fewer columns. `speed`, `wiring`, `kind`, `shift_ms`, `seed`, `train_steps` and `success_pct` have the same meaning as above, and `recordings` is the number of recordings in the training set. Models with the same belt, the same number of recordings and the same seed received the same recordings and started from the same initial weights. A set of 2000 recordings contains all that were made for that belt, so the five models there differ only in their initial weights and in the order of the training steps, and, for the kinds `random` and `corrected`, in the timing errors that were drawn.

**The sign of a timing error.** An error `delta` means that an image taken at the time t is paired with what the hand device recorded at t + delta. With `fixed`, delta is above zero and the rows of the hand device are newer than the image. With `fixed_neg`, it is below zero and they are older.

## The other tests

Each of the ten tests uses the same demonstrations, the same model and the same seeds as the test of timing, and changes one thing. `arms.py` calls such a test an arm. The column `cond` states how the training set was built, and `size` states how large the fault is.

| File | Rules | The sets (`cond`), and what `size` means |
|---|---|---|
| `base` | | `aligned`: perfect recordings. These are once more the models of the set `aligned` of the test of timing |
| `holes` | F5 | Rows of one stream are lost: of the hand device (`hand_…`) or of the camera (`cam_…`). The reader pairs the streams by counting rows (`…_count`), or by counter and time (`…_seq`). Size: lost rows in 10 000, which is 10, 100 or 500 |
| `incomplete` | F5 | A longer missing interval: in some training sessions the hand device is silent for 0.3 seconds. Either nothing states this, and the reader takes the latest row (`unmarked_hold`) or interpolates linearly (`unmarked_interp`); or the interval is marked, and the reader leaves out the interval (`left_out_stretch`) or the whole session (`left_out_sessions`). Size: such sessions in 100, which is 5, 20 or 50 |
| `gap` | U5, U7 | Half of the sessions are timed to within 1 ms, a quarter to within 20 ms and a quarter to within 50 ms. All are used alike (`all`), only those within 20 ms or within 1 ms are used (`bar20`, `bar1`), or all are used and the model is given the gap of each (`feed`). `clean` is the same number of sessions, all with exact timing. Size: the number of sessions that the team has, 40 or 200 |
| `future` | U6 | Among the inputs of the model, the reading of the hand is newer than the image (`hand_ahead`) or older (`hand_behind`). Size: by how many ms, which is 5, 10, 20 or 33, where 33 stands for one image period of 33.33 ms. The column `robot_hand_delay_ms` states the age of the readings of its own hand that the robot gives the model. First setup only |
| `delay` | U8 | The robot receives its images late: the column `robot_delay_ms` states by how much (0, 20, 50 or 100 ms). The model was trained on the times as recorded (`as_recorded`), or with a delay added to the training set (`delay_added_whole`; size: that delay in ms). `delay_added` is an earlier form of that set, which lacks the first `size` ms of every session. The table in `RESULTS.md` does not use it |
| `split` | U11, D7 | A team has a number of sessions and keeps a fifth of them, or of their rows, for its own test. The split is by session (`by_session`), by row (`by_row`), or by session with half of the test sessions copied into the training set (`by_session_copies`; of the 5 test sessions of a team with 25, these are 2). Size: the number of sessions that the team has, which is 10, 25, 50 or 200. First setup only |
| `split_own` | U11, D7 | The same, with sessions that each have a characteristic of their own: the camera is placed up to 5 mm differently in every one. First setup only |
| `blend` | F3, F4 | A stand-in for a real test of these two rules. Every image is the mean of itself and the one before. The model is trained on blended images or on plain ones (`trained_blended`, `trained_plain`), and it runs on a robot that sees plain images or blended ones. A `robot_delay_ms` of 16.67 marks the robot that sees blended images |
| `calib` | F6 | A stand-in for a real test of this rule. In training, the camera reports the block beside its true position: along the belt (`x_…`) or in height (`z_…`), to one side, to the other, or by a different amount in each session (`…_plus`, `…_minus`, `…_random`). Size: by how many mm. First setup only |

Each line of such a file describes one trained model on one robot, and a model that ran on several robots has several lines. The ten files of a run therefore have 4830 lines, for 4050 models.

The columns `speed`, `wiring`, `seed`, `train_steps`, `seconds`, and the columns of the two robots, have the same meaning as in `runs.csv`. The following columns are new:

| Column | Meaning |
|---|---|
| `arm`, `cond`, `size` | The test, the set and the size, as in the table above |
| `robot_delay_ms` | How late the robot receives its images |
| `robot_hand_delay_ms` | The age of the readings of its own hand that the robot gives the model. In the first run, eight of the ten files have no such column, because they were written before it was added. The value is 0 for all their lines |
| `train_sessions` | The number of sessions in the training set |
| `train_rmse_mm`, `test_rmse_mm`, `test_clean_rmse_mm` | In `split` and `split_own`: the error of the predicted movement on the model's training steps, on the team's own test set, and on that test set without the copied sessions |
| `unseen_rmse_mm` | The error of the predicted movement on the 50 sessions that no model has seen, built from perfect recordings. In `split_own`, these sessions also have their own offsets of the camera. `blend` and `delay` do not fill this column |
| `held_same_rmse_mm` | The same on those 50 sessions, built with the same fault as the training set. Only `holes`, `calib` and `future` fill this column |
| `train_cmd_err_pct`, `test_cmd_err_pct`, `test_clean_cmd_err_pct`, `unseen_cmd_err_pct` | In `split` and `split_own`: the percentage of steps in which the gripper command is wrong, on the same four sets |

**Before two models with the same seed are compared.** One random-number generator serves the whole training of a model. It supplies, in this order, the initial weights of the first network (the one for the movement of the hand), the choice of the training steps that this network is shown, the initial weights of the second network (the one for the gripper command), and the choice of its steps. Two models with the same seed therefore start their first network from the same weights if they have the same number of inputs. Everything that follows is certain to be the same only if their training sets also have the same number of steps. In the test of timing, and in `base`, `blend`, `calib` and `future`, all sets of one belt have the same number of steps. In `delay`, `gap`, `holes`, `incomplete`, `split` and `split_own` they do not. The set `feed` of `gap` has one input more than all other sets.

## Known flaws

The programs have four known flaws. We left them as they are, because correcting them would change the numbers and all runs would have to be repeated.

The first three have to do with the following periods. The simulator advances in steps of a third of a millisecond. The camera takes an image every 33.33 ms, and a robot that runs a model makes one decision for each image. The hand device writes a row every 5 ms.

1. **In the demonstrations, the fingers of the gripper need 60.33 ms to close, not 60 ms.** The simulator adds 1/180 of the travel at each of its steps. After 180 steps the sum is just below 1, so the gripper is closed one step later. A robot that runs a model closes its fingers in exactly 60 ms.

2. **In some training steps, the gripper command is read from one row too early.** The instant of a training step can fall exactly on a row of the hand device. In about half of these steps the program takes the row before it, which is 5 ms older, because it obtains the number of the row by rounding down a quotient that comes out just below a whole number. With perfect timing, this affects 247, 220 and 165 training steps on the three belts in the first run, out of about 6200 for each belt, and 163, 162 and 209 in the second. The command itself differs in 1, 0 and 1 of them in the first run, and in 0, 0 and 3 in the second.

3. **A robot with late images is shown an incorrect past state at single moments of a trial.** The robot computes a past state by linear interpolation between the states at two of its decisions. This is correct as long as the movements are uniform. For the block it is incorrect in two cases.

   *A block is caught.* Until the fingers meet, the block moves with the belt, and after that it moves with the hand. With a delay of 20 or 50 ms, the past position of the block is then wrong by up to a tenth of the distance that the hand covers between the two decisions, measured relative to the belt.

   *A held block is let go.* The simulator puts it back on the belt at once, whereas the robot is shown it at a height in between: with a delay of 50 ms, at half of the height from which it was let go.

   In both cases the robot receives the wrong image at two consecutive decisions, first as its newest image and then as the one before it. With a delay of 100 ms nothing is wrong, because this is exactly three decisions back.

   We measured both cases for the two rows on U8 in the table of `RESULTS.md`. Their 120 models of the first run were trained again with a copy of `sim.py` that also records these cases; the copy is not in this folder.

   - *Caught.* Over both robots, the position of the block was wrong by at most 1.17 mm along the belt and 1.06 mm in height for the models trained on the times as recorded, and by at most 0.61 mm and 0.63 mm for the models trained with the delay added. The tolerance of a grasp is 10 mm.
   - *Let go.* Once a lift has counted, the result of a trial is fixed. Before that, on the exact robot, the models trained on the times as recorded let a block go in 12%, 0.5% and 0% of trials in the first setup and in 9%, 9% and 4% in the second (slow, middle and fast belt), from a height of up to 100 mm. This case cannot have changed a cell of that row by more than these shares. The models trained with the delay added did so in less than 1% of trials in every cell, from a height of at most 0.3 mm.

   In the second setup, the state of the gripper also comes from the old image. Where the gripper reaches one of its two end positions between two decisions, the state shown is wrong by up to 0.056 of its travel.

4. **In the test of the longer missing interval (F5), one or two training steps beside such an interval can be absent.** This applies to the sets in which the interval is marked and left out (`left_out_stretch`). A step that falls exactly on the last row before an interval needs that row only. The program asks for the next row as well, which is lost, and therefore leaves the step out. In the row of the table in `RESULTS.md`, 28 of the 60 training sets of the first run lack one or two of their about 5800 steps, as do 14 of the 60 sets of the second run.

## What was checked, and what was not

- `checks.py` and `arms_checks.py` test training sets and robots against the simulator's ground truth: 11 and 28 lines, all `PASS`. `arms_checks.py` examines the fast belt of the first run only. Among other things, the two programs have no test for the robot that lands beside its target position, for the camera offsets of `split_own`, for the sets `bar20`, `bar1` and `feed` of `gap`, or for the split of 25 sessions. `how_many.py` has no check program of its own. It builds its training sets with `data.build`, the function that `checks.py` tests.
- `spot_check.py` and `arms_spot.py` trained 245 models again. Every entry was the same.
- `check_numbers.py`, one folder up, compares the tables of `RESULTS.md` and the numbers in the standard with the result files.
- Not checked: another machine, and other versions of Python and numpy.
