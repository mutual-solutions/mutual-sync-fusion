# The words

*This document belongs to the standard [mutual Sync and mutual Fusion](../sync-fusion-standard-v0.1.md), version 0.1. It adds no rules, but the rules use the words in exactly this meaning.*

| Word | Meaning |
|---|---|
| **Device** | One unit with its own clock, such as a camera or a glove |
| **Sensor** | One component of a device that measures, such as an image sensor, a motion sensor or a microphone |
| **Session** | One stretch of recording by one device, or by several together |
| **Stream** | All rows of one sensor in a session, in order. A device's log of exchanges, its health counters, its tags, and values computed from other streams are streams too |
| **Row** | One entry of a stream: one image, one motion reading or one block of sound. Elsewhere it is called a sample or a message |
| **File of a recording** | One of the files that a device stores during a session. A device may divide a long recording into many consecutive files, for example with a new file every minute. Such a file is often called a segment. Each one is encrypted individually ([L1](lock.md#l1-an-open-format)), and each has its own line in the list of files ([D1](record.md#d1-a-list-of-files)) |
| **Calibration** | What a reader needs to compute positions from the recordings of a device. The *intrinsics* of a camera are its image size, focal length, principal point and lens distortion. The *extrinsics* are the pose of a sensor relative to another one. A pose is a position and a rotation ([F6](record.md#f6-the-calibration-is-included)) |
| **Instant** | A moment in the real world: the event to which the timestamp of a row refers. The time of a row always refers to one named instant, for example "the shutter opened" |
| **Device clock** | The one clock inside a device that timestamps all its rows. Nothing sets it, and it never runs backwards. Nothing should steer its rate ([S2](time.md#s2-the-clock-is-never-set)) |
| **Device time** | What the device clock showed. Field `device_ns` |
| **Run** (of a clock) | The interval from one start of the device clock to the next. A restart begins a new run. Field `clock_run` |
| **Leader** | The device whose clock is the timeline of the session |
| **Follower** | Every other device of the session |
| **Leader time** | The time of a row on the leader's clock, as computed by [the arithmetic](time.md#the-arithmetic). Field `leader_ns`. What the leader's clock really showed at that instant is called the true leader time |
| **Offset** | How far the leader's clock is ahead of a follower's clock at an instant. It can be negative |
| **Exchange** | Two short messages between a follower and the leader, one in each direction, with four timestamps. Network time protocols such as NTP use the same kind of exchange |
| **Stamp** | One reading of a device's clock; a timestamp. The four stamps of an exchange are the readings taken for its two messages. A *send stamp* is read by the device that sends the message, just before the message leaves. A *receive stamp* is read by the device that receives it, just after it has arrived |
| **Own figure** | A bound on the error of a row's device time, stated by the device for each stream. The device time differs from what the device clock showed at the named instant by at most this much. Field `own_ns` |
| **Clock figure** | The frequency tolerance that a device states for its clock: a bound, in parts per million, on how much too fast or too slow it can run. It comes from the data sheet of the crystal, or from a test. Field `clock_ppm` |
| **Allowance** | A bound on the relative drift of two clocks: how fast the clocks of a follower and its leader can move apart, in parts per million. Field `allowance_ppm` |
| **Gap** | The guaranteed bound on the error of a row's leader time: the leader time differs from the true leader time of the row's instant by at most this much, while [the five conditions](time.md#the-five-conditions) hold. Field `gap_ns` |
| **Bar** | The threshold for the gap, and thus what is allowed: the largest gap that a session accepts. It is 1 millisecond unless the session names another value. Field `bar_ns` |
| **Mark** | The status flag of a row: `inside` (its gap is within the bar), `outside` (it is not) or `unknown` (nothing can be guaranteed, so no gap is given). Field `mark` |
| **Converter** | The program that creates the session file from the recordings of all devices |
| **Sign of a fault** | Evidence in a recording that cannot be there if every rule was kept: a device time that falls back, two exchanges that contradict each other, or a leader whose clock began anew ([S21](time.md#s21-signs-of-a-fault)). Field `doubtful` |
| **Session record** | The metadata of a session, in one document: devices, streams, figures, what is encrypted, and what is missing |
| **Session file** | The one file that contains all streams of a session and its session record |
| **Lock** | This standard's name for the encryption of a recording on the device, for a public key of the owner ([the lock](lock.md)). With the lock on, a device stores everything its sensors record in encrypted files. A few files that describe the recording may stay readable ([L6](lock.md#l6-what-is-encrypted)) |
| **Recipient** | The public key for which a recording is encrypted. The word comes from the `age` format. A recipient is not secret, and it can only encrypt |
| **Private key** | The key that decrypts what was encrypted for its recipient. The `age` format calls it an identity. Whoever has it can read the recording |
| **Hash** | The SHA-256 hash of a file: 32 bytes that are computed from its content. If one bit of the file changes, the hash is different |
| **Statement** | What a maker publishes about a product before claiming that it meets the standard ([C2](claims.md#c2-a-statement-comes-first)). The document on [the proof](proof.md) also uses the word in its ordinary sense, for a sentence that is proved |
| **Maker** | Whoever makes a device or a program |
| **Product** | What a maker offers under one name: one device, or several components that work together, such as a set of devices and the program that creates their session file |
| **Owner** | Whoever the recording is made for, usually the organisation or the person that ordered it. The owner decides who may decrypt it, and holds the private key or decides where it is kept. The owner need not be the person who wears the devices, nor a person who is seen in the images |
| **Operator** | The person who wears or operates the devices during a session |
| **Recording site** | The place where a session is recorded, and the people there who hold the devices: the operator, and the company for which the operator works |
| **Receiver** | Whoever takes delivery of the files for the owner, such as a server, a storage service or a computer |
| **Buyer** | Somebody who obtains recordings from an owner, for example to train a model |
| **Reference package** | The folder [`reference`](../reference/): the proof, a converter, a checker, the arithmetic in Python and in C, the test vectors and a sample session |
| **Kit** | The folder [`tools`](../tools/): [`kit.py`](../tools/kit.py), which checks a recording and helps with the tests, and [`follower.c`](../tools/follower.c), a small follower that serves as a starting point |

## Units

Three units are used throughout.

- **ns** is a nanosecond, a billionth of a second. All times in files are integer nanoseconds.
- **ms** is a millisecond, a thousandth of a second. 1 ms is 1 000 000 ns. A hand that moves at 1 metre per second moves 1 millimetre in 1 ms.
- **ppm** is parts per million. A clock with an error of 20 ppm gains or loses up to 20 microseconds every second, which is 72 ms in an hour.

The layouts also use one term from programming, **`null`**. It means that a field has no value, which is not the same as 0.

## Must, should, may

- **must**: a device or a file that does not do this does not meet the standard. A sentence such as "every row carries a time" means the same.
- **should**: to be done unless there is a good reason not to, which must then be stated.
- **may**: permitted but not required.

## The labels of the rules

Each rule has a letter and a number, and the letter indicates its subject. **S** rules concern time and belong to mutual Sync. **F** rules concern the record, **D** rules delivery and **L** rules the lock; these three belong to mutual Fusion. **U** rules are recommendations for the people who use the data. **C** rules concern the claim that a product meets the standard. **T** denotes a test.

Most rules end with two items. *Why* states what goes wrong without the rule. *Check* states how somebody else can determine whether the rule is kept.
