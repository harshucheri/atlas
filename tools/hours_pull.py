# DEPRECATED: tools/hours_pull_pids.py is the harvester. This file is kept only so an old run
# cannot silently use the day-keyed parse; it calls first_set like the current harvester does.
import json,subprocess,sys,re,time,os,urllib.parse
# 30 Dec: this file carried its own day-keyed parse, so a page with two weekday blocks
# (opening hours plus aarti or darshan timings) let the second overwrite the first. It now
# takes the first complete week through the single shared parser, and records the label list
# it parsed from, so no run of this tool can produce the old week by accident.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hours_parse import first_set
def jcli(*a,timeout=120):
    p=subprocess.run(['tools',*a],capture_output=True,text=True,timeout=timeout)
    try: return json.loads(p.stdout)
    except Exception: return {'_raw':p.stdout,'_err':p.stderr,'_rc':p.returncode}
def city_rows(slug,L,T,limit=500):
    js = ("const r=await fetch('https://raw.githubusercontent.com/harshucheri/atlas/main/data/cities/%s.json');"
          "const d=await r.json();const rows=Array.isArray(d)?d:(d.rows||[]);"
          "const sel=rows.filter(x=>!x.hours_week && !(x.hours && (typeof x.hours!=='object'||Object.keys(x.hours).length)) );"
          "return JSON.stringify(sel.slice(0,%d).map(x=>[x.name,x.kind||'',x.link||'']));") % (slug,limit)
    x=jcli('cloud_browser','execute-js','--lease-id',L,'--tab-id',str(T),'--script',js,'--json',timeout=90)
    c=x.get('content')
    if not c: return None
    try: arr=json.loads(c)
    except Exception: return None
    return [{'name':a[0],'kind':a[1],'link':a[2]} for a in arr]
FULL={'monday':'mon','tuesday':'tue','wednesday':'wed','thursday':'thu','friday':'fri','saturday':'sat','sunday':'sun'}
JS = r'''
const out={url:location.href,title:document.title,h1:(document.querySelector('h1')||{}).innerText||'',labels:[],rows:[],sent:''};
document.querySelectorAll('[aria-label]').forEach(e=>{const a=e.getAttribute('aria-label')||'';if(/^(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)/.test(a))out.labels.push(a);});
document.querySelectorAll('table tr').forEach(t=>{const s=(t.innerText||'').replace(/\n/g,' | ').trim();if(s)out.rows.push(s);});
const b=(document.body.innerText||'');const m=b.match(/(?:Open|Closed|Opens|Closes)[^\n]{0,60}/);if(m)out.sent=m[0];out.body=b.slice(0,4000);
return JSON.stringify(out);
'''
def t24(s):
    s=s.strip().upper().replace('.','')
    m=re.match(r'^(\d{1,2})(?::(\d{2}))?\s*(AM|PM)$',s)
    if not m: return None
    h=int(m.group(1)); mi=int(m.group(2) or 0); ap=m.group(3)
    if ap=='AM':
        if h==12: h=0
    else:
        if h!=12: h+=12
    return '%02d:%02d'%(h,mi)
def parse_day(t):
    """Parse a day's text into ordered ranges. Ambiguous starts (no AM/PM) are chosen
    so each range begins after the previous one ends - a second service is 17:30, not 05:30."""
    t=t.strip()
    if re.search(r'open\s*24\s*hours',t,re.I): return [['00:00','23:59']]
    if re.match(r'^closed\b',t,re.I): return []
    # split on every comma: a trailing annotation (", Holiday hours") is its own segment
    # and is dropped by the range match below instead of swallowing the day's ranges
    parts=[p.strip() for p in t.split(',')]
    rngs=[]; prev='00:00'
    for part in parts:
        m=re.match(r'^(\d{1,2}(?::\d{2})?\s*(?:AM|PM)?)\s*(?:to|–|-|—)\s*(\d{1,2}(?::\d{2})?\s*(?:AM|PM))$',part,re.I)
        if not m: continue
        s_raw=m.group(1).strip(); e_raw=m.group(2).strip()
        b=t24(e_raw)
        if not b: continue
        if re.search(r'(AM|PM)$',s_raw,re.I):
            a=t24(s_raw)
        else:
                # bare start: it shares the end's meridiem ("1 to 10:30 PM" is 13:00, not 01:00),
                # unless that puts it after the end, in which case flip 12h (overnight, "11 to 2 AM").
                end_ap=re.search(r'(AM|PM)$',e_raw,re.I).group(1).upper()
                a=t24(s_raw+' '+end_ap)
                if a is not None and a>b:
                    alt=t24(s_raw+' '+('AM' if end_ap=='PM' else 'PM'))
                    if alt is not None and alt<=b: a=alt
                if a is not None and a<prev:
                    alt=t24(s_raw+' '+('AM' if end_ap=='PM' else 'PM'))
                    if alt is not None and prev<=alt<=b: a=alt
        if a and b:
            rngs.append([a,b]); prev=b
    return rngs
def parse_labels(labels):
    week={}; raw={}
    for l in labels:
        txt=l.split(', Copy open hours')[0].strip()
        m=re.match(r'^(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s*(?:\([^)]*\))?\s*,\s*(.+)$',txt)
        if not m: continue
        d=FULL[m.group(1).lower()]; rest=re.sub(r',?\s*Hours might differ.*$','',m.group(2).strip(),flags=re.I).strip()
        raw[d]=rest; week[d]=parse_day(rest)
    return week,raw
def parse_rows(rows):
    week={}; raw={}
    for r in rows:
        m=re.match(r'^(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\s*(?:\([^)]*\))?\s*(.+)$',r)
        if not m: continue
        d=FULL[m.group(1).lower()]; rest=re.sub(r'Hours might differ.*$','',m.group(2).strip(),flags=re.I).strip()
        if not rest: continue
        raw[d]=rest; week[d]=parse_day(rest.replace('–',' to ').replace('-',' to '))
    return week,raw
slug=sys.argv[1]; kinds=sys.argv[2].split(','); limit=int(sys.argv[3]); out=sys.argv[4]
budget=float(os.environ.get('BUDGET','95'))
t0=time.time(); done=set(); tries={}
if os.path.exists(out):
    for l in open(out):
        try:
            rr=json.loads(l)
            hw=rr.get('hours_week')
            tries[rr['name']]=tries.get(rr['name'],0)+1
            if hw and any(v for v in hw.values()): done.add(rr['name'])
        except Exception: pass
acq=None
for i in range(2):
    r=jcli('cloud_browser_scheduler','acquire','--task-description','atlas hours harvest %s'%slug,'--json')
    if r.get('lease_id'): acq=r; break
    print('acquire retry',str(r)[:100]); time.sleep(6)
if not acq: print('POOLFULL'); sys.exit(0)
L=acq['lease_id']; T=acq['tab_id']
jcli('cloud_browser','navigate','--lease-id',L,'--tab-id',str(T),'--url','https://www.google.com/maps','--json')
rows=city_rows(slug,L,T)
if rows is None:
    print('SPECFETCH FAILED'); jcli('cloud_browser_scheduler','release','--lease-id',L,'--json'); sys.exit(1)
sel=[r for r in rows if r.get('kind') in kinds and r['name'] not in done and tries.get(r['name'],0)<int(os.environ.get('MAXTRIES','2'))]
print('candidates left',len(sel),'of',len(rows),'no-hour rows',flush=True)
off=int(os.environ.get('OFFSET','0'))
sel=sel[off:off+limit]
f=open(out,'a')
try:
    for i,r in enumerate(sel):
        if time.time()-t0>budget: print('BUDGET STOP after',i,flush=True); break
        q=urllib.parse.parse_qs(urllib.parse.urlparse(r.get('link','')).query)
        pid=(q.get('query_place_id') or ['NONE'])[0]
        tgt=('https://www.google.com/maps/place/?q=place_id:'+pid+'&hl=en') if pid!='NONE' else ('https://www.google.com/maps/search/'+urllib.parse.quote(r['name'])+'?hl=en')
        jcli('cloud_browser','navigate','--lease-id',L,'--tab-id',str(T),'--url',tgt,'--json')
        if pid=='NONE':
            time.sleep(1.5)
            js2="const a=[...document.querySelectorAll('a[href*=\"/maps/place/\"]')].map(x=>x.href).filter(h=>h.indexOf('/maps/place/')>0);return a[0]||'';"
            y=jcli('cloud_browser','execute-js','--lease-id',L,'--tab-id',str(T),'--script',js2,'--json')
            h=(y.get('content') or '').strip().strip('"')
            if h.startswith('http'):
                jcli('cloud_browser','navigate','--lease-id',L,'--tab-id',str(T),'--url',h,'--json')
        got=None
        time.sleep(1.0)
        try:
            jx=jcli('cloud_browser','execute-js','--lease-id',L,'--tab-id',str(T),'--script',"const bs=[...document.querySelectorAll('button,[role=button],a')];const b=bs.find(x=>/see more hours|show open hours|show hours/i.test((x.innerText||'')));if(b){b.click();return 'clicked'}return 'none';",'--json')
            if 'clicked' in str(jx.get('content','')): time.sleep(1.5)
        except Exception: pass
        for a in range(6):
            if a==2 or a==4:
                jcli('cloud_browser','execute-js','--lease-id',L,'--tab-id',str(T),'--script',"const p=document.querySelector('div[role=\"main\"]')||document.scrollingElement;if(p)p.scrollBy(0,700);window.scrollBy(0,500);return 'scrolled';",'--json')
            time.sleep(2.0)
            x=jcli('cloud_browser','execute-js','--lease-id',L,'--tab-id',str(T),'--script',JS,'--json')
            c=x.get('content')
            if not c: continue
            try: o=json.loads(c)
            except Exception: continue
            got=o
            if o.get('labels') or o.get('rows'): break
        rec={'name':r['name'],'kind':r.get('kind'),'link':r.get('link'),'pid':pid,'title':(got or {}).get('title',''),'h1':(got or {}).get('h1','')}
        _labels=(got or {}).get('labels',[])
        _week_labels,_complete=first_set(_labels)
        week,raw=parse_labels(_week_labels)
        if not week: week,raw=parse_rows((got or {}).get('rows',[]))
        rec['labels']=_labels
        rec['label_count']=len(_labels)
        rec['labels_complete']=_complete
        rec['raw']=raw
        rec['hours_week']=week if (week and any(v for v in week.values())) else None
        rec['sent']=(got or {}).get('sent','')
        body_txt=((got or {}).get('body') or '')
        if re.search(r'permanently closed',body_txt,re.I): rec['closed_flag']='permanently_closed'
        elif re.search(r'temporarily closed',body_txt,re.I): rec['closed_flag']='temporarily_closed'
        elif week and not any(v for v in week.values()): rec['closed_flag']='table_all_empty_unconfirmed'
        rec['body_len']=len((got or {}).get('h1','')) and 1 or 0
        if not rec['hours_week'] and rec['sent']: rec['hours']=rec['sent']
        f.write(json.dumps(rec,ensure_ascii=False)+'\n'); f.flush()
        print(i, r['name'][:38],'|',(got or {}).get('title','')[:34],'|',json.dumps(week)[:110],flush=True)
finally:
    f.close()
    jcli('cloud_browser','report','--lease-id',L,'--website','google.com','--outcome','success','--did','found','--json')
    jcli('cloud_browser_scheduler','release','--lease-id',L,'--json')
    print('RELEASED',L,'lines',sum(1 for _ in open(out)))
