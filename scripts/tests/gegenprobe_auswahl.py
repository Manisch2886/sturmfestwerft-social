import sys, importlib.util, json
from datetime import datetime, timedelta, timezone
def load(p):
    s=importlib.util.spec_from_file_location("m",p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
neu=load(__import__("os").path.join(__import__("os").path.dirname(__file__),"..","social_post.py"))
T=lambda h,m=0,d=17: datetime(2026,12,d,h,m,tzinfo=timezone.utc)
def job(t): return {"termin":t.isoformat()}
def lauf(jobs, start, n, step=15):
    """simuliert n Läufe; liefert Ausgabezeiten"""
    led={"letzte":None,"termine":[]}; bek=set(); out=[]
    for i in range(n):
        now=start+timedelta(minutes=step*i)
        w,v,d=neu.auswahl(jobs,now,bek,led)
        for x in v: bek.add(x)
        if w:
            bek.add(w[0]); led["letzte"]=now.isoformat(); led["termine"].append(w[1]["termin"]); out.append((w[0],now.strftime("%d.%H:%M")))
    return out
def alt(jobs,start,n,step=15):
    bek=set(); out=[]
    for i in range(n):
        now=start+timedelta(minutes=step*i)
        for name,j in jobs:
            if name in bek or datetime.fromisoformat(j["termin"])>now: continue
            bek.add(name); out.append((name,now.strftime("%d.%H:%M"))); break
    return out
rück=[(f"0{i}.json",job(T(17,30,13+i))) for i in range(4)]       # vier überfällige Dateien
print("1 Rückstand alt :",len(alt(rück,T(17,30,17),8)),"Ausgaben in 2 h")
print("1 Rückstand neu :",lauf(rück,T(17,30,17),8))
dp=[("a.json",job(T(18,30))),("b.json",job(T(18,30)))]            # zwei Dateien, ein Termin
print("2 Doppel alt    :",len(alt(dp,T(18,30),8)))
print("2 Doppel neu    :",lauf(dp,T(18,30),8))
tag=[("m.json",job(T(18,30,18))),("n.json",job(T(18,30,19)))]      # zwei Termine, 24 h Abstand
print("3 Regeltakt neu :",lauf(tag,T(18,30,18),24*4+4))
nah=[("x.json",job(T(18,30,18))),("y.json",job(T(23,0,18)))]       # Abstand 4,5 h
print("4 Mindestabst.  :",lauf(nah,T(18,30,18),30))
print("5 genau 45 min  :",lauf([("g.json",job(T(18,0)))],T(18,45),1))
print("6 45min+1s alt  :",lauf([("g.json",job(T(18,0)))],T(18,46),1))
