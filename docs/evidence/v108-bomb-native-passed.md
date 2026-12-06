# v108 native planting evidence

Source: `45dc2822ee99523a2191893b6410aee63e957224`
Run: https://github.com/PhishyOne/Halo-OpenCE-Android/actions/runs/47669482784

The StageKit fixture arranges the carrier position and sends raw controller X.
The bot fixture sends no X. These are engine logic checks on authored empty assets;
physical phone rendering, full bot travel routes and group hotspot acceptance remain unverified.

## a

```text
halo-linux: bomb: A/B sites validated for both defending teams
halo-linux: bomb: opening carrier slot 0 (player), chosen from 1 attackers
halo-linux: bomb: skull equipped to carrier unit -496041984 in third slot
halo-linux: network test: bomb fixture bomb-plant-a carrier 0 at 30.00 0.00 0.20 tick 91
halo-linux: bomb: slot 0 input skull-not-selected tick 91 current=-1 desired=-1 request=2 held=1
halo-linux: bomb: slot 0 input eligible tick 92 current=2 desired=2 request=2 held=1
halo-linux: bomb: slot 0 began planting (five seconds) tick 92
halo-linux: bomb: slot 0 planting progress 30/150 tick 121
halo-linux: bomb: slot 0 planting progress 60/150 tick 151
halo-linux: bomb: slot 0 planting progress 90/150 tick 181
halo-linux: bomb: slot 0 planting progress 120/150 tick 211
halo-linux: bomb: slot 0 planting progress 150/150 tick 241
halo-linux: bomb: planted at site A in round 1
```

## b

```text
halo-linux: bomb: A/B sites validated for both defending teams
halo-linux: bomb: opening carrier slot 0 (player), chosen from 1 attackers
halo-linux: bomb: skull equipped to carrier unit -496041984 in third slot
halo-linux: network test: bomb fixture bomb-plant-b carrier 0 at 30.00 -24.00 0.00 tick 91
halo-linux: bomb: slot 0 input skull-not-selected tick 91 current=-1 desired=-1 request=2 held=1
halo-linux: bomb: slot 0 input eligible tick 92 current=2 desired=2 request=2 held=1
halo-linux: bomb: slot 0 began planting (five seconds) tick 92
halo-linux: bomb: slot 0 planting progress 30/150 tick 121
halo-linux: bomb: slot 0 planting progress 60/150 tick 151
halo-linux: bomb: slot 0 planting progress 90/150 tick 181
halo-linux: bomb: slot 0 planting progress 120/150 tick 211
halo-linux: bomb: slot 0 planting progress 150/150 tick 241
halo-linux: bomb: planted at site B in round 1
```

## a-release

```text
halo-linux: bomb: A/B sites validated for both defending teams
halo-linux: bomb: opening carrier slot 0 (player), chosen from 1 attackers
halo-linux: bomb: skull equipped to carrier unit -496041984 in third slot
halo-linux: network test: bomb fixture bomb-plant-a-release carrier 0 at 30.00 0.00 0.20 tick 91
halo-linux: bomb: slot 0 input skull-not-selected tick 91 current=-1 desired=-1 request=2 held=1
halo-linux: bomb: slot 0 input eligible tick 92 current=2 desired=2 request=2 held=1
halo-linux: bomb: slot 0 began planting (five seconds) tick 92
halo-linux: bomb: slot 0 planting progress 30/150 tick 121
halo-linux: bomb: slot 0 planting progress 60/150 tick 151
halo-linux: bomb: slot 0 planting progress 90/150 tick 181
halo-linux: bomb: slot 0 input released tick 182 current=2 desired=2 request=2 held=0
halo-linux: bomb: slot 0 cancelled planting at 90/150 tick 182 reason=released input-age=0 current=2 desired=2
halo-linux: bomb: slot 0 input eligible tick 211 current=2 desired=2 request=2 held=1
halo-linux: bomb: slot 0 began planting (five seconds) tick 211
halo-linux: bomb: slot 0 planting progress 30/150 tick 240
halo-linux: bomb: slot 0 planting progress 60/150 tick 270
halo-linux: bomb: slot 0 planting progress 90/150 tick 300
halo-linux: bomb: slot 0 planting progress 120/150 tick 330
halo-linux: bomb: slot 0 planting progress 150/150 tick 360
halo-linux: bomb: planted at site A in round 1
```

## a-leave

```text
halo-linux: bomb: A/B sites validated for both defending teams
halo-linux: bomb: opening carrier slot 0 (player), chosen from 1 attackers
halo-linux: bomb: skull equipped to carrier unit -496041984 in third slot
halo-linux: network test: bomb fixture bomb-plant-a-leave carrier 0 at 30.00 0.00 0.20 tick 91
halo-linux: bomb: slot 0 input skull-not-selected tick 91 current=-1 desired=-1 request=2 held=1
halo-linux: bomb: slot 0 input eligible tick 92 current=2 desired=2 request=2 held=1
halo-linux: bomb: slot 0 began planting (five seconds) tick 92
halo-linux: bomb: slot 0 planting progress 30/150 tick 121
halo-linux: bomb: slot 0 planting progress 60/150 tick 151
halo-linux: bomb: slot 0 cancelled planting at 89/150 tick 181 reason=left-site input-age=0 current=2 desired=2
```

## bot

```text
halo-linux: bomb: A/B sites validated for both defending teams
halo-linux: bomb: opening carrier slot 1 (bot), chosen from 1 attackers
halo-linux: bomb: skull equipped to carrier unit -495976447 in third slot
halo-linux: network test: bomb fixture bomb-plant-bot carrier 1 at 30.00 -24.00 0.00 tick 91
halo-linux: bomb: slot 1 input skull-not-selected tick 91 current=-1 desired=-1 request=2 held=1
halo-linux: bomb: slot 1 input eligible tick 92 current=2 desired=2 request=2 held=1
halo-linux: bomb: slot 1 began planting (five seconds) tick 92
halo-linux: bomb: slot 1 planting progress 30/150 tick 121
halo-linux: bomb: slot 1 planting progress 60/150 tick 151
halo-linux: bomb: slot 1 planting progress 90/150 tick 181
halo-linux: bomb: slot 1 planting progress 120/150 tick 211
halo-linux: bomb: slot 1 planting progress 150/150 tick 241
halo-linux: bomb: planted at site B in round 1
```
