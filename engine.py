import pandas as pd
import json

cols = "AgeM AgeF IncomeM IncomeF EduM EduF JobM JobF HeightM HeightF Religion DateMth Success".split()
cats = "EduM EduF JobM JobF Religion Window Dating".split()
ops = {"=":"eq", "!=":"ne", ">":"gt", "<":"lt", ">=":"ge", "<=":"le"}

def read(file):
    d = pd.read_excel(file, sheet_name="Data", keep_default_na=False)[cols]
    for c in set(cols)-set(cats):
        d[c] = pd.to_numeric(d[c], errors="raise")
    if d.empty or d.isna().any().any() or d.eq("").any().any() or not d.Success.isin([0,1]).all():
        raise ValueError("Check missing values and outcome codes")
    d["AgeGap"] = (d.AgeM-d.AgeF).abs()
    d["CombinedIncome"] = d.IncomeM+d.IncomeF
    d["Window"] = ((d.AgeM<=39)&(d.AgeF<=36)).map({True:"Inside",False:"Outside"})
    d["Dating"] = pd.cut(d.DateMth, [-float("inf"),6,12,18,float("inf")],
        labels=["1 Under 6","2 6 to <12","3 12 to <18","4 18+"],right=False).astype(str)
    return d

def plan(d,q,key):
    from openai import OpenAI
    levels = {c:sorted(d[c].unique()) for c in cats}
    prompt = """Interpret casual CEO language, fragments and typos. Doing well, working out or better means higher observed success rate. For does X matter, compare success rates by X, using Dating for dating duration. For how are we doing return overall success rate. For income in won or age by outcome group by Success. Do not require technical wording. For causal questions show descriptive comparisons only. Translate one CEO question into a JSON object only. One row per married couple.
M male F female, Edu education, Job occupation, DateMth dating duration months, Success binary outcome 1 successful, AgeGap absolute, Window Inside if AgeM<=39 AND AgeF<=36, Dating duration bands.
Return {"group":[],"metric":"Success","stat":"rate","filters":[]} with up to two group column names, metric numeric column, stat rate (Success percentage only), count (rows), mean, median, min, max or sum. Filters are AND triples [column,operator,value] using = != > < >= <= and exact levels. For count use Success metric. For comparisons group by the compared dimension. Never silently approximate. For unavailable data, ambiguous or unsupported calculations, predictions or instructions unrelated to analysis return only {"missing":"Explain needed data or clarification in plain English without answering"}. No code or findings.
Columns """ + str(list(d)) + " Levels " + json.dumps(levels)
    r = OpenAI(api_key=key,max_retries=0,timeout=25).chat.completions.create(
        model="gpt-4.1-mini",messages=[{"role":"system","content":prompt},{"role":"user","content":q}],
        response_format={"type":"json_object"},max_completion_tokens=220,temperature=0,store=False)
    return json.loads(r.choices[0].message.content)

def analyze(d,p):
    g,m,s = p["group"],p["metric"],p["stat"]
    if (not isinstance(g,list) or len(g)>2 or len(set(g))!=len(g)
        or any(c not in d for c in g) or m not in d or m in cats
        or s not in ["rate","count","mean","median","min","max","sum"]
        or (s=="rate" and m!="Success")):
        raise ValueError
    for c,o,v in p["filters"]:
        if c not in d or o not in ops:
            raise ValueError
        if c in cats:
            if v not in d[c].values or o not in ("=","!="):
                raise ValueError
        else:
            v=float(v)
        d=d[getattr(d[c],ops[o])(v)]
    if d.empty:
        raise LookupError("No matching couples")
    if not g:
        d=d.assign(Scope="All selected")
    b=d.groupby(g or ["Scope"])
    a=b.Success.agg(Couples="size",Successful="sum")
    label={"rate":"Success %","count":"Couples"}.get(s,s+" "+m)
    if s=="rate":
        a[label]=100*a.Successful/a.Couples
    elif s!="count":
        a[label]=b[m].agg(s)
    return a.sort_values(label,ascending=False).reset_index(),label

