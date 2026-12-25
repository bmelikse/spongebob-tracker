#!/usr/bin/env python3
"""Build calendar.ics (US premieres) and calendar-all.ics (every country) from the SpongeBob wiki.

Runs once a day from GitHub Actions (see .github/workflows/calendar.yml). People subscribe to the
published calendar.ics in Google Calendar, Apple Calendar or Outlook, so new air dates show up by themselves.
If the DISCORD_WEBHOOK environment variable is set, newly listed premieres are also posted there.
Standard library only.
"""
import datetime as dt, hashlib, json, os, re, sys, time, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

API = 'https://spongebob.fandom.com/api.php'
UA = 'SpongeBobTrackerCalendar/1.0 (daily calendar build)'
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OUT_US = os.path.join(ROOT, 'calendar.ics')
OUT_ALL = os.path.join(ROOT, 'calendar-all.ics')
SHOWS = {'Category:Episodes': 'SpongeBob SquarePants',
         'Category:The Patrick Star Show episodes': 'The Patrick Star Show',
         "Category:Kamp Koral: SpongeBob's Under Years episodes": "Kamp Koral: SpongeBob's Under Years"}
FLAGS = {'USA':'US','US':'US','UK':'UK','IRL':'Ireland','AUS':'Australia','CAN':'Canada','NZ':'New Zealand','GER':'Germany','DEU':'Germany',
         'FRA':'France','ITA':'Italy','ESP':'Spain','POL':'Poland','NLD':'Netherlands','NED':'Netherlands','BRA':'Brazil','MEX':'Mexico',
         'LA':'Latin America','LAM':'Latin America','JPN':'Japan','KOR':'Korea','ISR':'Israel','RUS':'Russia','SWE':'Sweden','NOR':'Norway',
         'DEN':'Denmark','FIN':'Finland','POR':'Portugal','PRT':'Portugal','TUR':'Turkey','GRE':'Greece','HUN':'Hungary','CZE':'Czechia',
         'ROU':'Romania','ARG':'Argentina','IND':'India','PHI':'Philippines','SA':'South Africa','ZAF':'South Africa','AUT':'Austria',
         'CHE':'Switzerland','SUI':'Switzerland','BEL':'Belgium','AFR':'Africa','ARL':'Arab world','MENA':'Middle East','IDN':'Indonesia','KZ':'Kazakhstan','CIS':'CIS','SEA':'Southeast Asia','MYS':'Malaysia','THA':'Thailand','VNM':'Vietnam','CHN':'China'}
ICONS = {'P+':'Paramount+','ITN':'iTunes','AMZ':'Amazon','YT':'YouTube','NETFLIX':'Netflix'}
MONTHS = ['january','february','march','april','may','june','july','august','september','october','november','december']
TODAY = dt.date.today()

def api(**params):
    params = {'format': 'json', 'formatversion': '2', **params}
    req = urllib.request.Request(API + '?' + urllib.parse.urlencode(params), headers={'User-Agent': UA})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.load(r)
            time.sleep(1)   # be gentle with the wiki
            return data
        except Exception:
            if attempt == 2: raise
            time.sleep(5)

def clean(t):
    t = re.sub(r'\{\{(?:Time|Flag|Icon)\|([^}|]*)[^}]*\}\}', r'\1', t)
    t = re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]', r'\1', t)
    return re.sub(r'<[^>]+>|\{\{[^}]*\}\}', '', t)

def parse_date(t):
    m = re.search(r'([A-Za-z]+)\s+(\d{1,2}),\s*(\d{4})', t)
    if not m or m.group(1).lower() not in MONTHS: return None
    return dt.date(int(m.group(3)), MONTHS.index(m.group(1).lower()) + 1, int(m.group(2)))

def releases(wikitext):
    m = re.search(r'\|\s*airdate\s*=\s*([^\n]*)', wikitext or '', re.I)
    if not m: return []
    text = re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>', '', m.group(1), flags=re.S)
    out = []
    for part in re.split(r'<br\s*/?>|\{\{SeeMore\}\}', text, flags=re.I):
        where = list(dict.fromkeys(FLAGS.get(x.strip().upper(), x.strip()) for x in re.findall(r'\{\{Flag\|([^}|]+)', part)))
        via = [ICONS.get(x.strip().upper(), '') for x in re.findall(r'\{\{Icon\|([^}|]+)', part)]
        note = re.search(r'\(([^)]+)\)\s*$', part)
        d = parse_date(clean(part))
        if d: out.append({'where': ', '.join(where) or 'Somewhere', 'via': ', '.join([v for v in via if v] + ([note.group(1)] if note else [])), 'd': d})
    return out

def us_times(page):
    try: html = api(action='parse', page=page, prop='text', section='0', redirects='1')['parse']['text']
    except Exception: return []
    m = re.search(r'U\.S\. premiere time[^<]*</h3>\s*<div[^>]*>(.*?)</div>', html, re.I | re.S)
    if not m: return []
    out = []
    for part in re.split(r'<br\s*/?>', m.group(1), flags=re.I):
        txt = re.sub(r'<[^>]+>', '', part).replace('&amp;', '&')
        t = re.search(r'(\d{1,2}):(\d{2})\s*([ap])\.?\s*m', txt, re.I)
        if t:
            h = int(t.group(1)) % 12 + (12 if t.group(3).lower() == 'p' else 0)
            v = re.search(r'\(([^)]+)\)', txt)
            out.append((h, int(t.group(2)), v.group(1) if v else ''))
    return out

def pages_in(cat):
    cont = {}
    while True:
        j = api(action='query', generator='categorymembers', gcmtitle=cat, gcmnamespace='0', gcmlimit='50',
                prop='revisions', rvprop='content', rvslots='main', **cont)
        for p in j.get('query', {}).get('pages', []):
            yield p['title'], p.get('revisions', [{}])[0].get('slots', {}).get('main', {}).get('content', '')
        if 'continue' not in j: break
        cont = j['continue']

def ics_text(t):
    return t.replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,').replace('\n', '\\n')

def fold(line):
    out = []
    while len(line.encode()) > 74:
        cut = 74
        while len(line[:cut].encode()) > 74: cut -= 1
        out.append(line[:cut]); line = ' ' + line[cut:]
    return '\r\n'.join(out + [line])

def write(path, events, name, desc_cal):
    """Write one calendar file; return the newly listed upcoming events, or None if nothing changed."""
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//SpongeBob tracker//Premieres//EN', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH',
             'X-WR-CALNAME:' + name, 'X-WR-CALDESC:' + desc_cal,
             'REFRESH-INTERVAL;VALUE=DURATION:PT12H', 'X-PUBLISHED-TTL:PT12H']
    for e in events:
        summary = f"{e['title']} premiere" + ('' if e['where'] == 'US' else f" ({e['where']})")
        desc = f"{e['show']}. Premieres in {e['where']}" + (f" on {e['via']}" if e['via'] else '') + f".\n{e['url']}"
        stamp = e['d'].strftime('%Y%m%dT000000Z')   # fixed, so the file only changes when the schedule does
        lines += ['BEGIN:VEVENT', 'UID:' + e['uid'], 'DTSTAMP:' + stamp]
        if e['start']:
            lines += ['DTSTART:' + e['start'].strftime('%Y%m%dT%H%M%SZ'), 'DTEND:' + (e['start'] + dt.timedelta(minutes=30)).strftime('%Y%m%dT%H%M%SZ')]
        else:
            lines += ['DTSTART;VALUE=DATE:' + e['d'].strftime('%Y%m%d'), 'DTEND;VALUE=DATE:' + (e['d'] + dt.timedelta(days=1)).strftime('%Y%m%d'),
                      'TRANSP:TRANSPARENT']
        lines += ['SUMMARY:' + ics_text(summary), 'DESCRIPTION:' + ics_text(desc), 'URL:' + e['url'], 'END:VEVENT']
    lines.append('END:VCALENDAR')
    new = '\r\n'.join(fold(l) for l in lines) + '\r\n'
    old = ''
    if os.path.exists(path):
        with open(path, encoding='utf-8', newline='') as f: old = f.read()
    if new == old:
        print(os.path.basename(path) + ': no changes'); return None
    old_uids = set(re.findall(r'^UID:(\S+)', old, re.M))
    fresh = [e for e in events if e['uid'] not in old_uids and e['d'] >= TODAY] if old else []
    with open(path, 'w', encoding='utf-8', newline='') as f: f.write(new)
    print(f'{os.path.basename(path)}: {len(events)} events, {len(fresh)} new')
    return fresh

def main():
    events, seen = [], set()
    for cat, show in SHOWS.items():
        for title, text in pages_in(cat):
            if title in seen: continue
            seen.add(title)
            rel = [r for r in releases(text) if r['d'] >= TODAY - dt.timedelta(days=14)]
            if not rel: continue
            ust = us_times(title) if any(r['d'] >= TODAY and 'US' in r['where'].split(', ') for r in rel) else []
            url = 'https://spongebob.fandom.com/wiki/' + urllib.parse.quote(title.replace(' ', '_'))
            for r in rel:
                uid = hashlib.sha1(f"{title}|{r['where']}|{r['d']}".encode()).hexdigest()[:20] + '@spongebob-tracker'
                ev = {'uid': uid, 'title': title, 'show': show, 'where': r['where'], 'via': r['via'], 'd': r['d'], 'url': url, 'start': None}
                if 'US' in r['where'].split(', ') and ust:
                    h, mi, via = next((x for x in ust if 'nick' in x[2].lower()), ust[0])
                    start = dt.datetime(r['d'].year, r['d'].month, r['d'].day, h, mi, tzinfo=ZoneInfo('America/New_York'))
                    ev.update(start=start.astimezone(dt.timezone.utc), via=via or r['via'])
                events.append(ev)
    events.sort(key=lambda e: (e['d'], e['title']))
    us = [e for e in events if 'US' in e['where'].split(', ')]
    write(OUT_US, us, 'SpongeBob US premieres', 'Upcoming US premieres of SpongeBob\\, The Patrick Star Show and Kamp Koral\\, from the SpongeBob wiki')
    fresh = write(OUT_ALL, events, 'SpongeBob premieres (all countries)', 'Upcoming SpongeBob\\, Patrick Star Show and Kamp Koral premieres in every country\\, from the SpongeBob wiki')
    if fresh is None: return

    hook = os.environ.get('DISCORD_WEBHOOK')
    if hook and fresh:
        msg = 'New SpongeBob air dates:\n' + '\n'.join(
            f"• **{e['title']}** ({e['show']}) — {e['where']}, {e['d'].strftime('%b %-d, %Y')}" for e in fresh[:20])
        req = urllib.request.Request(hook, data=json.dumps({'content': msg[:1900]}).encode(),
                                     headers={'Content-Type': 'application/json', 'User-Agent': UA})
        try: urllib.request.urlopen(req, timeout=30)
        except Exception as err: print('Discord post failed:', err, file=sys.stderr)

if __name__ == '__main__':
    main()
