# What version 0.1 leaves out, and what is still open

*This document belongs to the standard [mutual Sync and mutual Fusion](../sync-fusion-standard-v0.1.md), version 0.1. It is explanatory and contains no rules.*

## What it does not cover

| Left out of version 0.1 | Why |
|---|---|
| The form of the messages on the radio or the wire | The rules specify what must be true of the messages and what is logged. Any carrier that satisfies those rules can be used, including the messages of PTP ([related work](related-work.md)). [Layouts](layouts.md#the-messages-of-an-exchange) shows one form that works. A common form can follow in a later version |
| How devices find each other and agree on who leads | This is part of setting up a group of devices, and not of recording |
| Shutters that open at the same instant on different devices | mutual Sync promises one timeline. It does not promise that two cameras expose at the same instant, which needs a trigger that the devices share. That is a different problem, and version 0.1 leaves it out. [What is not promised](time.md#what-is-not-promised) states what a reader has instead |
| The poses of the devices relative to one another | They change with every movement. They are computed afterwards from the camera images, and the result is a stream of its own ([F3](record.md#f3-nothing-is-mixed), [F6](record.md#f6-the-calibration-is-included)) |
| Protection of a device against the person who holds it | The lock of this standard protects files. It does not protect a device whose software or electronics somebody modifies. Such protection is a matter of how the device is built ([where the lock ends](lock.md#where-the-lock-ends)) |
| Proof to a third party of who made a recording, and when | A maker may sign recordings. This standard only specifies what the statement then contains ([C2](claims.md#c2-a-statement-comes-first)) |
| How a combined image or a model of the scene is computed | mutual Fusion keeps streams apart. What is computed from them is up to the user |

## Open points for version 0.2

Version 0.1 does not settle the following points.

- A common form of the exchange messages, so that devices of different makers can lead and follow each other.
- Shutters that open together on different devices, by means of a trigger that the devices share.
- Tests of what the rules are worth for training: the same model trained on the same sessions, once with a rule kept and once without it ([`training-test/HOW-TO-TEST.md`](../training-test/HOW-TO-TEST.md)). We have run such tests in simulations, on two tasks ([results](training.md#what-following-the-rules-is-worth)). The next steps are the same tests with real recordings, and the tests that need real images.
- A program that converts the session file into the usual training layouts, such as RLDS and LeRobot. [U10](training.md#u10-keep-time-and-gap-in-another-layout) states what it has to keep.
- A sample session with images and sound, and one with the lock on. The sample of version 0.1 contains rows only, in unencrypted files. No session file of ours has yet been opened with the tools of the MCAP project.
- For [S12](time.md#s12-only-confirmed-exchanges-count): a machine proof of the argument in its *Why*, published test vectors for its counting rule (the package tests it on [small cases of its own](proof.md#what-was-checked-about-programs)), and a log that keeps every answer to a number, so that one forged answer cannot invalidate an exchange.
- A machine proof that the version in C computes what the proved definitions compute. In version 0.1 the two are linked by tests ([what was checked about programs](proof.md#what-was-checked-about-programs)).
- Signs of a fault that a converter could also look for ([S21](time.md#s21-signs-of-a-fault)): rows at irregular intervals, a rate that does not fit, or an event such as a clap that two sensors place at different times. [`tools/kit.py`](../tools/kit.py) reports the first of these, and version 0.1 draws no conclusion from it.
- A program for the rules [S15](time.md#s15-whole-numbers) to [S19](time.md#s19-the-mark), and a reader of session files, written from this text by another maker. In version 0.1 this was tried once, inside the project ([what was checked about programs](proof.md#what-was-checked-about-programs)).
- A leader that fails in the middle of a session. In version 0.1 the gaps of the followers' rows simply grow until the rows are `outside`.
- Sessions longer than 52 days.
- A rule for how a device determines an own figure that changes from row to row, and for how such a figure is tested. Version 0.1 lets a row carry one ([S4](time.md#s4-every-stream-states-its-own-figure)) and specifies nothing more.
- A common way to sign recordings. Version 0.1 only asks a maker to state what it does ([C2](claims.md#c2-a-statement-comes-first)).
- A public list of statements.
- A way for a follower that cannot keep the session name across a restart to resume its session, and a way for followers to learn a new session name ([S2](time.md#s2-the-clock-is-never-set)).
- A fixed way to state which devices a session expects ([D5](record.md#d5-complete-or-marked-as-not-complete)).
- A message time for rows marked `unknown` that still lets a viewer find them ([F8](record.md#f8-one-open-file)).
- For the calibration ([F6](record.md#f6-the-calibration-is-included)): how a recording states that it changed in the middle of a session, for example after a knock; where the touch sensors of a glove are located on the hand; and a program that performs the calculations of test [T13](tests.md#t13-calibration-target).
- Layouts for the rows of `health` and `tag` streams, and fixed names for the values of touch, force and joints.
- A small device that stores nothing itself and passes its rows to another device of the session. The rules for time hold for it as they stand. Version 0.1 does not specify who encrypts its rows or how they are protected in transit.
- Programs for three things that have none in version 0.1: a tool that encrypts a copy for a buyer ([L12](lock.md#l12-a-buyer-gets-a-copy-for-the-buyers-own-key)), a tool for what a person adds afterwards ([F13](record.md#f13-what-a-person-adds-later-is-kept-apart)), and sessions in several parts ([F12](record.md#f12-a-long-session-may-be-split)). A receiver for more than one delivery at a time is also missing: `tools/kit.py receive` is an example that takes one after another, with a folder as its storage.
- A file that a device never closed, for example because it lost power. In version 0.1 such a file is on no list, so its absence goes unnoticed ([D1](record.md#d1-a-list-of-files), D5), and no field marks a file as truncated ([L1](lock.md#l1-an-open-format)). One possibility is that a device writes the name of a file into its list when it begins the file, and the size and the SHA-256 when it closes it.
- A counter that a device cannot determine. [F5](record.md#f5-lost-rows-can-be-detected) assumes that a device always knows how many measurements were lost before a row. Version 0.1 has no way to indicate that the counter of a row is uncertain: a row may state `null` for its leader time and its gap ([F9](record.md#f9-five-fields-on-every-row)), but not for `seq`.
- A time of day that a device learns only after the session. Its recording then states `null` ([S7](time.md#s7-the-time-of-day-is-kept-apart)). Version 0.1 has no way to add the time of day later, because the description of a recording is on the list of files (D1), and a stored file is never replaced ([D4](record.md#d4-nothing-is-overwritten)).
- Test [T3](tests.md#t3-tap) for a sensor that filters its signal. A filter spreads a sharp shock over several rows, so the first row with the shock is not sharply defined. Version 0.1 does not specify how it is read.
- A way to recognise a recording after its images were compressed a second time ([D7](record.md#d7-counted-once)). A hash cannot do this, because it changes with every bit.
- A shared register of session names and hashes, so that buyers can find a recording that was passed on to several of them, without revealing anything else to each other (D7).
- Whether a statement has to describe how a device is protected against changes to its software ([where the lock ends](lock.md#where-the-lock-ends)).
