import os
from pathlib import Path
import re
import streamlit as st
from engine import read, plan, analyze

st.set_page_config(page_title="Pairwise | CEO",layout="wide")
st.caption("PAIRWISE    /    CEO BRIEFING")
st.title("Marriage outcomes")
file=st.sidebar.file_uploader("Choose Marriage_Data.xlsx",type="xlsx")
st.sidebar.caption("Use the original Data sheet. No workbook is bundled.")
if file is None and os.getenv("PAIRWISE_LOCAL")=="1":
    path=Path.home()/"Downloads"/"Management Information Systems"/"Marriage_Data.xlsx"
    if path.exists():
        file=path
        st.sidebar.success("Using Marriage_Data.xlsx from Downloads")
if file is None:
    st.info("Open the sidebar and select your workbook to begin.")
    st.stop()
try:
    d=read(file)
except Exception:
    st.error("Check the Data sheet, column names, missing cells and binary Success values.")
    st.stop()
a,b,c,e=st.columns(4)
a.metric("Couples",f"{len(d):,}")
b.metric("Successful",f"{d.Success.sum():,}")
c.metric("Success rate",f"{d.Success.mean():.2%}")
e.metric("Median dating",f"{d.DateMth.median():.1f} months")
st.subheader("Ask a question")
key=os.getenv("OPENAI_API_KEY") or st.sidebar.text_input("OpenAI key for more questions",type="password")
examples={"How many couples succeeded?":None,"Does dating longer help?":"Dating","Does religion matter?":"Religion","Does the age gap matter?":"AgeGap","How are we doing?":None,"What is our success rate?":None,"How many couples are there?":None,"Do couples who date longer do better?":"Dating","Does dating longer matter?":"Dating","Does age matter?":"Window","How many couples did we help?":None}
def simple(q):
    cleaned=lambda x: re.sub(r"[^a-z0-9 ]","",x.lower()).strip()
    for phrase,col in examples.items():
        if cleaned(q)==cleaned(phrase):
            return dict(group=[col] if col else [],metric="Success",stat="rate",filters=[])
st.caption("Ask in your own words." if key else "Try a suggestion for free. Add your OpenAI key in the sidebar for other questions.")
with st.form("ask"):
    q=st.text_input("What would you like to know?",placeholder="Do couples who date longer do better?",max_chars=450)
    go=st.form_submit_button("Ask",type="primary")
for box,phrase in zip(st.columns(3),list(examples)[:3]):
    if box.button(phrase):
        q,go=phrase,True
st.caption("Only questions requiring AI send your wording, field names and category labels to OpenAI. Leave out personal details.")
if go and q.strip():
    st.session_state.question=q
    st.session_state.result=simple(q)
    if not st.session_state.result:
        if not key:
            st.info("For this question, add your OpenAI key in the sidebar and press Ask again.")
            st.stop()
        try:
            with st.spinner("Checking your question…"):
                st.session_state.result=plan(d,q,key)
        except Exception as err:
            st.error(f"Could not reach the AI ({type(err).__name__}). Check your key, connection and credit.")
            st.stop()
if st.session_state.get("result"):
    p=st.session_state.result
    st.write(st.session_state.question)
    if "missing" in p:
        st.write("Analysis unavailable")
        st.text(str(p["missing"]))
        st.stop()

    try:
        t,label=analyze(d,p)
    except LookupError:
        st.warning("No matching rows or incomplete plan. Review the filters.")
        st.stop()
    except Exception:
        st.warning("Unsupported calculation. Try one metric and up to two groupings.")
        st.stop()
    with st.expander("How was this calculated?"):
        st.json(p)
        st.caption("Filters apply together before grouping. Couples counts rows. Successful sums Success. Success % divides successful by couples × 100. Other statistics use the selected metric within each group. Check the plan against your wording.")

    def describe(r):
        return " / ".join(str(t.loc[r.name,k])[2:] if k=="Dating" else str(t.loc[r.name,k]) for k in p["group"] or ["Scope"])
    hi,lo=t.iloc[0],t.iloc[-1]
    names={"AgeM":"men’s age","AgeF":"women’s age","AgeGap":"age gap in years","Dating":"months of dating","EduF":"women’s education","EduM":"men’s education","JobM":"men’s jobs","JobF":"women’s jobs","IncomeM":"men’s income in won","IncomeF":"women’s income in won","DateMth":"months of dating","Religion":"religion","Window":"age window","CombinedIncome":"combined income in won","HeightM":"men’s height","HeightF":"women’s height","Success":"success"}
    if p["filters"]:
        st.write("Including only", " and ".join(f"{names.get(c,c)} {op} {v}" for c,op,v in p["filters"]))
    if p["group"]:
        st.write("Comparing "+" and ".join(names.get(c,c) for c in p["group"]))
    if label=="Success %":
        if len(t)==1:
            st.subheader(f"{hi.Successful:,.0f} of {hi.Couples:,.0f} couples succeeded ({hi[label]:.1f}%).")
        else:
            st.subheader(f"{describe(hi)} had the highest observed success rate at {hi[label]:.1f}%.")
            st.write(f"{hi.Successful:,.0f} of {hi.Couples:,.0f} succeeded. The lowest rate was {lo[label]:.1f}% for {describe(lo)}. This comparison cannot tell us what caused the difference.")
    else:
        st.subheader(f"{describe(hi)} · {p['stat']} {names.get(p['metric'],'') if label!='Couples' else 'couples'} = {hi[label]:,.2f}")
    gap=hi[label]-lo[label]
    with st.expander("See all results"):
        st.dataframe(t.round(3).rename(columns=names),hide_index=True)
    if t.Couples.min()<30:
        st.info("At least one group has fewer than 30 couples. Pool small groups or collect more observations before acting.")
    elif label=="Success %" and len(t)>1 and gap>0:
        st.info(f"Review support records for {describe(lo)} and compare with {describe(hi)}. Test an optional counseling pilot with a control group before changing service policy.")
    elif label=="Couples":
        st.info(f"Check recent demand and staff hours for {describe(hi)} before assigning counselors. Historical marriage volume alone cannot establish workload.")
    else:
        st.info(f"Use {hi[label]:,.3f} as a historical reference for {describe(hi)}. Validate against a new cohort before setting targets.")
    st.caption("Missing evidence includes unsuccessful introductions, follow-up dates, service costs and revenue. Avoid using group averages to screen individuals.")


st.divider()
for box,k,title in zip(st.columns(2),["Window","Dating"],["HW1 age window","Dating duration · months"]):
    with box:
        st.subheader(title)
        t=d.groupby(k).Success.agg(["size","mean"])
        st.bar_chart((100*t["mean"]).rename("Success %"),color="#10796D",height=225)
        st.caption("  ·  ".join(f"{i} | {r['mean']:.1%} of {int(r['size']):,}" for i,r in t.iterrows()))
st.caption("Inside means male age ≤39 and female age ≤36. Dating duration is known after matching. These associations cannot establish causation or predict enrollment.")
if d.loc[d.Window=="Outside","Success"].sum()==0 and (d.Window=="Outside").any():
    st.warning("No successes outside the age window. Check classroom data construction and validate on independent records before changing policy.")
st.divider()

