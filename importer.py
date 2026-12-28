import pandas as pd
from PIL import Image
import pytesseract,re
SCHEMAS={"referees":["name","gender","province","city","graduate_school","qualification","available","remarks"],"teams":["team_name","province","city","school","gender"],"matches":["match_no","match_date","start_time","end_time","team_a","team_b","venue","referee_count","group_name","round_name"]}
ALIASES={"name":["姓名","裁判员姓名"],"gender":["性别"],"province":["省份"],"city":["地市","城市"],"graduate_school":["毕业学校","毕业院校"],"qualification":["资格","裁判资格","执裁资格"],"available":["可参加赛事","是否可用"],"remarks":["备注"],"team_name":["球队名称","球队","队伍"],"school":["学校","所属学校"],"team_a":["主队","浅色队"],"team_b":["客队","深色队"],"match_no":["场序","场次","序号"],"match_date":["日期","比赛日期"],"start_time":["时间","比赛时间","开赛时间"],"end_time":["结束时间"],"venue":["场地","场馆"],"referee_count":["裁判人数","裁判员人数"],"group_name":["组别"],"round_name":["轮次"],"pair":["对阵","比赛双方","比赛队","(浅色)比赛队(深色)"]}
def normalize(df,kind):
    ren={}
    for target in SCHEMAS[kind]:
        for a in ALIASES.get(target,[target]):
            if a in df.columns: ren[a]=target; break
    out=df.rename(columns=ren).copy()
    for c in SCHEMAS[kind]:
        if c not in out: out[c]=""
    if kind=="matches":
        pc=next((c for c in df.columns if str(c).strip() in ALIASES["pair"]),None)
        if pc:
            for i,v in df[pc].fillna("").astype(str).items():
                p=re.split(r"\\s*(?:——|—|–|－|--|VS|vs|ＶＳ)\\s*",v.strip(),maxsplit=1)
                if len(p)==2: out.at[i,"team_a"],out.at[i,"team_b"]=p[0].strip(),p[1].strip()
    if kind=="referees": out["available"]=out["available"].apply(lambda v:True if pd.isna(v) or str(v).strip()=="" else v)
    return out[SCHEMAS[kind]]
def normalize_referee_columns(df): return normalize(df,"referees")
def normalize_team_columns(df): return normalize(df,"teams")
def normalize_match_columns(df): return normalize(df,"matches")
def ocr_image(image):
    try:return pytesseract.image_to_string(image,lang="chi_sim+eng")
    except Exception as e: raise RuntimeError("中文OCR需要Tesseract及chi_sim语言包；Excel导入不受影响。"+str(e))
