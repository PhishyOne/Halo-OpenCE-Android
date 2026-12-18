"""Print a self-contained phone guide using the Android recognizer's exact phrases."""
import re
from html import escape
from pathlib import Path


SECTIONS = {
    'Squad': [32, 33, 34, 35, 36, 37],
    'Warthog': [7, 8, 9, 10, 11, 12, 13, 26],
    'Movement': [4, 5, 14, 15, 16, 17, 18, 19, 20],
    'Combat': [23, 24, 21, 22, 25, 31],
    'Watch': [27, 28, 29, 30],
    'Radio': [1, 2, 3, 6],
}
HINTS = {
    32: 'Add this teammate to your squad for the match. Give a separate movement order when ready.',
    33: 'Release this member and clear your orders for them. Other members stay assigned.',
    34: 'Ask this teammate whether they are in your squad.',
    35: 'Move to separate spots around where you called. Members try to stay there for up to 15 seconds.',
    36: 'Take separate defensive positions around your location when you called. Lasts up to 30 seconds.',
    37: 'Clear your whole squad, including members waiting to respawn. Occupied seats stay occupied.',
    1: 'Get an answer. The name alone also works.',
    2: 'Ask for a status report.',
    3: 'Ask where the bot is.',
    4: 'Follow until dismissed, redirected, separated by a death or needed for an objective. This does not change membership.',
    5: 'Stay in place for up to 8 seconds.',
    6: 'Cancel orders and keep the roster. Use “get out” to leave a seat.',
    7: 'Board a stopped Warthog. Gun first, passenger second. Leaves you the wheel. Extra members stay on foot.',
    8: 'Take the turret only. Wait for the bot to climb aboard before driving.',
    9: 'Take the passenger seat only.',
    10: 'Use a name or say “Squad, drive” near a Warthog. One member takes the wheel. A driver already seated resumes driving.',
    11: 'Dismount and avoid automatic reboarding for 12 seconds.',
    12: 'Driver lets the vehicle coast to a stop. Lasts up to 30 seconds.',
    13: 'Driver resumes normal driving.',
    14: 'Come to the place you called from and wait briefly.',
    15: 'Move six units ahead of you.',
    16: 'Move ahead and left relative to your aim.',
    17: 'Move ahead and right relative to your aim.',
    18: 'Move four units behind you.',
    19: 'Aim at reachable ground and hold aim for the reply. On foot the bot moves to the mark. A Warthog driver steers toward it. Use “come here” to regroup on foot instead.',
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
GROUP = {1, 4, 5, 6, 7, 10, *range(11, 26), *range(27, 32), 35, 36, 37}
PREFERRED = {32:'join my squad', 19:'go here', 36:'defend this position', 5:'hold position', 10:'take the wheel', 12:'stop', 14:'regroup',
             21:'get down', 24:'weapons free', 26:'flip it', 29:'watch my six'}


def render():
    header = Path(__file__).resolve().parents[1] / 'port/android/host/radio_words.h'
    named = dict(zip(('RADIO_JOIN', 'RADIO_LEAVE', 'RADIO_MEMBER', 'RADIO_SPREAD',
                      'RADIO_DEFEND', 'RADIO_DISBAND'), range(32, 38)))
    phrases = re.findall(r'\{"([a-z ]+)",(\d+|RADIO_[A-Z]+)\}', header.read_text())
    groups = {i: [] for i in HINTS}
    for phrase, number in phrases:
        groups[int(number) if number.isdigit() else named[number]].append(phrase)
    assert len(phrases) == len(set(p for p, _ in phrases)) == 360
    assert sorted(sum(SECTIONS.values(), [])) == sorted(HINTS)
    print("""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Halo | Bot radio v128</title>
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
em{display:block;font:500 13px system-ui;color:#80ece3;padding:4px 0 0 18px}
aside{border-left:3px solid #80ece3;padding:3px 12px;background:#132630}
aside p{margin:7px 0}select{max-width:40%}nav{z-index:1}
</style><body><small>Halo &nbsp; / &nbsp; Android v128</small><h1>Bot radio</h1>
<aside><p><strong>“Jenkins, join my squad.”</strong> Wait for his reply.
Then say <strong>“Johnson, join my squad.”</strong></p>
<p><strong>“Squad, form up.”</strong> Both follow. One answers.</p>
<p>“Squad, drive” picks one driver. After boarding, aim and say “Jenkins, go here” using the driver’s name.</p></aside>
<p>Tap a call for details and other ways to say it. Use a living teammate’s scoreboard name in place of Jenkins.</p>
<details><summary>Host setup and tips</summary>
<p>Tell the team you’re using offline recognition. Enable Tools → Bot Radio → Listen for bot names when hosting.
Play a team match with bots and voice chat. Use push-to-talk or Open Mic.</p>
<p>Use the name on the scoreboard. An answer confirms the attempt. A blocked route, a taken seat or an objective can prevent it. Combat and movement orders are limited in Bomb Run.</p>
<p>Each player has one squad. Assignments last through respawns in the same match. Call “Squad, form up” again after a death. Teammates can only belong to one player at a time.</p>
</details><nav><input type="search" placeholder="Find a phrase" aria-label="Find a phrase">
<select aria-label="Category"><option value="">All calls</option>""")
    for section in SECTIONS:
        print(f'<option>{section}</option>')
    print('</select></nav><output>37 calls · 360 phrases</output>')
    print('<p><label><input id="group" type="checkbox"> Show only orders you can give the squad</label></p>')
    for section, ids in SECTIONS.items():
        print(f'<section><h2>{section}</h2>')
        for i in ids:
            words = groups[i].copy()
            title = PREFERRED.get(i, words[0])
            words.remove(title)
            squad = i in GROUP
            label = ('Squad only' if i >= 35 else 'Name or squad' if squad else 'Name only')
            example = 'Squad' if i >= 35 else 'Jenkins'
            print(f'<details data-group="{int(squad)}"><summary>{escape(title.capitalize())}<em>{label}</em></summary>'
                  f'<p><strong>“{example}, {escape(title)}.”</strong></p>'
                  f'<p>{escape(HINTS[i])}</p><div>{escape(" · ".join(words))}</div></details>')
        print('</section>')
    print("""<script>
const field = document.querySelector('input'), menu = document.querySelector('select');
function filter(){
 const raw = field.value.toLowerCase().replace(/[^a-z ]/g,'').trim();
 const groupOnly = document.querySelector('#group').checked || raw === 'squad' ||
     (raw.startsWith('squad ') && raw !== 'squad status');
 const nameOnly = /^(jenkins|johnson) +/.test(raw);
 const q = raw === 'squad' ? '' : raw === 'squad status' ? raw : raw.replace(/^(squad|jenkins|johnson) +/,'');
 let count = 0;
 for (const section of document.querySelectorAll('section')){
  const allowed = !menu.value || section.querySelector('h2').textContent === menu.value;
  let matches = 0;
  for (const row of section.querySelectorAll('details')){
   const title = row.querySelector('summary').firstChild.textContent.toLowerCase();
   const others = row.querySelector('div').textContent;
   row.hidden = !allowed || (nameOnly && row.querySelector('em').textContent==='Squad only') ||
       (groupOnly && row.dataset.group!=="1") || !(title.includes(q) || others.includes(q));
   if (!row.hidden) matches++;
   row.open = !!q && !row.hidden && !title.includes(q);
  }
  section.hidden = !matches;
  count += matches;
 }
 document.querySelector('output').textContent = count===37 ? '37 calls · 360 phrases' :
   count===0 ? 'No matches. Try All calls or clear the filters.' : count + (count===1?' call':' calls');
}
field.oninput=menu.onchange=document.querySelector('#group').onchange=filter;
</script></body></html>""")


if __name__ == '__main__':
    render()
