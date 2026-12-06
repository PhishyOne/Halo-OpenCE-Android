# Original planting failure

These logs use StageKit authored empty assets.

```text
Source: fe5a9fe9419b58b6dfa9cd52eafb2019c3d9bbda
Actions: 47666314459, native Linux release, StageKit authored map
Raw controller X held continuously; bot fixture sends no X.

CASE test_real_plant_a_release_0
halo-linux: bomb: A/B sites validated for both defending teams
halo-linux: bomb: opening carrier slot 0 ((null)), chosen from 4517679 attackers
halo-linux: bomb: skull equipped to carrier unit -496041984 in third slot
halo-linux: network test: bomb fixture bomb-plant-a-release carrier 0 at 30.00 0.00 0.20 tick 91
halo-linux: bomb: slot 0 input skull-not-selected tick 91 current=-1 desired=-1 request=2 held=1
halo-linux: bomb: slot 0 input released tick 92 current=2 desired=2 request=2 held=0
halo-linux: bomb: slot 0 input eligible tick 211 current=2 desired=2 request=2 held=1
halo-linux: bomb: slot 0 began planting (five seconds)
halo-linux: bomb: slot 0 input released tick 212 current=2 desired=2 request=2 held=0
halo-linux: bomb: slot 0 cancelled planting at 1/150 tick 212 reason=released input-age=0 current=2 desired=2

CASE test_real_plant_bot_0
halo-linux: bomb: A/B sites validated for both defending teams
halo-linux: bomb: opening carrier slot 1 ((null)), chosen from 4345027 attackers
halo-linux: bomb: skull equipped to carrier unit -495976447 in third slot
halo-linux: network test: bomb fixture bomb-plant-bot carrier 1 at 30.00 -24.00 0.00 tick 91
halo-linux: bomb: slot 1 input skull-not-selected tick 91 current=-1 desired=-1 request=2 held=1
halo-linux: bomb: slot 1 input eligible tick 92 current=2 desired=2 request=2 held=1
halo-linux: bomb: slot 1 began planting (five seconds)
halo-linux: bomb: slot 1 planting progress 30/150 tick 121
halo-linux: bomb: slot 1 planting progress 60/150 tick 151
halo-linux: bomb: slot 1 planting progress 90/150 tick 181
halo-linux: bomb: slot 1 planting progress 120/150 tick 211
halo-linux: bomb: slot 1 planting progress 150/150 tick 241
halo-linux: bomb: planted at site B in round 1
12.06.26 15:28:59  EXCEPTION assert in c:\halo\SOURCE\objects\objects.c,#829: !weapon_is_flag(object_index) || infection_can_delete_skull(object_index) (release build)
12.06.26 15:28:59  EXCEPTION assert in c:\halo\SOURCE\items\weapons.c,#234: !weapon_is_flag(weapon_index) || infection_can_delete_skull(weapon_index) (release build)

```
