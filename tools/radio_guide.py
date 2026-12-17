"""Print a self-contained phone guide using the Android recognizer's exact phrases."""
import re
from html import escape
from pathlib import Path


SECTIONS = {
    'Warthog': [7, 8, 9, 10, 11, 12, 13, 26],
    'Movement': [4, 5, 14, 15, 16, 17, 18, 19, 20],
    'Combat': [23, 24, 21, 22, 25, 31],
    'Watch': [27, 28, 29, 30],
    'Radio': [1, 2, 3, 6],
}
HINTS = {
    1: 'Get an answer. The name alone also works.',
    2: 'Ask for a status report.',
    3: 'Ask where the bot is.',
    4: 'Follow you and engage visible threats. “Watch my back” also means follow.',
    5: 'Stay in place for up to 8 seconds.',
    6: 'Release your active orders. Use “get out” to leave a seat.',
    7: 'Board a stopped Warthog. Gun first, passenger second. Leaves you the wheel.',
    8: 'Take the turret only. Wait for the bot to climb aboard before driving.',
    9: 'Take the passenger seat only.',
    10: 'Take the wheel if bot driving is enabled and a driver slot is free.',
    11: 'Dismount and avoid automatic reboarding for 12 seconds.',
    12: 'Driver lets the vehicle coast to a stop. Lasts up to 30 seconds.',
    13: 'Driver resumes normal driving.',
    14: 'Come to the place you called from and wait briefly.',
    15: 'Move six units ahead of you.',
    16: 'Move ahead and left relative to your aim.',
    17: 'Move ahead and right relative to your aim.',
    18: 'Move four units behind you.',
    19: 'Aim at reachable ground nearby. Keep aiming until you hear the answer.',
    20: 'Seek shelter from an enemy spotted in the last five seconds.',
    21: 'Crouch for up to 10 seconds. You can still order movement.',
    22: 'End the crouch order.',
    23: 'Stop attacking for up to 20 seconds. Works for a gunner too.',
    24: 'End “hold fire” and let the bot choose targets again.',
    25: 'Try one reload with the current weapon on foot.',
    26: 'Right a nearby stationary, overturned Warthog. Stand close to it.',
    27: 'Stay here and face your left.',
    28: 'Stay here and face your right.',
    29: 'Stay here and face behind you. The direction stays fixed when you turn.',
    30: 'Stay here and face the direction you are looking.',
    31: 'Follow the friendly VIP for up to 15 seconds in a VIP match.',
}
PREFERRED = {5:'hold position', 10:'take the wheel', 12:'stop', 14:'regroup',
             21:'get down', 24:'weapons free', 26:'flip it', 29:'watch my six'}


def render():
    header = Path(__file__).resolve().parents[1] / 'port/android/host/radio_words.h'
    phrases = re.findall(r'\{"([a-z ]+)",(\d+)\}', header.read_text())
    groups = {i: [] for i in HINTS}
    for phrase, number in phrases:
        groups[int(number)].append(phrase)
    assert len(phrases) == len(set(p for p, _ in phrases)) == 312
    assert sorted(sum(SECTIONS.values(), [])) == sorted(HINTS)
    print("""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Halo | Bot radio v122</title>
<style>
*{box-sizing:border-box}body{background:#0a141b;color:#edf5f8;margin:0 auto;padding:22px 16px 60px;
max-width:660px;font:16px/1.45 system-ui,sans-serif}small,h2,output{font:700 13px monospace;color:#80ece3;
letter-spacing:1.4px;text-transform:uppercase}h1{margin:3px 0 7px;font-size:32px;letter-spacing:-1px}
p{margin:5px 0 12px;color:#c8d7dc}strong{color:#ffd08e}input,select{font:inherit;min-width:0;
border:1px solid #476474;background:#162936;color:white;border-radius:7px;padding:10px}
input{flex:1}input::placeholder{color:#adbfca}nav{display:flex;gap:6px;position:sticky;top:0;
padding:10px 0;background:#0a141b}h2{margin:26px 0 9px}details{border-top:1px solid #2c4856}
summary{padding:12px 0;cursor:pointer;font-weight:650;font-size:18px}summary::marker{color:#80ece3}
details p{font-size:15px}details div{color:#ffd08e;font-size:15px;padding-bottom:15px}output{letter-spacing:.3px}
</style><body><small>Halo &nbsp; / &nbsp; Android v122</small><h1>Bot radio</h1>
<p>Say a living teammate’s name first. Try <strong>“Jenkins, get on the gun.”</strong>
Wait for the reply. Tap a call for its meaning and other ways to say it.</p>
<details><summary>Host setup and tips</summary>
<p>Tell the team you’re using offline recognition. Enable Tools → Bot Radio → Listen for bot names when hosting.
Play a team match with bots and voice chat. Use push-to-talk or Open Mic.</p>
<p>Use the name on the scoreboard. An answer confirms the attempt. A blocked route, a taken seat or an objective can prevent it. Combat and movement orders are limited in Bomb Run.</p>
<p>Try “Jenkins, hold fire”, then “Jenkins, flank left”, then “Jenkins, weapons free”. Pause for each answer.</p>
</details><nav><input type="search" placeholder="Find a phrase" aria-label="Find a phrase">
<select aria-label="Category"><option value="">All calls</option>""")
    for section in SECTIONS:
        print(f'<option>{section}</option>')
    print('</select></nav><output>31 calls · 312 phrases</output>')
    for section, ids in SECTIONS.items():
        print(f'<section><h2>{section}</h2>')
        for i in ids:
            words = groups[i].copy()
            title = PREFERRED.get(i, words[0])
            words.remove(title)
            print(f'<details><summary>{escape(title.capitalize())}</summary>'
                  f'<p>{escape(HINTS[i])}</p><div>{escape(" · ".join(words))}</div></details>')
        print('</section>')
    print("""<script>
const field = document.querySelector('input'), menu = document.querySelector('select');
function filter(){
 const q = field.value.toLowerCase().replace(/[^a-z ]/g,'').trim();
 let count = 0;
 for (const section of document.querySelectorAll('section')){
  const allowed = !menu.value || section.querySelector('h2').textContent === menu.value;
  let matches = 0;
  for (const row of section.querySelectorAll('details')){
   const title = row.querySelector('summary').textContent.toLowerCase();
   const others = row.querySelector('div').textContent;
   row.hidden = !allowed || !(title.includes(q) || others.includes(q));
   if (!row.hidden) matches++;
   row.open = !!q && !row.hidden && !title.includes(q);
  }
  section.hidden = !matches;
  count += matches;
 }
 document.querySelector('output').textContent = count===31 ? '31 calls · 312 phrases' :
   count===0 ? 'No matches. Try a shorter phrase or All calls.' : count + (count===1?' call':' calls');
}
field.oninput=menu.onchange=filter;
</script></body></html>""")


if __name__ == '__main__':
    render()
