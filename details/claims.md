# Claims: rules C1 to C7

*This document is a part of the standard [mutual Sync and mutual Fusion](../sync-fusion-standard-v0.1.md), version 0.1. It contains the C rules in full, and states which rule binds whom.*

**Anyone may use the names mutual Sync and mutual Fusion.** No permission is needed, and nothing has to be published first. A maker may write, for example, "works with mutual Sync" or "writes mutual Fusion files".

The rules of this document concern one claim only: that a product **meets** the standard, or one of its levels. They bind a maker who makes this claim, and they exist so that a reader can check it.

## The rules

### C1. The claim names levels and versions

The claim has this form:

> *[Product], software [version], meets [levels] of mutual Sync and mutual Fusion, version 0.1.*

For example: "Example Glove, software 0.9.2, meets the levels mutual Sync Session and mutual Fusion Record of mutual Sync and mutual Fusion, version 0.1". A maker does not write "meets" without a level and a software version, and does not write it for "all versions".

- *Why.* A claim that names no level and no version cannot be checked against anything.

### C2. A statement comes first

Before the claim is made in public, the maker publishes a statement for that product and software version. It contains the parts listed in this table. [A statement](layouts.md#a-statement) shows a short example, and `python3 tools/kit.py statement YOUR-RECORDING` writes a draft with everything that a recording can show.

| Part of the statement | What it states |
|---|---|
| Product and versions | model, software version, version of the converter ([F11](record.md#f11-a-device-may-write-a-layout-of-its-own)), date |
| Levels | which of the four levels are claimed |
| The clock | which counter, its clock figure, the step size if larger than 1 ns, the temperature range, and the test or data sheet behind the figure. Whether a time service or a program can change the counter or its speed, and what the device does if a reading is ever smaller than the last ([S2](time.md#s2-the-clock-is-never-set)) |
| Each stream | name, instant, own figure, and the test behind the figure: what was measured, on how many units, when, under which conditions, and whether the software was the released one |
| For streams with the instant `trigger` | the delay from the trigger to the exposure, or the word "unknown" |
| The calibration | which values are measured on every unit, which come from the design and which are unknown ([F6](record.md#f6-the-calibration-is-included)). How they are measured, the largest reprojection error that a unit may have, the largest angle by which the rotation of a motion sensor can be wrong if it was measured, the results of [T13](tests.md#t13-calibration-target), and when a unit is calibrated again |
| Between devices | how exchanges are carried, how often, how stamps are taken and whether the messages carry them ([S10](time.md#s10-stamps-on-the-safe-side)), how exchanges are confirmed ([S12](time.md#s12-only-confirmed-exchanges-count)), and a test report ([T6](tests.md#t6-report)) with the gaps that were achieved. For a device that can only follow: the leader with which it was tested |
| The lock | the format, the kinds of recipients, what a kind that is not post-quantum means ([L3](lock.md#l3-post-quantum-keys-are-accepted)), how many recipients a device accepts, who can switch the lock and who can change the recipients ([L7](lock.md#l7-who-can-switch-it)), where recipients are stored, where the private key can be kept ([L9](lock.md#l9-the-owner-decides-where-the-private-key-lives)), the readable files with reasons, every other way out ([L10](lock.md#l10-other-ways-out-are-declared)), and the limits of [L8](lock.md#l8-the-limits-are-stated) |
| Declared changes | each change that a device can make ([F4](record.md#f4-changes-are-declared)), with its measured figures |
| Signatures, if any | whether recordings are signed, what the signature covers, and where the signing key is kept: in ordinary storage or in protected hardware |
| Deleting | when the device deletes files, and how it knows that a confirmation is genuine ([D3](record.md#d3-deleted-only-after-the-confirmation)) |
| Not claimed | see [C6](#c6-what-is-not-claimed-is-said-too) |

Other rules add to this list where they apply: the safety factor behind an own figure ([S4](time.md#s4-every-stream-states-its-own-figure)), how a tester can disturb the source of the stamps ([S6](time.md#s6-filled-in-times-are-marked)), the source of the random numbers (S12), what the maker gives an assurance for ([F3](record.md#f3-nothing-is-mixed)), the schemas of large contents ([F8](record.md#f8-one-open-file)), and places and details of the maker's own ([names](layouts.md#names)).

- *Why.* A claim that is made before its evidence is published is an advertisement. With the statement, a customer can check a product page line by line.

### C3. No page says more than the statement

This rule applies to every public sentence of the maker about that product, alone or together with others. If the sentence concerns timing, the lock, a change such as face blurring, signatures, or what the recordings do for a model, it must be traceable to a line of the statement. Some words are allowed only under a condition:

| Word on a public page | Allowed only if |
|---|---|
| "within", "at most", "under" a figure | the figure is a limit that was tested as a limit, with a report. The largest value seen in a few recordings is called "largest seen in N recordings on M units" |
| "typical" | it is the median of a named test |
| "encrypted" | the page names the format and states who holds the private key. A public-key lock is never described as "the key stays in the device", because the device has no key that decrypts |
| "quantum-safe", "post-quantum" | every kind of recipient that the device accepts is post-quantum, or the page states that it depends on the recipients that the owner chooses ([L3](lock.md#l3-post-quantum-keys-are-accepted), [L4](lock.md#l4-no-mixing)). The words are used for the lock only, not for the whole product |
| "makes models better", with or without a figure | there is a named test with real recordings, of the kind that [`training-test/HOW-TO-TEST.md`](../training-test/HOW-TO-TEST.md) describes, with its report |
| "every", "all", "never" | a test shows it. "Every face is blurred" requires a test in which no face was missed |
| A feature in the present tense | the feature is in the released software. If it is off until the owner switches it on, the page states this. A planned feature is called planned and is given no figures |
| A figure from a prototype or from one unit | the page says "prototype" or "one unit" |
| "proved", "verified" | the sentence states what was proved: the arithmetic of this standard ([the proof](proof.md)). A device or a product is not called proved or verified. That a device satisfies the conditions of the proof is shown by its tests, and the page calls them tests |

- *Why.* A reader of a product page cannot distinguish a tested limit from a hoped-for one. The words in this table are where the two are confused most often.

### C4. The statement changes first

When new software changes a figure, a default or a feature, the statement is updated with that release and not later. Earlier statements stay available, with their dates.

- *Why.* A statement that lags behind the software describes a product that is no longer delivered, and a customer who has an older version needs the statement of that version.

### C5. Mistakes are corrected in the open

A public claim that turns out to be wrong is corrected on the page where it appeared, with the date and one sentence about what was wrong.

- *Why.* If a claim is replaced without notice, everyone who read the old one is left with a wrong belief.

### C6. What is not claimed is said too

The statement has a list headed "not claimed". It names what a reader might assume and should not. Examples:

- that cameras on different devices expose at the same instant;
- that the lock protects against the person who holds the device, if that person can switch it off ([L7](lock.md#l7-who-can-switch-it)) or modify the device ([L8](lock.md#l8-the-limits-are-stated), [where the lock ends](lock.md#where-the-lock-ends));
- that the time of day is accurate;
- that every face is blurred.

- *Why.* Where a page says nothing, readers assume the best case. A list of what is not claimed prevents that.

### C7. Anyone can repeat the test

The maker publishes a sample session and the programs needed, with a test private key if the lock is claimed. With these, anyone can repeat those tests of the claimed level that need no device: [T1](tests.md#t1-test-vectors), and from mutual Fusion Record on also [T7](tests.md#t7-round-trip) and [T9](tests.md#t9-changed-byte), [T8](tests.md#t8-missing-device) for a session of several devices, and [T12](tests.md#t12-timing-without-the-key) for the lock with readable logs of exchanges. For the tests that need the devices, [T2](tests.md#t2-light-clock) to [T5](tests.md#t5-break-it-on-purpose), [T10](tests.md#t10-lock-that-cannot-encrypt), [T11](tests.md#t11-hole) and [T13](tests.md#t13-calibration-target), the maker publishes the reports ([T6](tests.md#t6-report)).

- *Why.* A claim that only its maker can test rests on the maker's assurance.

## Which rules bind whom

A product often consists of several things: a head camera, the gloves that go with it, and the program that creates the session file. No single part does everything that this standard describes: a glove creates no session file, and a program reads no clock. A rule therefore binds whoever performs the action it describes. Some rules do not bind the maker at all. They are the responsibility of whoever receives the files, or of the owner.

| Who | Rules |
|---|---|
| Every device | [S1](time.md#s1-one-clock) to [S8](time.md#s8-one-leader), [S10](time.md#s10-stamps-on-the-safe-side), [S11](time.md#s11-both-sides-keep-a-log), [S13](time.md#s13-every-device-states-its-clock-figure), [S14](time.md#s14-a-lost-message-never-stops-a-recording). [F1](record.md#f1-one-session-name) to [F7](record.md#f7-tags-are-data). [D1](record.md#d1-a-list-of-files), [D3](record.md#d3-deleted-only-after-the-confirmation). With the lock: [L1](lock.md#l1-an-open-format) to [L10](lock.md#l10-other-ways-out-are-declared) |
| A follower, in addition | its side of [S9](time.md#s9-the-exchange) and [S12](time.md#s12-only-confirmed-exchanges-count), and [S20](time.md#s20-an-exchange-every-2-seconds) |
| The leader, in addition | naming the session (S8), and its side of S9 and S12 |
| The converter, the program that creates the session file | S12 (which exchanges count), [S15](time.md#s15-whole-numbers) to [S19](time.md#s19-the-mark), [S21](time.md#s21-signs-of-a-fault). [F8](record.md#f8-one-open-file) to [F10](record.md#f10-the-session-record), [F12](record.md#f12-a-long-session-may-be-split) and [F13](record.md#f13-what-a-person-adds-later-is-kept-apart). [D5](record.md#d5-complete-or-marked-as-not-complete), [D6](record.md#d6-decrypted-in-one-place). With the lock: [L7](lock.md#l7-who-can-switch-it) (what the session record states) and [L11](lock.md#l11-the-session-file-is-encrypted-again) |
| Whoever receives and stores the files | [D2](record.md#d2-delivered-means-confirmed), [D4](record.md#d4-nothing-is-overwritten), [D7](record.md#d7-counted-once), [D8](record.md#d8-a-refusal-names-its-reason) |
| The owner, when a session is passed on | [L12](lock.md#l12-a-buyer-gets-a-copy-for-the-buyers-own-key) |
| The maker | [F11](record.md#f11-a-device-may-write-a-layout-of-its-own) and the C rules |

A glove that can only follow can therefore still claim mutual Sync Session. Its statement then names the leader with which it was tested ([C2](#c2-a-statement-comes-first)).

A device that claims mutual Sync Device or mutual Sync Session creates no session file either, but some program computes its leader times, gaps and marks (S15 to S19, S21). The statement names that program, and [T1](tests.md#t1-test-vectors) tests it.
