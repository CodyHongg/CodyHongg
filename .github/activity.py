"""Render an SVG calendar and two cards using only public GitHub data."""
import json
import subprocess
from datetime import date
from pathlib import Path
from itertools import groupby
from xml.etree import ElementTree as ET

query = """
query {
  user(login: "CodyHongg") {
    repositories(first: 1, privacy: PUBLIC, ownerAffiliations: OWNER, isFork: false) { totalCount }
    contributionsCollection {
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""
data = json.loads(subprocess.check_output(['gh','api','graphql','-f','query='+query]))['data']['user']
collection = data['contributionsCollection']
if collection['restrictedContributionsCount']:
    raise ValueError('Refusing to display restricted contributions')
calendar = collection['contributionCalendar']
weeks = calendar['weeks']
days = [d for week in weeks for d in week['contributionDays']]
assert all((date.fromisoformat(b['date'])-date.fromisoformat(a['date'])).days == 1
           for a,b in zip(days,days[1:]))
counts = [d['contributionCount'] for d in days]
assert sum(counts) == calendar['totalContributions']
active = sum(bool(n) for n in counts)
longest = max((len(list(group)) for yes,group in groupby(counts, bool) if yes),default=0)
folder = Path('rendered')
folder.mkdir(exist_ok=True)
pink,cyan = '#ff709d','#65f4ff'

def write(name,w,h,desc,inner):
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">
<title>{desc}</title>
<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="16" fill="#091426" stroke="#263956"/>
<g font-family="Arial,sans-serif">{inner}</g></svg>'''
    ET.fromstring(svg)
    (folder/(name+'.svg')).write_text(svg+'\n')

def card(name,heading,color,pairs):
    parts = [f'<circle cx="23" cy="25" r="4" fill="{color}"/><text x="36" y="30" font-size="14" letter-spacing="1.5" font-weight="700" fill="{color}">{heading}</text>']
    for x,(value,label) in zip([20,176],pairs):
        parts.append(f'<text x="{x}" y="77" font-size="35" fill="#f2f7ff" font-weight="700">{value}</text><text x="{x}" y="103" font-size="15" fill="#b5cce4">{label}</text>')
    write(name,336,124,heading+' / '+', '.join(f'{n} {k}' for n,k in pairs),''.join(parts))

card('activity','GITHUB',cyan,[(data['repositories']['totalCount'],'Public repos'),(sum(counts),'Contributions')])
card('streak','RHYTHM',pink,[(active,'Active days'),(longest,'Best streak (days)')])

# Start at the right edge and visit active days newest first. On the return
# journey the snake swims through the lower rows so the loop is seamless.
points = [(len(weeks)-1,6)]
eaten = {}
def move(x,y):
    a,b = points[-1]
    while (a,b)!=(x,y):
        a += (x>a)-(a>x)
        b += (y>b)-(b>y)
        points.append((a,b))
for x in reversed(range(len(weeks))):
    for d in reversed(weeks[x]['contributionDays']):
        if d['contributionCount']:
            y = (date.fromisoformat(d['date']).weekday()+1)%7
            move(x,y)
            eaten[x,y] = len(points)-1
move(0,0)
for x in range(0,len(weeks),6):
    move(x,6 if x%12==0 else 3)
move(len(weeks)-1,6)
duration = max(12,round(.115*len(points)))
def coord(x,y):
    return 22+15*x,21+15*y
grid = []
for x,w in enumerate(weeks):
    for d in w['contributionDays']:
        y = (date.fromisoformat(d['date']).weekday()+1)%7
        a,b = coord(x,y)
        count=d['contributionCount']
        color=('#192f4b','#197c99','#20bbcd','#66eff7','#ff7299')[min(4,count)]
        effect=''
        if count:
            t=max(.005,eaten[x,y]/(len(points)-1))
            effect=f'<animate attributeName="opacity" values="1;1;0.12;0.12;1" keyTimes="0;{t:.5f};{t+.001:.5f};.96;1" dur="{duration}s" repeatCount="indefinite"/>'
        grid.append(f'<rect x="{a-6}" y="{b-6}" width="12" height="12" rx="3" fill="{color}">{effect}</rect>')
width=15*len(weeks)+29
dates=days[0]['date']+' — '+days[-1]['date']
static = ET.fromstring('<g>'+''.join(grid)+'</g>')
for cell in static:
    cell[:] = []
write('calendar',width,132,dates,ET.tostring(static, encoding='unicode'))
snake=[]
for i in reversed(range(9)):
    path=points[:-1]
    path=path[-i:]+path[:-i] if i else path
    positions=';'.join('%d %d'%coord(*point) for point in path+[path[0]])
    node=f'<circle r="{7.3-i*.49}" fill="{pink if i==0 else cyan}" opacity="{1-i*.073}"/>'
    if i==0:
        node+='<circle cx="-2.8" cy="-2" r="1.4"/><circle cx="2.8" cy="-2" r="1.4"/>'
    snake.append(f'<g>{node}<animateTransform attributeName="transform" type="translate" dur="{duration}s" repeatCount="indefinite" values="{positions}"/></g>')
write('snake',width,132,'Contribution snake / '+dates,''.join(grid+snake))
print(dates, sum(counts), 'contributions', active, 'active days')
