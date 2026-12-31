# Training with a session file: U1 to U14

*This document is a part of the standard [mutual Sync and mutual Fusion](../sync-fusion-standard-v0.1.md), version 0.1. It contains the U rules and what is known about their worth.*

A model that learns from demonstrations learns timing along with everything else. If the image of a hand is paired with a motion reading that is 20 ms too early, the model can learn a reflex that is off by 20 ms. The U rules specify how to carry the information that the file contains about time and calibration into a training set. All of them are recommendations (*should*) for the people who use the data. The last section states what following the rules is worth.

## The rules

### U1. Read the session record first

Read the session record before any image. It shows which version of the standard the file follows, whether the session is complete ([D5](record.md#d5-complete-or-marked-as-not-complete)), which changes are declared ([F4](record.md#f4-changes-are-declared)), and what the own figures and the bar are. The record is enough to tell whether the session fits the task.

### U2. Choose the bar for your task

The bar of a file is 1 ms, unless its session record gives another value ([S19](time.md#s19-the-mark)). The task may need a different one. As a rule of thumb, an error in time becomes an error in position, and the faster the motion, the larger this error is.

| Speed of the hand | A gap of 1 ms corresponds to | A gap of 5 ms corresponds to |
|---|---|---|
| 0.2 m/s (careful work) | 0.2 mm | 1 mm |
| 1 m/s (normal reaching) | 1 mm | 5 mm |
| 3 m/s (fast motion) | 3 mm | 15 mm |

Because every row has its gap, any bar can be applied afterwards.

### U3. Line up by leader time

Align the rows of different streams by `leader_ns` only. Do not use the message time of the container, the order in which rows appear in the file, or the time of day, because only `leader_ns` is on the shared timeline and only `leader_ns` comes with a gap. There is one exception: streams of one device that share a trigger are paired by their counters ([U4](#u4-build-each-step-around-one-image)). Within one stream and one run, `device_ns` can be used as well. It is the only time that a row marked `unknown` has ([U7](#u7-rows-without-a-place)).

### U4. Build each step around one image

A training step is one moment that the model is shown: one image, together with the values of the other sensors at that moment. The sensors do not measure at the same instants, so for each step the reader has to select or compute one value from every stream. Take one stream as the base, usually a camera. Each of its rows starts one step, and the leader time of that row is the *base time* of the step. Then:

- **From every other image stream, take one image:** the one whose leader time is nearest to the base time. Do not blend the image before and the image after into one. *Why:* a blended image shows something that no camera saw. A moving hand would appear in it twice, half transparent each time.
- **From every fast stream (motion, joint angles, force), compute the value at the base time.** Take the last row before the base time and the first row after it, and interpolate between them to the base time. For example, if the image was taken at 1000 ms, and the hand was at 50 mm in the row of 998 ms and at 60 mm in the row of 1003 ms, the hand was at 54 mm when the image was taken. *Why:* these streams have a row every few milliseconds, and between two such rows a value usually changes little. The nearest row alone would be off by up to half of the time between two rows. For a model that acts, [U6](#u6-nothing-from-the-future) applies in addition: the model may see only what came before its action.
- Store two numbers for each partner: the distance of its leader time from the base time, and the sum of its gap and the gap of the base row. For a partner that was computed from two rows, take the distance to the row that is farther from the base time, and the larger of the two gaps.
- Check the instant of every image stream first ([S3](time.md#s3-every-stream-names-its-instant)). The images of a stream with the instant `trigger` were exposed later than their times state, by the stated delay. Add this delay before pairing. If the delay is `null`, it has not been measured. Such images can be paired with images from the same kind of camera, where the delay is the same on both sides, whereas with other streams they pair only loosely.

Images from streams of one device that share a trigger, for example a left and a right camera, are paired by `clock_run` and `seq` and not by time ([F5](record.md#f5-lost-rows-can-be-detected)). The session record lists these streams under `same_trigger`.

### U5. Use the gap

The gap has two good uses. The first is as a filter: drop the steps in which some partner is too loose for the task, and count how many were dropped. A partner is too loose if the sum of its gap and the gap of the base row is above the bar that the task sets for a pair (P3). The second is as an additional input: give the gap to the model, so that it can learn to trust tight steps more than loose ones. In [our test](../training-test/RESULTS.md#what-the-first-part-shows), the filter performed better. In both cases the gap is stored with the step, because a gap that was discarded cannot be recovered.

*An example of one step.* The base row is an image of the head camera with leader time 26 000.700 000 ms and gap 0.080 ms ([an image row of the leader](layouts.md#an-image-row-of-the-leader)). The nearest image of the left hand has leader time 26 000.700 012 ms and gap 0.322 018 ms ([an image row](layouts.md#an-image-row)). For this partner the step stores two numbers: the distance, 0.000 012 ms, and the sum of the gaps, 0.402 018 ms. The instants of the two rows were therefore at most 0.402 030 ms apart, which corresponds to 0.4 mm for a hand that moves at 1 m/s. With a bar of 0.5 ms for a pair, the step is kept. If both streams name the start of the exposure as their instant, the two exposures began at most that far apart. If they name the trigger, the delays from trigger to exposure come in addition ([U4](#u4-build-each-step-around-one-image)). If one of them names the trigger and its delay has not been measured, as in the stream of the [example record](layouts.md#a-session-record), the pair is only loose (U4).

### U6. Nothing from the future

A model that acts should see only what came before the action. With two rows A and B, it is certain that A came first only if

```
leader_ns of A + gap_ns of A  <  leader_ns of B − gap_ns of B
```

(P3 in [the promise](time.md#the-promise)). If the two ranges overlap, treat A as not yet seen when B happened, and use the row before A.

The rule also applies on the running robot, where the model has to receive readings of the same age as in its training. In [our test](../training-test/RESULTS.md#results-of-the-first-part), a model trained by this rule lifted the block in 100% of trials when its robot followed the rule too, and in 41% when the robot gave it the newest reading of the hand.

- *Why.* A model that was shown a reading from after the action has seen a part of the answer. It performs well in training and fails on the robot, where no reading from the future is available.

### U7. Rows without a place

A row marked `outside` has a valid gap that is larger than the bar, and it can be used where a looser bar is sufficient. A row marked `unknown` has no place on the timeline. It can still be used for learning from one stream alone, for example from images, but it is not paired with rows of other devices. Report how many rows of each mark a training set contains.

### U8. Add the delays of the robot

The file states when things *happened*. A running robot receives its images later, because the camera, the cable and the processor all take time. When demonstrations are converted into what the robot will see and what it should do, add the robot's own delays deliberately, and record the values used. Do not rely on these delays cancelling out.

### U9. Cut episodes on leader time

An episode is one attempt at one task, from its beginning to its end. Where a task begins and ends is given by tags or by a person. Store each episode as the session name, the start and the end in leader time, and, for each stream, the first and the last row, each identified by its `clock_run` and `seq`.

- *Why.* An episode that is cut on leader time covers the same interval for every device. If it were cut by row counts or by file order, the streams of one episode would begin at different moments.

### U10. Keep time and gap in another layout

Many training sets are tables with a fixed number of steps per second, with the video in separate files. Some store an episode as a list of steps with a flag on the first and the last. A session file can be converted into any of these. Version 0.1 does not include a program for this conversion. A program that performs it has to:

- state which stream was the base, and what the step rate is;
- store `leader_ns` and the gap of every step as extra columns, even if the layout has no place for them by default;
- select images without resampling or blending them (a blended image shows a moment that never happened);
- write the session name, the declared changes ([F4](record.md#f4-changes-are-declared)) and the rule used for pairing into the description of the set.

### U11. Split by session

All rows of one session go to the same side, training or testing, and all devices of a session stay together, because the rows of one session are too similar to be split. Repeats are removed before the split ([D7](record.md#d7-counted-once)).

- *Why.* A session that is on both sides makes the model appear better than it is. In [our test](../training-test/RESULTS.md#what-the-first-part-shows), a team had 10 recordings and kept 2 of them for testing. With a copy of one of these two in the training set, the test underestimated the error of the predicted movements by 34% to 36%. With 200 recordings, the underestimate was at most 5%. Without copies, 10 recordings gave an underestimate of 3% to 11%. With rows of the same recordings on both sides, they gave 27% to 29%. The model itself did not become worse.

### U12. Keep the way back

Each training step stores, for every row it was built from, the session name, the stream, the `clock_run` and the `seq`. A step can then be traced to its recording: to remove one person's recordings when that person asks for it, to build the set again with a different bar, or to investigate an unexpected result.

### U13. Decrypt in one place

Training reads decrypted data. Decrypted data should exist only inside the training job, and the right to decrypt should belong to that job and not to a person's laptop ([where the private key lives](lock.md#where-the-private-key-lives)). What is written back to storage is encrypted again ([L11](lock.md#l11-the-session-file-is-encrypted-again)).

### U14. Use the calibration

Two cameras with different lenses show the same hand at different sizes and in different places. Either rectify all images to one common camera model, or give the model the calibration as an input. In one study, policies that were given the position and direction of the camera performed better from viewpoints that were new to them ([arXiv 2510.02268](https://arxiv.org/abs/2510.02268)). Use the extrinsics to rotate the readings of motion and force sensors into the axes of one camera.

Check the source of each value first ([F6](record.md#f6-the-calibration-is-included)). Positions that were computed from `design` values can be wrong by several millimetres, and the file does not state by how much.

- *Why.* In [our test](../training-test/RESULTS.md#what-the-first-part-shows), a camera that reported the block 10 mm beside its true position gave a success rate of 50% or 75%.

## What following the rules is worth

In a simulation that we ran, the same kind of model was trained on recordings with a fault that we had introduced, or on recordings without a fault that were used incorrectly, and then again with the corresponding rule of this standard applied. The table gives the success rate for each fault. With the rule applied, it was 99% or 100%, as high as with recordings that have no fault.

| Fault | Success rate without the rule | What the standard does about it | Success rate with the rule applied |
|---|---|---|---|
| The clocks of the two devices were 20 ms apart | 43% or 48%, depending on which clock was ahead | It places all devices on one timeline ([U3](#u3-line-up-by-leader-time)) | 99% |
| The clocks were up to 20 ms apart, by a different amount in each recording | 90% | The same (U3) | 99% |
| 1 row in 100 was lost | 81% | It counts every row, so that a lost row can be detected ([F5](record.md#f5-lost-rows-can-be-detected)) | 99% |
| One device was silent for 0.3 s in 1 of 5 recordings | 43% or 96%, depending on how the missing interval was filled | It counts every row, so that the missing interval shows and is left out (F5) | 99% |
| Half of the recordings were mistimed | 83% | It gives every row a bound on its error, so that the mistimed ones are left out ([U5](#u5-use-the-gap)) | 99% |
| The camera reported every position 1 cm beside the true one | 50% or 75%, depending on the side | It stores the calibration of this particular unit ([F6](record.md#f6-the-calibration-is-included)), and a test shows whether it is correct ([T13](tests.md#t13-calibration-target)) | 99% |
| The model was trained on readings from after its action had begun | 14% | It allows only readings from before the action ([U6](#u6-nothing-from-the-future)) | 100% |
| The robot received its images 50 ms late | 29% | The delay is added in training ([U8](#u8-add-the-delays-of-the-robot)) | 99% |

In the task, a belt carries a block past at about 0.2, 0.5 or 1 m/s. A simulated robot hand has to follow the block, close its gripper around it and lift it. The success rate is the share of trials in which the hand lifts the block, as the mean over the three speeds.

We used two setups. In the first, the device on the hand reports the position of the hand to the model. In the second, the camera does. The table gives the numbers of the first setup, from the first run of the test.

**In the first setup, more recordings did not compensate for clocks that were 20 ms apart in every recording.** We trained the same model on 10 to 2,000 recordings of this task, and ran the whole test twice, with new recordings each time. The table gives the lowest and the highest result of the two runs. For clocks that are 20 ms apart, the range covers both directions, that is, either clock ahead.

| Recordings used for training | 10 | 20 | 100 | 500 | 2,000 |
|---|---|---|---|---|---|
| Without the rule: the clocks were 20 ms apart | 25% to 32% | 32% to 45% | 39% to 49% | 41% to 50% | 44% to 51% |
| Without the rule: the clocks were up to 20 ms apart, by a different amount in each recording | 58% to 67% | 75% to 77% | 83% to 86% | 87% | 88% to 91% |
| With the rule applied: the error is known and removed (U3) | 74% to 90% | 93% to 94% | 98% to 99% | 99% to 100% | 99% |

The likely reason is that every such recording teaches the same incorrect timing, and so do 2,000 of them. An error that differs from one recording to the next averages out in part.

All these models received the same amount of training. We also trained the models for 20 and for 2,000 recordings four times as long. With 20 recordings this did harm, and the success rate with the rule applied fell to 69%, probably because the model had seen the same few recordings too often. With 2,000 recordings and the rule applied, it reached 100%. With the clocks 20 ms apart, 2,000 recordings still gave no more than 36% and 48%. How few recordings are enough therefore depends on the training, whereas the finding that more recordings did not compensate for a constant error of 20 ms did not depend on it.

Other groups have measured what incorrect timing costs a model, and none of them used this standard. They could correct the timing because they had measured the delays of their own setups, one by one. Under this standard, the maker of a recording device measures its delays before any recording is made. The file then gives every row a time with a bound on its error, or states that no bound is available. The delays of the robot itself remain the responsibility of whoever operates it ([U8](#u8-add-the-delays-of-the-robot)).

| Study | Task | Success rate without the correction | Success rate with corrected timing |
|---|---|---|---|
| *ViTaMIn-B*, 2025 ([arXiv 2511.05858](https://arxiv.org/abs/2511.05858)) | Two hands open a lid, pick up a weight and place it in a box | 50%, 30% and 20% in the three steps | 90%, 80% and 70% |
| Yee and others, 2026 ([arXiv 2609.25625](https://arxiv.org/abs/2609.25625)) | Keyhole surgery in a simulator, the lifting step. One reading was about a third of a second late. 16 trials each | 19% | 81% |
| *Universal Manipulation Interface*, 2024 ([arXiv 2402.10329](https://arxiv.org/abs/2402.10329)) | A robot tosses objects into bins. Here the delays were matched while the robot ran, not in its training data | 69 of 120 objects | 105 of 120 objects |

*The effect of ten times as many hours in another study.* In *HumanScale*, 2026 ([arXiv 2606.20521](https://arxiv.org/abs/2606.20521)), models learned from 100 to 5,000 hours of human video, and then from recordings of a robot. With 50 times as many hours, the error in predicting the robot's movements fell from 0.0080 to 0.0067 for tasks that the robot recordings contained, and from 0.0234 to 0.0204 for other tasks. For each factor of ten, this makes the error about 10% and 8% smaller. The calculation is ours, and the paper does not give such a number. It concerns errors of prediction and not success.

*Limitations.* Our test is a simulation, and we chose the faults and their sizes. The task is a simple one: a real task needs many more than 20 recordings. The gain depends on the task and on the setup. It was mostly smaller on the slowest of the three belts, and in the setup in which the camera, and not the hand device, reported the position of the hand to the model. In that second setup, success rates were 43% to 98% with the faults, and again 99% or 100% with the rule applied (F6 and U6 were not tested there). There, too, more recordings compensated for the error that differs from one recording to the next, and for a part of the constant error in one of its two directions. In *Lift*, a task of the public benchmark robomimic, a robot arm lifts a cube that lies still on a table. There, clocks 20 ms apart cost at most 4 percentage points. The calibration was tested only with a stand-in: the simulation has no camera, so we shifted by 1 cm the positions that a camera would report. A camera that is turned by 1 degree against its calibration does this to a point 60 cm away. The effect of the rules on real recordings has not been measured yet. The results are in [`training-test/RESULTS.md`](../training-test/RESULTS.md), and [`training-test/HOW-TO-TEST.md`](../training-test/HOW-TO-TEST.md) describes how to run such a test with real recordings.
