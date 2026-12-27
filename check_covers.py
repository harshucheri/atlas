#!/usr/bin/env python3
"""Check a covers index: every referenced file must exist, and flag files whose
Commons page title shares no word with the city slug for human review.
usage: check_covers.py index.json [--dir=DIR | --base=URL]
"""
import json,sys,os,re,subprocess,urllib.parse
def main():
    idx=json.load(open(sys.argv[1]))
    base=None; d=None
    for a in sys.argv[2:]:
        if a.startswith('--base='): base=a.split('=',1)[1]
        if a.startswith('--dir='): d=a.split('=',1)[1]
    missing=[]; review=[]; ok=0
    for slug,v in idx.items():
        f=v.get('f')
        if not f: continue
        if d: exists=os.path.exists(os.path.join(d,os.path.basename(f)))
        elif base:
            code=subprocess.run(['curl','-s','-o','/dev/null','-w','%{http_code}','-m','20',base.rstrip('/')+'/'+f.lstrip('/')],capture_output=True,text=True).stdout.strip()
            exists=(code=='200')
        else: exists=os.path.exists(f)
        if exists: ok+=1
        else: missing.append((slug,f))
        p=v.get('p') or ''
        if p:
            title=re.sub(r'[^a-z0-9 ]',' ',urllib.parse.unquote(p.split('File:')[-1]).replace('_',' ').lower())
            toks=[t for t in re.sub(r'[^a-z0-9 ]',' ',slug.lower()).split() if len(t)>2]
            if toks and not any(t in title for t in toks): review.append((slug,p.split('File:')[-1][:70]))
    print(f'files ok {ok}, missing {len(missing)}, needs review {len(review)}')
    for m in missing: print('  MISSING',m[0],m[1])
    for r in review: print('  REVIEW ',r[0],'<-',r[1])
    return 1 if missing else 0
if __name__=='__main__': sys.exit(main())
