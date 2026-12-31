<p><img src="images/banner.png" width="100%" alt="mutual Sync and mutual Fusion. One shared way to record the data that robots learn from. An amber block, seen in one piece through aligned sheets of ribbed glass."></p>

An open standard. Version 0.1, by [mutual](https://mutual.solutions), a maker of recording devices.

**[Read the standard](sync-fusion-standard-v0.1.md)**. If you build a device, [How to meet the standard](how-to-meet-the-standard.md) gives the steps.

> **Are you an AI agent, or using one to build this?** Start with [`AGENTS.md`](AGENTS.md). It has the build order, the commands and the mistakes to avoid.

## What the standard does

- **mutual Sync** gives images and sensor readings a time on one timeline, and states how wrong that time can be, at most. If no such bound can be guaranteed, the image or reading is marked `unknown`.
- **mutual Fusion** puts the recordings of all devices into one open file, together with their calibration. The file shows which readings are missing and how the data were changed before they were stored, for example by compression or face blurring. It can be encrypted so that only its owner can read it.

## The problem

Robots can learn from recordings of people at work, filmed by a head camera while sensors on the hands measure motion. Such recordings can contain errors that are hard to detect:

- **Time.** Every device has its own clock. Two ordinary clocks can drift 20 ms apart in about eight minutes. The images and the hand motion then no longer match, and a model trained on such recordings can perform worse.
- **Calibration.** Depth and motion are computed from the exact lenses and camera positions of one unit. If those values are missing or wrong, the results are wrong too, and the error looks like part of the scene. A camera turned by 1 degree puts a hand 60 cm away about 1 cm beside its place. If that happens to one of two stereo cameras that sit 6 cm apart, the computed depth of the hand can be about 10 cm wrong.
- **Data quality.** A sensor can lose readings, and a camera can filter its images before it stores them. A recording can also be delivered twice. All of this is hard to detect later unless it was documented.

More data does not fix a constant timing error. In our simulation, a robot hand learned to pick a block from a moving belt. These are averages over three speeds and two runs:

![Two results from our simulation, each drawn as 100 blocks. After 2,000 recordings with clocks 20 ms apart, the robot hand lifted 47 of 100 blocks. After 20 recordings with the clocks lined up, it lifted 93 of 100.](images/results.svg)

| Training recordings | Clocks | Blocks lifted |
|---|---|---|
| 2,000 | 20 ms apart | 47 of 100 |
| 20 | lined up by the standard's rule | 93 of 100 |

With four times as much training, the 20 recordings gave 69, probably because the model learned them by heart. When the camera reported every position 1 cm beside the true one, the hand lifted 50 or 75 of 100, depending on the side. Correct recordings gave 99. These results are from the first run.

This is a simulation of a simple task. The rules have not been tested on real devices yet, and we have not measured how large calibration errors are there. See [the results](training-test/RESULTS.md) and [their limits](sync-fusion-standard-v0.1.md#114-limitations).

## Try it

You need Python 3.9 or later and nothing else.

```
python3 tools/kit.py try                                       # two simulated devices and their report card
python3 tools/kit.py try --fault set-back                      # the same, with one clock set back on the way
python3 tools/kit.py check reference/sample/device-recordings  # the report card of a sample recording
```

## Where to go next

| You want to | Read |
|---|---|
| know what the standard asks for, and why | [The standard](sync-fusion-standard-v0.1.md) |
| build a device that meets it | [How to meet the standard](how-to-meet-the-standard.md) |
| have an AI agent build it | [`AGENTS.md`](AGENTS.md) |
| order or buy recordings | [What to ask for](sync-fusion-standard-v0.1.md#33-if-you-order-recordings-or-buy-them) |
| train a model on such recordings | [Training](details/training.md) |
| see what is proved and what was tested | [The proof](details/proof.md) |
| know who wrote this, and how | [How this standard was prepared](sync-fusion-standard-v0.1.md#11-how-this-standard-was-prepared) |
| see what is still open | [Open points](details/open-points.md) |

The full text of every rule is in [`details/`](details/). The converter, checker, test cases and machine proof are in [`reference/`](reference/), and the training test is in [`training-test/`](training-test/).

## Mistakes and comments

This is a first version, and it will change. If you find a mistake, or a rule that you cannot follow, please open an issue.

## Licence

Texts and figures: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Programs, results and the sample: MIT ([`tools/LICENSE`](tools/LICENSE), [`reference/LICENSE`](reference/LICENSE), [`training-test/LICENSE`](training-test/LICENSE)). © 2026 [mutual.solutions](https://mutual.solutions).
