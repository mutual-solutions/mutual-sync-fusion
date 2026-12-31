# Results of the training test

This document contains the results of the test that [the standard](../sync-fusion-standard-v0.1.md) and [`details/training.md`](../details/training.md) report in short form. It is for readers who want to check our numbers or to run such a test themselves. Labels such as U3, F5 or L1 denote rules of the standard ([the labels](../details/words.md#the-labels-of-the-rules)).

The test examines three questions: whether a model learns worse from recordings that break a rule of the standard, whether the loss is gone when the rule is applied, and whether fewer recordings are then enough. It has two parts, each with its own task:

1. **A block on a moving belt.** A belt carries a block past at about 0.2, 0.5 or 1 m/s. A robot hand has to descend onto the block while following it, close its gripper around it, and lift it. We built this task ourselves.
2. **A cube on a table.** A robot arm has to reach for a cube, grasp it and lift it. The cube lies still until the arm takes it. This task is called *Lift*. It comes from the public benchmark robomimic, so it was designed by others.

Both parts are simulations. They contain no real recording and no device of any maker.

## Words used here

| Word | Meaning in this document |
|---|---|
| **Demonstration** | One correct performance of the task by a program or a person. It is an example from which a model learns |
| **Session** | One recording from start to stop. In this test, one demonstration is one session |
| **Perfect recordings** | Recordings without any fault: the clocks of the devices agree, and no row is missing. Only a simulator can give such recordings, because it knows the true time of everything |
| **Fault** | One thing that is wrong with the recordings and that we introduced on purpose, for example clocks that are apart, rows that are lost, or a device that is silent for a time |
| **Model** | One or more small neural networks that learn to copy the demonstrations. This kind of training is called behaviour cloning |
| **Trial** | One attempt of a trained model to perform the task by itself. The tables state how many of 100 trials succeed, so their numbers can be read as success rates in percent |

## 1. A block on a moving belt

**The task.** A belt carries a block along, and a simulated robot hand picks it up. The hand starts at rest above the belt. It has to descend onto the block while following it, close its gripper, and lift the block 10 cm. The gripper needs 0.06 s to close, and it holds the block only if the centre of the block is then within 1 cm of its own centre. Timing therefore matters here: at 1 m/s the block moves 2 cm in 20 ms. The belt runs at about 0.2, 0.5 or 1 m/s, and each demonstration has its own speed, up to a fifth slower or faster. The simulator is our own, written in Python with numpy.

**The demonstrations.** A program that knows the correct movement performs the task 250 times at each of the three speeds. Of these demonstrations, 200 are for training, and 50 are held out so that a model can be scored on examples that it has never seen. A demonstration lasts about a second. Two simulated devices record it: a camera with 30 images per second, and a device on the hand with 200 rows per second.

**What is compared.** The task, the kind of model and the way of training are always the same. Except for the rules U6 and U8, which are described below, only the recordings differ:

- *Perfect recordings.*
- *Recordings with a fault.* One fault is introduced on purpose, as a recorder or a reader without the rule would have left it. For example, the clocks of the two devices are 20 ms apart, and this was not noticed.
- *Recordings with the same fault and with the rule of the standard applied.* The fault has occurred again, but the file states it and the reader acts on it. For example, the reader removes the 20 ms.

Two rules concern the use of the recordings and not the recordings themselves. In the rows on U6 and U8 the recordings are sound. What differs there is which readings are paired for the training, and what the robot gives the model.

**The training.** For each belt speed and each kind of recording, a model is trained ten times, each time from a different random initialisation. The model is a pair of small neural networks: one gives the movement of the hand, and the other determines when to close the gripper. Each has two hidden layers with 64 units. Each trained model then performs 500 trials on a simulated robot whose hand lands exactly where the model asks. The whole test was run twice. For the second run, the demonstrations, the faults, the trials and the random initialisations of the models were drawn again.

**Two setups.** To learn the task, a model has to be given the position of the block, the position of the hand, and what the hand did next (the command). In a recording, these come from two devices. Which device gives which of them determines how a timing error does its harm, so the comparison was made twice, once for each setup:

- *First setup.* The camera gives the position of the block. The hand device gives the position of the hand, how far the gripper is closed, and the command. If the two clocks are apart, a training row shows the block at one instant and the hand at another.
- *Second setup.* The camera gives the position of the block, the position of the hand, and how far the gripper is closed. The hand device gives only the command. If the two clocks are apart, block and hand still belong together, but the command belongs to a different instant from the image.

In the table, a row is one kind of recording, and a column is one of the two setups.

### Results of the first part

Each cell gives the success rate in percent, that is, in how many of 100 trials the block was lifted, on the slow, the middle and the fast belt. The numbers in brackets are from the second run. Perfect recordings give 100 / 99 / 98 (100 / 100 / 99) in both setups. The tests of F6 and U6 were run in the first setup only.

| The fault that was introduced, and what was done about it | First setup | Second setup |
|---|---|---|
| **One timeline (U3).** The clock of the hand device is offset from that of the camera | | |
| Without the rule: by 20 ms, the same in every session. Every image is paired with rows of the hand device that are 20 ms newer than the image | 91 / 53 / 0 (98 / 50 / 1) | 92 / 73 / 78 (99 / 85 / 68) |
| Without the rule: the same in the other direction. The rows are 20 ms older than the image | 94 / 34 / 0 (80 / 47 / 2) | 46 / 44 / 40 (53 / 32 / 46) |
| Without the rule: by a different, unknown amount in each session, up to 20 ms in either direction | 100 / 94 / 77 (100 / 97 / 67) | 99 / 98 / 97 (100 / 100 / 98) |
| With the rule applied: the error is known to within 1 ms and removed | 100 / 99 / 98 (100 / 100 / 99) | 100 / 99 / 98 (100 / 100 / 99) |
| **Lost rows can be detected (F5).** The hand device loses 1 row in 100 | | |
| Without the rule: the reader pairs the two streams by counting rows | 100 / 98 / 46 (100 / 100 / 59) | 100 / 91 / 80 (100 / 93 / 64) |
| With the rule applied: the reader pairs them by counter and time | 100 / 99 / 98 (100 / 100 / 99) | 100 / 99 / 98 (100 / 100 / 99) |
| **Lost rows can be detected (F5), a longer missing interval.** In 20 of 100 sessions the hand device is silent for 0.3 s | | |
| Without the rule: nothing states this, and the reader takes the latest row there is | 81 / 37 / 13 (84 / 33 / 16) | 55 / 53 / 39 (60 / 69 / 29) |
| Without the rule: nothing states this, and the reader interpolates linearly across the missing interval | 98 / 96 / 95 (95 / 93 / 90) | 99 / 93 / 93 (98 / 96 / 90) |
| With the rule applied: the missing interval is marked and left out | 100 / 99 / 98 (100 / 100 / 99) | 100 / 99 / 98 (100 / 100 / 100) |
| **Use the gap (U5).** Half of the sessions are timed to within 1 ms, a quarter to within 20 ms, and a quarter to within 50 ms | | |
| Without the rule: all sessions are used alike | 99 / 82 / 69 (99 / 89 / 58) | 100 / 97 / 97 (100 / 96 / 96) |
| With the rule applied, as a filter: only the sessions with a gap of 1 ms are used | 99 / 99 / 98 (99 / 99 / 99) | 99 / 99 / 98 (99 / 99 / 99) |
| With the rule applied, as an input: all sessions are used, and the model is given the gap of each | 100 / 99 / 94 (100 / 100 / 96) | 100 / 97 / 95 (100 / 99 / 97) |
| **The calibration is included (F6).** In the training recordings, the camera reports the block beside its true position | | |
| Without the rule: 10 mm along the belt, to one side, the same in every session | 91 / 82 / 52 (99 / 58 / 47) | not run |
| Without the rule: 10 mm along the belt, to the other side, the same in every session | 42 / 60 / 49 (39 / 53 / 43) | not run |
| Without the rule: a different amount in each session, up to 10 mm in either direction | 96 / 95 / 93 (97 / 96 / 89) | not run |
| With the rule applied: the calibration is correct. These are the perfect recordings | 100 / 99 / 98 (100 / 100 / 99) | not run |
| **Nothing from the future (U6).** Among the inputs of the model, the reading of the hand is from 20 ms after the image, and therefore from after the start of the command | | |
| Without the rule | 25 / 7 / 9 (26 / 5 / 1) | not run |
| With the rule applied: the reader takes a reading of the hand that is 20 ms older than the image, and the robot gives the model readings of the same age | 100 / 100 / 100 (100 / 100 / 100) | not run |
| With the rule applied in training only: the robot gives the model the present reading of its hand | 96 / 27 / 1 (87 / 43 / 3) | not run |
| **Add the delays of the robot (U8).** The robot receives its images 50 ms late | | |
| Without the rule: trained on the times as recorded | 83 / 4 / 0 (94 / 10 / 0) | 79 / 62 / 37 (89 / 60 / 45) |
| With the rule applied: trained with the delay added | 100 / 99 / 99 (100 / 100 / 98) | 100 / 100 / 100 (100 / 100 / 100) |

### What the first part shows

1. **In the first setup, a distance determines the outcome.** The timing error places hand and block at different instants, so its effect is the distance that the block moves in that time. This is the rule of thumb of U2. The gripper of this test tolerates 10 mm. In 20 ms the fast belt moves 20 mm, and almost no trial succeeds. The slow belt moves 4 mm, and most trials still succeed. The models did grasp that far beside the block: about 4, 10 and 20 mm on the three belts, to one side or the other depending on the direction of the error.
2. **In the second setup, the direction determines the outcome.** Hand and block come from one image, and the speed of the belt matters far less. What matters is whether the command is older or newer than the image. Where the rows of the hand device are older than the image, the image already shows a part of what the command did, which is the look into the future that U6 addresses. With 20 ms of it, about half of the trials or fewer succeeded, on the slow belt as on the fast one. Even 5 ms of it, the smallest error that was tested, gave 95 / 88 / 96 (100 / 97 / 96). The rows on U6 show the same for the first setup: there only the reading of the hand is from after the start of the command, and most of the success is lost. In the second setup, an error of up to 20 ms that differed from session to session cost at most 2 percentage points, and the mixed gaps of the rows on U5 cost at most 4.
3. **With the rule applied, the loss is gone to within one percentage point, in all cases but one.** This holds in both setups. The fault has still occurred, but the file states it and the reader can act on it. The exception is the gap as an input: with all sessions used and the gap given to the model, a loss of up to 5 percentage points remained on the fast belt. As a filter, the gap left no such loss. In addition, the rule of U6 has to be applied on both sides, in training and on the robot. A model that was trained on older readings, and then received present readings from its robot, failed in most of its trials on the two faster belts.
4. **The usual score did not show the harm of a constant error.** A team usually scores a model by its error on recordings that were held out of training. In the first setup, this score stayed as good as with perfect recordings. On the fast belt it was even slightly better, 1.0 against 1.1 mm per step, while the model lifted almost no block. In the second setup, it pointed to the wrong conclusion: on the same belt it fell to 0.5 mm in the direction that did the most harm, and it rose to 1.6 mm in the other direction. Only the trials showed the harm. For this reason, [`HOW-TO-TEST.md`](HOW-TO-TEST.md) asks for a score by success.
5. **A split by row, and copies, make the score too optimistic** (U11, D7). This was run in the first setup only. They did not make the model worse, but they made a team's own test error too small. For a team with 10 sessions and a split by row, the error on its own test rows was 27% below the error on sessions that the model had never seen (29% in the second run). Where copies of test sessions were in the training set, it was 36% below (34%). With a split by session it was 3% below (11%). For a team with 200 sessions, all three lay within 5% of that error.
6. **With an incorrect calibration, the model learned to grip beside the block.** This is a stand-in, because the simulation has no camera and no lens: in the training recordings, the position that the camera reports for the block was shifted by 10 mm. A camera that is turned by 1 degree against its calibration does this to an object 60 cm away. The robot's own camera was correct in every trial. The models closed the gripper 9 to 11 mm beside the block, and the gripper tolerates 10 mm. An error of up to 10 mm that differed from session to session cost about 5 percentage points on average. A constant error of 5 mm along the belt cost at most 4 percentage points on any belt. In height the same 5 mm did more harm: the success rate was 34% to 98%, depending on the belt and on the side. The usual score did not show any of this. With the 10 mm error it was as good as with perfect recordings. We have not measured how large the calibration errors of real devices are.

Every model also performed the trials on a second robot, whose hand misses the position that the model asks for by a random amount at every step (standard deviation 0.3 mm). Its numbers are stored with the programs. Single cells differ from those of the table by up to 12 percentage points. With the rule applied, three rows remain further from perfect recordings on that robot: the filter of U5 by 1 percentage point, the gap as an input by up to 6, and the row on U8 by up to 5 in the first setup.

### How many recordings are needed

The tests above train a model on at most 200 recordings. This one examines two further questions: whether more recordings compensate for incorrect timing, and whether fewer recordings are enough when the timing is correct. For this, the test of timing was run again with 10 to 2,000 recordings. The task, the model and the 500 trials are the same, and every model receives the same amount of training. The timing error has one size, 20 ms. For each belt, each kind of recording and each number of recordings, five models were trained. The whole test was run twice, and for the second run everything was drawn again.

The numbers are again success rates in percent, here as the mean over the three belts. The numbers in brackets are from the second run.

First setup:

| Recordings used for training | 10 | 20 | 50 | 100 | 200 | 500 | 1,000 | 2,000 |
|---|---|---|---|---|---|---|---|---|
| Perfect recordings | 74 (89) | 93 (93) | 97 (96) | 99 (99) | 99 (99) | 100 (99) | 99 (100) | 99 (99) |
| Without the rule: the rows of the hand device are 20 ms newer than the image, the same in every recording | 30 (25) | 32 (43) | 43 (46) | 46 (47) | 49 (51) | 50 (47) | 49 (49) | 44 (51) |
| Without the rule: they are 20 ms older, the same in every recording | 32 (28) | 39 (45) | 34 (47) | 39 (49) | 48 (47) | 41 (47) | 39 (49) | 45 (47) |
| Without the rule: by a different amount in each recording, up to 20 ms in either direction | 58 (67) | 77 (75) | 79 (83) | 83 (86) | 88 (88) | 87 (87) | 89 (90) | 88 (91) |
| With the rule applied (U3): the error is known to within 1 ms and removed | 74 (90) | 93 (94) | 97 (97) | 98 (99) | 99 (99) | 100 (99) | 99 (99) | 99 (99) |

Second setup:

| Recordings used for training | 10 | 20 | 50 | 100 | 200 | 500 | 1,000 | 2,000 |
|---|---|---|---|---|---|---|---|---|
| Perfect recordings | 75 (89) | 93 (93) | 97 (96) | 99 (99) | 99 (99) | 100 (99) | 99 (100) | 99 (99) |
| Without the rule: the rows of the hand device are 20 ms newer than the image, the same in every recording | 57 (74) | 50 (70) | 72 (77) | 75 (82) | 81 (74) | 81 (81) | 79 (89) | 88 (83) |
| Without the rule: they are 20 ms older, the same in every recording | 25 (37) | 32 (42) | 33 (49) | 39 (43) | 39 (47) | 36 (48) | 38 (50) | 37 (43) |
| Without the rule: by a different amount in each recording, up to 20 ms in either direction | 48 (56) | 74 (70) | 91 (95) | 96 (96) | 98 (98) | 100 (99) | 99 (99) | 99 (100) |
| With the rule applied (U3): the error is known to within 1 ms and removed | 74 (89) | 93 (93) | 97 (97) | 99 (99) | 99 (99) | 100 (99) | 99 (100) | 99 (99) |

What this shows:

1. **More recordings did not compensate for an error that is the same in all of them.** In the first setup, 2,000 recordings with clocks that were 20 ms apart gave 44 (51) and 45 (47). With the rule applied, 20 recordings gave 93 (94). In the second setup, the corresponding numbers were 88 (83) and 37 (43), against 93 (93). Every recording teaches the same incorrect timing, and so do 2,000 of them.
2. **They compensated for a part of an error that differs from recording to recording.** In the first setup, 2,000 such recordings gave 88 (91), which is still less than what 20 recordings gave with the rule applied. In the second setup, 98 (98) was reached with 200 recordings, so there more recordings did compensate for the error.
3. **With the rule applied, a model needed no more recordings than with perfect ones.** At every number of recordings, the two rows lie within 0.9 percentage points of each other.
4. **The speed of the belt was decisive here too.** On the slow belt, 2,000 recordings compensated for most of the fault in the first setup: they gave 99 (98) and 90 (97). On the fast belt they gave 1 (0) and 9 (0). With the longer training that is described below, they gave 92 and 62 on the slow belt and 0 on the fast one.

**The amount of training.** Every model above received the same amount of training, 4,000 steps of 128 rows each. For 20 recordings this is much, and for 2,000 it is little. These two sets were therefore trained once more with four times as many steps, in the first run only:

| Four times as much training | First setup, 20 recordings | First setup, 2,000 | Second setup, 20 recordings | Second setup, 2,000 |
|---|---|---|---|---|
| Without the rule: the rows of the hand device are 20 ms newer than the image, the same in every recording | 30 | 48 | 47 | 82 |
| Without the rule: they are 20 ms older, the same in every recording | 31 | 36 | 20 | 21 |
| Without the rule: by a different amount in each recording, up to 20 ms in either direction | 59 | 87 | 44 | 99 |
| With the rule applied (U3): the error is known to within 1 ms and removed | 69 | 100 | 70 | 100 |

With 20 recordings the longer training did harm: with the rule applied, the success rate fell from 93% to 69%. The likely reason is that the model was shown the same few recordings too often and memorised them. With 2,000 recordings and the rule applied, it changed almost nothing (99% and 100%).

What 20 recordings achieve therefore depends on the amount of training, and so does the comparison with 2,000 recordings:

- Against 2,000 recordings whose clocks were 20 ms apart, the 20 recordings with the rule applied stayed ahead in the first setup: 93% against 44% and 45% with the usual training, and 69% against 48% and 36% with the longer training.
- Against 2,000 recordings with a different error in each, they were ahead with the usual training (93% against 88%) and behind with the longer training (69% against 87%).
- In the second setup, one of the two directions of the 20 ms error also passed them with the longer training (70% against 82%).

One result did not depend on it. In the first setup, the mean success rate of the models that learned from recordings whose clocks were 20 ms apart stayed at or below 51%. This holds for every number of recordings in both runs, and for the longer training, which was done in the first run with 20 and with 2,000 recordings.

**Limits of these numbers.** The numbers 20 and 2,000 belong to this task and to this model. The task is a simple one, and one program made all its demonstrations, so a few of them are enough. A real task needs many more. Whether the comparison gives the same result there has not been tested. The single numbers of the rows with a constant error are rough, because their five models can lie far apart on one belt.

## 2. The same question on a public benchmark

We designed the task of the first part ourselves, with a block that moves, because an error in time then becomes an error in position. The test of timing was therefore run again on a task that others designed: *Lift*, from the public benchmark robomimic (Mandlekar and others: *What Matters in Learning from Offline Human Demonstrations for Robot Manipulation*, 2021, [arXiv 2108.03298](https://arxiv.org/abs/2108.03298)). A simulated robot arm lifts a cube from a table. The data are 200 demonstrations, which one person gave by teleoperating the arm. One demonstration is one session, with one row every 50 ms. A row contains what a model sees at that instant (the position and orientation of the hand, how far the fingers are open, the position and orientation of the cube, and its position relative to the gripper) and the command that the person gave. At the start of every demonstration the cube drops 12 mm and settles within 0.2 s. After that it lies still until the hand reaches it. The hand is slow: in half of the steps it moves at less than 0.13 m/s, and in nine of ten at less than 0.23 m/s.

To shift a reading by less than one row, every demonstration was replayed in the benchmark's simulator, which gives each reading every 2 ms. The inputs of the model were then shifted against the commands, in the two setups of the first part. In the first setup, only the readings of the cube are shifted: its position, its orientation, and its position as seen from the gripper. This represents a camera on the gripper whose clock is offset from that of the robot. In the second setup, all inputs of the model are shifted. This represents a recorder that stamps its commands with one clock and its readings with another. A small model was trained ten times on each set, and each trained model performed 50 trials in the simulator. With perfect timing, the success rate is 95%. The table gives the success rates in percent, for the first setup and, after the stroke, for the second.

| The timing error in the training set | 20 ms | 50 ms | 100 ms |
|---|---|---|---|
| The same in every demonstration. The shifted readings are older than the command | 96 / 96 | 93 / 98 | 67 / 97 |
| The same in every demonstration. The shifted readings are from after the command | 95 / 91 | 81 / 74 | 4 / 36 |
| A different, unknown amount in each demonstration, up to this size in either direction | 95 / 94 | 95 / 94 | 95 / 93 |
| The same, but known to within 1 ms and removed | 96 / 95 | 96 / 95 | 95 / 96 |

### What the second part shows

1. **Here too, the direction determines the outcome.** A constant error did the most harm where the readings are from after the command. The model is then shown a part of what the command did, which is the look into the future that U6 addresses. With 100 ms of it, the success rate was 4% and 36% in the two setups, and with 50 ms it was 81% and 74%. At 20 ms, the same direction still did harm in the second setup: it cost 3.8 percentage points in the main run, which is more than chance gives in a test of this size. The repeat that is described below gave 2.8, which by itself could be chance. Readings that are older than the command cost less here, or nothing: where all readings are older, the success rate is still 97% at 100 ms. This is a result of this task and not a general rule. On the belt of the first part, an image that was 20 ms older than the command did reduce the success rate. If commands and readings are stamped by two clocks with a constant offset between them, a reader who pairs them by their stamps builds one of these two kinds of set. The sign of the offset determines which, and nothing in an ordinary recording shows it.
2. **An unknown error that differs from one demonstration to the next cost little or nothing.** In the first setup, no loss showed at any size up to 100 ms. In the second setup, all six sets with such an error of 20, 50 or 100 ms, three in the main run and three in the repeat, were slightly below perfect timing, by 0.4 to 3.6 percentage points. None of these losses is by itself more than chance can give in a test of this size. A small loss in the second setup therefore cannot be ruled out, and a large one did not occur. All ten trainings of a set share one draw of the errors, and the repeat has a second draw. On the belt of the first part, such an error did reduce the success rate in the first setup. Why it did not do so here was not tested.
3. **With the error known to within 1 ms and removed, the result cannot be distinguished from perfect timing:** the success rate was 94% to 96% in the main run, where perfect timing gave 95%, and 96% to 99% in the repeat, where it gave 97%.
4. **Errors of 5 and 10 ms cost nothing that this test could detect.** The twelve sets with such an error lie between 94% and 97%. They were trained in the main run only. A loss of one or two percentage points is too small for this test to detect.
5. **The usual score pointed to the wrong conclusion.** The score is the error of the predicted command on held-out demonstrations with the same fault. Each of the seven numbers of a command runs from −1 to 1. With all readings from 100 ms after the command, this error fell from 0.159 to 0.097, which looks like a much better model, but the success rate was 36%. With all readings 100 ms older, the error rose to 0.190, which looks like a worse model, but the success rate was 97%.

In a smaller repeat of the second part, with 125 models, everything that can be drawn again was drawn again: which demonstrations are held out of training, the unknown errors, the starting states of the trials, and the initial weights of each model. Each of the five losses of 10 percentage points or more occurred again, and none differed by more than 3.2 percentage points.

A second task of the benchmark, *Can*, was also run, in a smaller form and with a model that is too weak for that task: the run is not counted here, its files are not published, and it agreed with Lift on the main point but not in every other.

## 3. Small errors

Errors of a few milliseconds are smaller than most of those in the tables above. The test gives three answers for them. On the fast belt, where the block moves at 1 m/s, a constant error of 10 ms reduced the success rate to about half in the first setup (37% to 52%, over both runs and both directions of the error). In the second setup, a constant error of 5 ms gave 95 / 88 / 96 (100 / 97 / 96) on the three belts, in the direction in which the image is from after the command. On the task of the benchmark, errors of 5 and 10 ms cost nothing that the test could detect.

Whether small errors matter therefore depends on the task: on how fast things move in it (U2), and on whether an error can put a part of the answer among the inputs of the model (U6).

## 4. What this test does not show

Both parts are simulations, each with one small model. In the first task the block moves, so an error in time becomes an error in position. In the second the cube lies still, and the same error cost less. The model of the first part is given the speeds of the block and of the hand. The model of the second part is not, and it has no memory. In the second setup, readings from 20 ms after the command cost far more in the first part than in the second, and whether this difference between the models is the reason was not tested. In the second part the model sees no images, and the demonstrations are those of one person. All ten trainings of a set there share the same held-out demonstrations and the same 50 starting states, and only the repeat draws these again. In both parts a timing error is in the training data only: the robot that performs the trials has no timing error of its own, except in the rows on U6 and U8. We chose the size of every fault. The test does not show how often a recorder without these rules has such faults, or how large they are. The camera of the first part gives positions and no images, so the rules about images (F3, F4) had no real test, and the calibration (F6) had only a stand-in. Where a table says "known to within 1 ms and removed", nothing was corrected: the test built a set whose error is at most 1 ms, which is the bar of this standard, and found that it cannot be distinguished from a perfect one. Whether a device achieves this is shown by tests T2 to T5 ([`details/tests.md`](../details/tests.md)).

## 5. What others have measured

Three published tests show what incorrect timing can cost a model. Each covers one task, and none of them used this standard.

| Study | Task | What was compared | Result |
|---|---|---|---|
| Li, Liu and others: *ViTaMIn-B*, 2025 ([arXiv 2511.05858](https://arxiv.org/abs/2511.05858)) | A bimanual task: open a lid, pick up a weight, place it in a box. Images reached the computer 0.14 s after they were taken, tactile readings after 0.08 s, and hand positions after 0.01 s | A model trained on data with these delays removed, and a model trained on data without this correction | Success in the three steps: 0.9, 0.8 and 0.7 with the correction, and 0.5, 0.3 and 0.2 without it |
| Yee and others, 2026 ([arXiv 2609.25625](https://arxiv.org/abs/2609.25625)) | Keyhole surgery, tested in a simulator. The model learned from recordings made with sensors on the instruments. One reading lagged behind the others by about a third of a second | A model trained with the delay of each stream matched, and a model trained on the same recordings without the matching | The lifting step succeeded in 81% of trials with the matching, and in 19% without it. There were 16 trials of each. The usual score, the error against recorded data, was better for the model that failed |
| Chi and others: *Universal Manipulation Interface*, 2024 ([arXiv 2402.10329](https://arxiv.org/abs/2402.10329)) | A robot tosses objects into bins | The same trained model, run once with the measured delays of its observations and actions matched, and once with them set to zero | 105 of 120 objects in the correct bin with the matching, and 69 of 120 without it. This test concerns running a model, not the recordings it was trained on |

In the first two tests the errors were large: the largest was more than a tenth of a second in the first, and about a third of a second in the second. In all three, the teams could correct the timing only because they had measured the delays of their own setups, one by one. A recording that comes from somebody else usually contains no such measurement.

## 6. The programs and the single results

The tables do not contain every size of fault, or every test of the two parts. The result files do, with at least one line for every trained model. [`README.md`](README.md) states where each number of this document comes from. [`check_numbers.py`](check_numbers.py) computes the numbers of the tables again from the result files and compares them.
