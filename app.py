import io,os,json,sqlite3
from pathlib import Path
import pandas as pd
import streamlit as st
from engine import build_assignments
from importer import normalize_referee_columns,normalize_team_columns,normalize_match_columns,ocr_image
st.set_page_config(page_title="篮球裁判员智能编排系统",page_icon="🏀",layout="wide")
DATA=Path(os.environ.get("BASKETBALL_REFEREE_DATA_DIR",Path(__file__).resolve().parent/"data"));DATA.mkdir(parents=True,exist_ok=True);DB=DATA/"referee_v1.db"
TABLES=["referees","teams","matches","assignments","settings"]
def con():
 c=sqlite3.connect(DB)
 for t in TABLES:c.execute(f'CREATE TABLE IF NOT EXISTS "{t}" (payload TEXT NOT NULL)')
 c.commit();return c
def load(n):
 c=con();rows=c.execute(f'SELECT payload FROM "{n}"').fetchall();c.close();return pd.DataFrame([json.loads(x[0]) for x in rows])
def save(n,df):
 c=con();c.execute(f'DELETE FROM "{n}"')
 for row in df.to_dict("records"):
  clean={k:("" if pd.isna(v) else v.isoformat() if hasattr(v,"isoformat") else v.item() if hasattr(v,"item") else v) for k,v in row.items()}
  c.execute(f'INSERT INTO "{n}" VALUES (?)',(json.dumps(clean,ensure_ascii=False,default=str),))
 c.commit();c.close()
def cfgload():
 c=con();r=c.execute("SELECT payload FROM settings LIMIT 1").fetchone();c.close();return json.loads(r[0]) if r else {}
def cfgsave(v):
 c=con();c.execute("DELETE FROM settings");c.execute("INSERT INTO settings VALUES (?)",(json.dumps(v,ensure_ascii=False),));c.commit();c.close()
def xlsx(df,sheet):
 b=io.BytesIO()
 with pd.ExcelWriter(b,engine="openpyxl") as w:df.to_excel(w,index=False,sheet_name=sheet)
 return b.getvalue()
st.title("🏀 篮球裁判员智能编排系统")
st.caption("V1.0 · Windows本地便携版")
page=st.sidebar.radio("功能导航",["工作台","裁判员库","球队库","赛程导入","赛事设置","自动编排","结果导出"])
if page=="工作台":
 r,t,m,a=[load(n) for n in ["referees","teams","matches","assignments"]];cols=st.columns(4)
 for c,label,val in zip(cols,["裁判员","球队","比赛","已安排岗位"],[len(r),len(t),len(m),len(a)]):c.metric(label,val)
 st.markdown("使用顺序：导入裁判员 → 导入球队 → 导入赛程 → 设置回避规则 → 自动编排 → 导出。")
 st.info(f"数据库：{DB}")
elif page in ["裁判员库","球队库"]:
 kind="referees" if page=="裁判员库" else "teams";normal=normalize_referee_columns if kind=="referees" else normalize_team_columns
 df=load(kind);up=st.file_uploader("导入Excel",type=["xlsx","xls"],key=kind)
 if up:
  x=pd.ExcelFile(up);sheet=st.selectbox("选择工作表",x.sheet_names,key=kind+"sheet");prev=normal(pd.read_excel(x,sheet_name=sheet));edit=st.data_editor(prev,num_rows="dynamic",use_container_width=True,key=kind+"prev")
  if st.button("确认导入"+page):
   merged=pd.concat([df,edit],ignore_index=True)
   key="name" if kind=="referees" else "team_name"
   save(kind,merged.drop_duplicates(key,keep="last"));st.rerun()
 if df.empty:df=pd.DataFrame(columns=["name","gender","province","city","graduate_school","qualification","available","remarks"] if kind=="referees" else ["team_name","province","city","school","gender"])
 edit=st.data_editor(df,num_rows="dynamic",use_container_width=True,key=kind+"edit")
 if st.button("保存"+page):save(kind,edit);st.success("已保存")
elif page=="赛程导入":
 up=st.file_uploader("上传赛程Excel或图片",type=["xlsx","xls","png","jpg","jpeg","webp"])
 if up:
  if Path(up.name).suffix.lower() in [".xlsx",".xls"]:
   x=pd.ExcelFile(up);sheet=st.selectbox("工作表",x.sheet_names);prev=normalize_match_columns(pd.read_excel(x,sheet_name=sheet));edit=st.data_editor(prev,num_rows="dynamic",use_container_width=True)
   if st.button("确认导入赛程"):save("matches",edit);st.success("已导入")
  else:
   from PIL import Image
   im=Image.open(up).convert("RGB");st.image(im,use_container_width=True)
   try:st.text_area("OCR结果（需人工核对）",ocr_image(im),height=250)
   except Exception as e:st.warning(str(e))
 df=load("matches")
 if df.empty:df=pd.DataFrame(columns=["match_no","match_date","start_time","end_time","team_a","team_b","venue","referee_count","group_name","round_name"])
 edit=st.data_editor(df,num_rows="dynamic",use_container_width=True)
 if st.button("保存当前赛程"):save("matches",edit);st.success("已保存")
elif page=="赛事设置":
 c=cfgload()
 with st.form("cfg"):
  name=st.text_input("赛事名称",c.get("name","篮球赛事"));kind=st.selectbox("赛事类型",["省内比赛","全国比赛","大学生比赛","其他赛事"])
  ap=st.checkbox("同省回避",c.get("avoid_province",kind=="全国比赛"));ac=st.checkbox("同地市回避",c.get("avoid_city",kind=="省内比赛"));as_=st.checkbox("学校回避（毕业学校与参赛学校相同）",c.get("avoid_school",kind=="大学生比赛"))
  dur=st.number_input("预计比赛时长（分钟）",1,300,int(c.get("duration",120)));n=st.selectbox("默认每场裁判人数",[2,3],index=[2,3].index(int(c.get("default_ref_count",3))))
  st.caption("2人制CC+U1；3人制CC+U1+U2；不足120分钟休息视为连场。")
  if st.form_submit_button("保存赛事设置"):cfgsave({"name":name,"kind":kind,"avoid_province":ap,"avoid_city":ac,"avoid_school":as_,"duration":dur,"default_ref_count":n,"rest_threshold":120});st.success("已保存")
elif page=="自动编排":
 c=cfgload();m=load("matches");r=load("referees");t=load("teams")
 if st.button("开始全赛程自动编排",type="primary"):
  result,report=build_assignments(m,r,t,c)
  for e in report["errors"]:st.error(e)
  for w in report["warnings"]:st.warning(w)
  for i in report["info"]:st.info(i)
  if result is not None:save("assignments",result);st.dataframe(result,use_container_width=True);st.success("编排结果已保存")
elif page=="结果导出":
 d=load("assignments")
 if d.empty:st.info("暂无编排结果")
 else:
  st.dataframe(d,use_container_width=True);st.download_button("下载编排总表Excel",xlsx(d,"安排"),"裁判员编排总表.xlsx")
  rows=[]
  for _,r in d.iterrows():
   for role in ["CC","U1","U2"]:
    if str(r.get(role,"")).strip():rows.append({"裁判员":r[role],"岗位":role,"场序":r.get("match_no")})
  if rows:
   stats=pd.DataFrame(rows).groupby(["裁判员","岗位"]).size().unstack(fill_value=0);stats["总场次"]=stats.sum(axis=1);st.dataframe(stats);st.download_button("下载工作量统计",xlsx(stats.reset_index(),"统计"),"裁判员工作量.xlsx")

# Trigger Windows x64 portable build workflow.
