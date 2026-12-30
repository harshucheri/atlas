import json,subprocess,sys,re,time,os,urllib.parse
names=set(t.strip() for t in os.environ.get('NAMES','').split('|') if t.strip())
def jcli(*a,timeout=120):
    p=subprocess.run(['tools',*a],capture_output=True,text=True,timeout=timeout)
    try: return json.loads(p.stdout)
    except Exception: return {'_raw':p.stdout,'_err':p.stderr,'_rc':p.returncode}
def city_rows(slug,L,T,limit=5000):
    js = ("const r=await fetch('https://raw.githubusercontent.com/harshucheri/atlas/main/data/cities/%s.json');"
          "const d=await r.json();const rows=Array.isArray(d)?d:(d.rows||[]);"
          "const AUD=%s;"
          "const KS=%s;"
          "const rr=rows.filter(x=>KS.includes(x.kind));"
          "const sel=AUD? rr.filter(x=>x.hours_week&&Object.values(x.hours_week).some(v=>v&&v.length)) : rr.filter(x=>!x.hours_week && !(x.hours && (typeof x.hours!=='object'||Object.keys(x.hours).length)) );"
          "return JSON.stringify(sel.slice(0,%d).map(x=>{const m=/query_place_id=([A-Za-z0-9_-]+)/.exec(x.link||'');const L=m?('https://www.google.com/maps/search/?api=1&query_place_id='+m[1]):'';return [x.name,x.kind||'',L,AUD?JSON.stringify(x.hours_week):'',x.link||''];}));") % (slug,'true' if os.environ.get('AUDIT')=='1' else 'false',json.dumps(os.environ.get('KS','["sight","activity"]')),limit)
    x=jcli('cloud_browser','execute-js','--lease-id',L,'--tab-id',str(T),'--script',js,'--json',timeout=90)
    c=x.get('content')
    if not c: return None
    try: arr=json.loads(c)
    except Exception: return None
    return [{'name':a[0],'kind':a[1],'link':a[2],'live':(json.loads(a[3]) if len(a)>3 and a[3] else None),'rawlink':(a[4] if len(a)>4 else a[2])} for a in arr]
import sys as _sys, os as _os
_d = _os.path.dirname(_os.path.abspath(__file__)) if '__file__' in globals() else _os.getcwd()
_sys.path.insert(0, _d)
_sys.path.insert(0, '/tmp')
from hours_parse import FULL, t24, parse_day, parse_labels, parse_rows, first_set  # single source: tools/hours_parse.py
JS = r'''
const out={url:location.href,title:document.title,h1:(document.querySelector('h1')||{}).innerText||'',labels:[],rows:[],sent:'',addr:((document.querySelector('[data-item-id="address"]')||{}).innerText||'').trim()};
document.querySelectorAll('[aria-label]').forEach(e=>{const a=e.getAttribute('aria-label')||'';if(/^(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)/.test(a))out.labels.push(a);});
document.querySelectorAll('table tr').forEach(t=>{const s=(t.innerText||'').replace(/\n/g,' | ').trim();if(s)out.rows.push(s);});
const b=(document.body.innerText||'');const m=b.match(/(?:Open|Closed|Opens|Closes)[^\n]{0,60}/);if(m)out.sent=m[0];out.body=b.slice(0,4000);out.addh=/Add hours/i.test(b);
return JSON.stringify(out);
'''



slug=sys.argv[1]; kinds=sys.argv[2].split(','); limit=int(sys.argv[3]); out=sys.argv[4]
budget=float(os.environ.get('BUDGET','95'))
t0=time.time(); done=set(); tries={}
PIDRE=re.compile(r'(?:query_place_id=|!19s|place_id:)(ChI[A-Za-z0-9_-]+)|!1s(0x[0-9a-f]+:0x[0-9a-f]+)')
def pidof(r):
    mm=PIDRE.search(r.get('link') or '')
    return (mm.group(1) or mm.group(2)) if mm else r['name']
if os.path.exists(out):
    for l in open(out):
        try:
            rr=json.loads(l)
            hw=rr.get('hours_week')
            if isinstance(hw,str):
                try: hw=__import__('ast').literal_eval(hw)
                except Exception: hw=None
            kk=rr.get('pid') if rr.get('pid') and rr.get('pid')!='NONE' else rr['name']
            tries[kk]=tries.get(kk,0)+1
            if os.environ.get('AUDIT')=='1':
                done.add(kk); done.add(rr.get('name'))
            elif isinstance(hw,dict) and any(hw.values()): done.add(kk)
        except Exception: pass
acq=None
for i in range(2):
    r=jcli('cloud_browser_scheduler','acquire','--task-description','atlas hours harvest %s'%slug,'--json')
    if r.get('lease_id'): acq=r; break
    print('acquire retry',str(r)[:100]); time.sleep(6)
if not acq: print('POOLFULL'); sys.exit(0)
L=acq['lease_id']; T=acq['tab_id']
jcli('cloud_browser','navigate','--lease-id',L,'--tab-id',str(T),'--url','https://raw.githubusercontent.com/harshucheri/atlas/main/data/cities/index.json','--json')
rows=city_rows(slug,L,T)
if rows is None:
    print('SPECFETCH FAILED'); jcli('cloud_browser_scheduler','release','--lease-id',L,'--json'); sys.exit(1)
if os.environ.get('AUDIT')=='1':
    def score(r):
        hw=r.get('live') or {}; s=0
        for rs in hw.values():
            if not rs: continue
            if len(rs)>1: s+=2
            if any(b<a for a,b in rs): s+=2
            if rs and rs[0][0]=='00:00' and rs[0][1]=='23:59': s+=2
            if any(a<'12:00' for a,b in rs): s+=1
        return s
    sel=[r for r in rows if r['name'] not in done and tries.get(r['name'],0)<1]
    if names: sel=[r for r in sel if r['name'] in names]
    if os.environ.get('ONLY24')=='1':
        sel=[r for r in sel if r.get('live') and any(r['live'].values()) and all(v==[['00:00','24:00']] for v in r['live'].values() if v)]
    if os.environ.get('ONLYWORSHIP')=='1':
        import re as _re
        W=_re.compile(r'temple|mosque|masjid|church|mandir|devasthan|kshetra|ashram|shrine|dargah|jamia|synagogue|basilica|cathedral|swamy|swami|math',_re.I)
        sel=[r for r in sel if W.search(r['name'] or '')]
    sel.sort(key=score,reverse=True)
else:
    sel=[r for r in rows if r.get('kind') in kinds and pidof(r) not in done and tries.get(pidof(r),0)<int(os.environ.get('MAXTRIES','2'))]
    if names: sel=[r for r in sel if r['name'] in names]
if os.environ.get('MAPSONLY')=='1':
    sel=[r for r in sel if 'google.com/maps' in ((r.get('rawlink') or r.get('link')) or '')]
targets=set(t for t in os.environ.get('TARGETS','').split(',') if t)
if targets:
    sel=[r for r in sel if any(t in (r.get('link') or '') for t in targets)]
print('candidates left',len(sel),'of',len(rows),'no-hour rows',flush=True)
off=int(os.environ.get('OFFSET','0'))
sel=sel[off:off+limit]
f=open(out,'a')
try:
    for i,r in enumerate(sel):
        if time.time()-t0>budget: print('BUDGET STOP after',i,flush=True); break
        q=urllib.parse.parse_qs(urllib.parse.urlparse(r.get('link','')).query)
        pid=pidof(r)
        cc=os.environ.get('COUNTRY',''); cy=os.environ.get('CITY','')
        tail=', '.join([x for x in (cy,cc) if x])
        qname=r['name'] + ((', '+tail) if tail else '')
        isid=bool(re.match(r'^(ChI[A-Za-z0-9_-]+|0x[0-9a-f]+:0x[0-9a-f]+)$', pid or ''))
        tgt=('https://www.google.com/maps/place/?q=place_id:'+pid+'&hl=en') if isid else ('https://www.google.com/maps/search/'+urllib.parse.quote(qname)+'?hl=en')
        jcli('cloud_browser','navigate','--lease-id',L,'--tab-id',str(T),'--url',tgt,'--json')
        if not isid:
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
        rec={'name':r['name'],'kind':r.get('kind'),'link':r.get('link'),'pid':pidof(r),'live':r.get('live'),'title':(got or {}).get('title',''),'h1':(got or {}).get('h1','')}
        _labels=(got or {}).get('labels',[])
        _sub,_complete=first_set(_labels)
        week,raw=parse_labels(_sub)
        if not week: week,raw=parse_rows((got or {}).get('rows',[]))
        rec['raw']=raw
        rec['hours_week']=week if (week and any(v for v in week.values())) else None
        rec['sent']=(got or {}).get('sent','')
        rec['add_hours']=bool((got or {}).get('addh'))
        rec['labels']=_labels
        rec['label_count']=len(_labels)
        rec['labels_complete']=_complete
        rec['addr']=(got or {}).get('addr','')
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
