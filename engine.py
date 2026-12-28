from datetime import datetime,timedelta
import pandas as pd
from ortools.sat.python import cp_model
def s(v): return "" if pd.isna(v) else str(v).strip()
def dt(v):
    if isinstance(v,datetime): return v
    for f in ("%Y-%m-%d %H:%M","%Y/%m/%d %H:%M","%Y-%m-%d","%Y/%m/%d","%Y年%m月%d日"):
        try:return datetime.strptime(str(v).strip(),f)
        except:pass
    return None
def tm(v):
    if isinstance(v,datetime):return v.time()
    for f in ("%H:%M","%H:%M:%S"):
        try:return datetime.strptime(str(v).strip(),f).time()
        except:pass
    return None
def quals(v):return {x.strip().upper() for x in str(v).replace("，",",").replace("、",",").replace("；",",").replace(";",",").split(",") if x.strip()}
def can(r,role):
    q=quals(r.get("qualification","")); a=set()
    if "CC" in q:a|={"CC","U1","U2"}
    if "U1" in q:a|={"U1","U2"}
    if "U2" in q:a.add("U2")
    return role in a
def build_assignments(matches,refs,teams,cfg):
    err=[];warn=[];info=[]
    if matches.empty or refs.empty:return None,{"errors":["赛程或裁判员名单为空。"],"warnings":[],"info":[]}
    rr=refs.fillna("").to_dict("records")
    rr=[r for r in rr if str(r.get("available","是")).strip().lower() not in ["false","0","否","不可用"]]
    mm=matches.fillna("").to_dict("records"); tt={s(r.team_name):r.to_dict() for _,r in teams.fillna("").iterrows()} if not teams.empty else {}
    model=cp_model.CpModel(); x={}; roles={}; times={}
    for i,m in enumerate(mm):
        d=dt(m.get("match_date")); t=tm(m.get("start_time"))
        if not d or not t:err.append(f"场序{s(m.get('match_no',i+1))}日期或时间无法识别。");continue
        start=datetime.combine(d.date(),t) if isinstance(d,datetime) else datetime.combine(d,t)
        et=tm(m.get("end_time")); end=datetime.combine(start.date(),et) if et else start+timedelta(minutes=int(cfg.get("duration",120)))
        times[i]=(start,end); n=int(m.get("referee_count") or cfg.get("default_ref_count",3))
        if n not in (2,3):err.append(f"场序{s(m.get('match_no'))}裁判人数只能为2或3。");continue
        roles[i]=["CC","U1"] if n==2 else ["CC","U1","U2"]
        for role in roles[i]:
            cand=[]
            for j,r in enumerate(rr):
                if not r.get("name") or not can(r,role):continue
                ok=True
                for key in ["team_a","team_b"]:
                    tinfo=tt.get(s(m.get(key)),{})
                    if cfg.get("avoid_province") and s(r.get("province")) and s(r.get("province"))==s(tinfo.get("province")):ok=False
                    if cfg.get("avoid_city") and s(r.get("city")) and s(r.get("city"))==s(tinfo.get("city")):ok=False
                    if cfg.get("avoid_school") and s(tinfo.get("school")) and s(r.get("graduate_school"))==s(tinfo.get("school")):ok=False
                if ok:cand.append(j)
            if not cand:err.append(f"场序{s(m.get('match_no'))}岗位{role}没有合格裁判员。")
            for j in cand:x[i,j,role]=model.NewBoolVar(f"x_{i}_{j}_{role}")
            if cand:model.Add(sum(x[i,j,role] for j in cand)==1)
        for j in range(len(rr)):
            v=[x[i,j,r] for r in roles[i] if (i,j,r) in x]
            if len(v)>1:model.Add(sum(v)<=1)
    if err:return None,{"errors":err,"warnings":warn,"info":info}
    for i,(a,b) in times.items():
        for k,(c,d) in times.items():
            if k<=i or not(a<d and c<b):continue
            for j in range(len(rr)):
                v=[x[i,j,r] for r in roles[i] if (i,j,r) in x];w=[x[k,j,r] for r in roles[k] if (k,j,r) in x]
                if v and w:model.Add(sum(v)+sum(w)<=1)
    penalties=[]
    for i,(a,b) in times.items():
        for k,(c,d) in times.items():
            if k<=i or a.date()!=c.date():continue
            gap=(c-b).total_seconds()/60 if b<=c else ((a-d).total_seconds()/60 if d<=a else 99999)
            if gap>=120:continue
            for j in range(len(rr)):
                v=[x[i,j,r] for r in roles[i] if (i,j,r) in x];w=[x[k,j,r] for r in roles[k] if (k,j,r) in x]
                if v and w:
                    z=model.NewBoolVar(f"short_{i}_{k}_{j}");model.Add(z<=sum(v));model.Add(z<=sum(w));model.Add(z>=sum(v)+sum(w)-1);penalties.append(10000*z)
    loads=[]
    for j in range(len(rr)):
        v=[x[i,j,r] for i in roles for r in roles[i] if (i,j,r) in x];z=model.NewIntVar(0,len(roles)*3,f"load{j}");model.Add(z==sum(v) if v else z==0);loads.append(z)
    mx=model.NewIntVar(0,len(roles)*3,"mx");mn=model.NewIntVar(0,len(roles)*3,"mn");model.AddMaxEquality(mx,loads);model.AddMinEquality(mn,loads);model.Minimize(sum(penalties)+(mx-mn)*100)
    solver=cp_model.CpSolver();solver.parameters.max_time_in_seconds=30;solver.parameters.num_search_workers=8
    status=solver.Solve(model)
    if status not in (cp_model.OPTIMAL,cp_model.FEASIBLE):return None,{"errors":["当前硬性约束下无法完成全部比赛编排。"],"warnings":[],"info":[]}
    out=[]
    for i,m in enumerate(mm):
        row={k:m.get(k,"") for k in ["match_no","match_date","start_time","team_a","team_b","venue","group_name","round_name"]};row["referee_count"]=len(roles[i])
        for role in ["CC","U1","U2"]:
            row[role]=""
            if role in roles[i]:
                for j in range(len(rr)):
                    if (i,j,role) in x and solver.Value(x[i,j,role]):row[role]=rr[j]["name"]
        out.append(row)
    info.append(f"已编排{len(out)}场比赛，共{sum(map(len,roles.values()))}个岗位。")
    warn.append("请人工复核120分钟休息间隔、实际比赛时长和场馆交通。")
    return pd.DataFrame(out),{"errors":[],"warnings":warn,"info":info}
