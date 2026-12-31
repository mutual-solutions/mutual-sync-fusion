# How to test what the rules are worth for training

This document is for a team that wants to determine what the rules of [the standard](../sync-fusion-standard-v0.1.md) are worth for its own task. Labels such as U3, F5 or L1 denote rules of the standard ([the labels](../details/words.md#the-labels-of-the-rules)).

## What is not known yet

This has not been done with real recordings yet: sessions recorded according to these rules have not been compared with the same sessions as a simple recorder would have left them. It is therefore not known how large the faults of real recorders are, or how much a given task gains from the standard. The gain depends on the task: on how fast things move in it (U2), and on whether an error can put a part of the answer among the inputs of the model (U6).

## Four questions, four kinds of test

| Question | Kind of test | Where |
|---|---|---|
| Does a product follow the rules? | Tests of the product and of its files | T1 to T13 ([`details/tests.md`](../details/tests.md)) |
| Is the text clear enough to build from? | Somebody who has only this text writes the programs from scratch. The results of these programs are compared with the test vectors and with a sample session | T1, C7. [`details/proof.md`](../details/proof.md#what-was-checked-about-programs) reports how a first attempt went |
| Do the rules make training better? | The same recordings are turned into a training set twice: once according to the rule, and once as a recorder without the rule would have left them. The same model is trained on both | the next table. A first test of this kind is in [`RESULTS.md`](RESULTS.md) |
| Are fewer recordings enough when the rules are followed? | The same two training sets, with increasing numbers of recordings: for example a tenth, a fifth, a half and all of them. The answer is the number at which each set reaches the same success rate. The best amount of training differs with the number of recordings, so it is determined again each time. (In our own test the amount of training was the same for all numbers, with a check at two of them) | A first test of this kind, in a simulation, is in [`RESULTS.md`](RESULTS.md), section 1 |

## Which test fits which rule

Not every rule is intended to make a model better. Some rules serve that purpose, others are there so that a result can be trusted, and others so that the data stay with their owner. A training test can provide evidence only about the first two kinds. The table states which test fits each group of rules.

| Rule | A recording without it | The test |
|---|---|---|
| One timeline, with a gap for every row (S1 to S21, U3 to U5) | Each device stamps its rows with its own time of day, or with the time at which a row reached storage | Deliberately shift one stream against the others: by a fixed 5, 10, 20, 50 and 100 ms, and by an amount that varies from session to session. Train on each set |
| Named instants, and the delay from trigger to exposure (S3, U4) | It is not stated whether a time refers to the start of the exposure, its middle, or the arrival of the image | The same test with the shifts that such a confusion causes: half an exposure, and the time an image takes to arrive |
| The gap is kept and used (U5, U7) | All rows count equally | Train on all rows, then on the rows inside a bar, then with the gap as an additional input. This needs recordings in which the gaps really differ |
| Lost rows can be detected (F5) | A lost row is not noticed, and everything after it moves up by one | Remove 1 row in 100 from one stream. Pair the streams once by counting rows, as a reader without a counter has to, and once by `seq` and leader time |
| Nothing is mixed, and changes are declared (F3, F4) | Images that were sharpened, smoothed, blended or blurred on the device, with nothing that states this | Train on changed images and test on unchanged ones, and vice versa. A robot sees unchanged images |
| The calibration is included, and the model uses it (F6, U14) | The calibration of another unit of the same product model, values from the design, or none | Compute the position of the hand from two cameras: once with the calibration of the unit, once with that of another unit, and once with the values from the design. Train on each set |
| A missing interval or a missing device shows (F5, D5) | Sessions in which one device is silent for a time, or missing, and nothing states this | Mix such sessions into the training set. Train once with them and once without them |
| Split by session (U11) | Rows of one session on both sides, training and testing | Split once by row and once by session. Then score both models on sessions that neither has seen. The difference shows by how much the first score was too optimistic |
| Counted once (D7, U11) | The same session twice in the set, from two sources or under two names | Put copies of some sessions on both sides of the split. Score once with the copies and once without them |
| Nothing from the future (U6) | A reading from after the action among the inputs | Build the training steps with the rule and without it. The undistorted score comes from the robot, or from a simulated one |
| Add the delays of the robot (U8) | Training on times as recorded, running with delays | Train with the robot's delays added and without them. Compare on the robot, or on a simulated one with the same delays |
| The lock (L1 to L12) | | No training test fits. Decrypted data are the recorded data, so a model cannot tell the difference. The value of the lock is shown in other ways: through attempts to decrypt a recording without the private key, and through an examination of the design by people who know cryptography |
| Claims (C1 to C7) | | No training test fits. A claim is tested by comparing a product page with its statement, line by line |

## How to run such a test so that the result means something

1. Change one thing at a time. The recordings, the model and the amount of training stay the same. Only a test with an increasing number of recordings needs more: there, the best amount of training is determined again at every number, and in the same way for both sets.
2. Train several times, each time from a different random seed. A difference that is smaller than the spread between those runs does not count as a difference.
3. Score on sessions that were held out of training (U11). Where possible, score on the robot or in a simulator, by how often the task succeeds.
4. State how fast things move in the task. An error of 20 ms means little for a slow motion and much for a fast one (U2).
5. Publish all the numbers, including those that show no difference. If a run is left out, state that it was made and why it is left out.

## A first test, and the one that is missing

A first test needs no device from any maker. The one in [`RESULTS.md`](RESULTS.md) covers most rows of the table, but not all of them: it contains no real test of the rules about images (F3, F4), it represents the calibration (F6) only by a stand-in in which all positions were shifted by the same amount, and it includes a confusion of instants (S3, U4) only as the fixed error to which it amounts. For such a test, take recordings whose timing and content are known exactly, for example from a simulator, and deliberately introduce each of the faults above. This shows at which size of fault a task begins to suffer. It does not show how large the faults of real recorders are. For that, sessions are recorded to this standard, and each row is stored with the time that a simple recorder would have used: the time of day at which the row reached storage.

Until such a test with real recordings has been run, a sentence of the kind "this makes models better by so much" expresses a hope and not a figure (C3).
