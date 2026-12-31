#!/usr/bin/env python3
"""Generate locally hosted GitHub profile cards, including a real contribution heatmap."""
import json, os, re, urllib.request, xml.sax.saxutils, datetime, calendar
from pathlib import Path

USER = "mohammad-ebrahimi-it"
OUT = Path("assets")
OUT.mkdir(exist_ok=True)
TOKEN = os.environ.get("GITHUB_TOKEN", "")
C = {"bg":"#0d1117","panel":"#161b22","border":"#30363d","text":"#e6edf3","muted":"#8b949e","green":"#00c2a8","blue":"#58a6ff"}
LEVELS = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]

def request(url, github_api=False):
    headers={"User-Agent":"mohammad-ebrahimi-profile-cards","Accept":"application/vnd.github+json" if github_api else "image/svg+xml,text/html"}
    if TOKEN and github_api: headers["Authorization"]="Bearer "+TOKEN
    req=urllib.request.Request(url,headers=headers)
    with urllib.request.urlopen(req,timeout=30) as res: return res.read().decode("utf-8")

def api(path): return json.loads(request("https://api.github.com"+path,True))
def esc(v): return xml.sax.saxutils.escape(str(v))
def start(w,h,title):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}"><title>{esc(title)}</title><defs><linearGradient id="accent" x1="0" x2="1"><stop stop-color="#00c2a8"/><stop offset="1" stop-color="#58a6ff"/></linearGradient></defs><rect width="100%" height="100%" rx="13" fill="{C["bg"]}"/>'
def txt(x,y,v,size=12,color=None,weight=400):
    return f'<text x="{x}" y="{y}" fill="{color or C["text"]}" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="{size}" font-weight="{weight}">{esc(v)}</text>'
def write(name,s): (OUT/name).write_text(s+"</svg>\n",encoding="utf-8")

def project_card(repo_name, filename, description):
    r=api(f"/repos/{USER}/{repo_name}")
    langs=api(f"/repos/{USER}/{repo_name}/languages")
    language=max(langs,key=langs.get) if langs else "Code"
    title=r["name"]; desc=(r.get("description") or description).strip()
    if len(desc)>52: desc=desc[:49]+"..."
    s=start(400,150,title+" repository card")
    s+=f'<rect x=".5" y=".5" width="399" height="149" rx="12" fill="none" stroke="{C["border"]}"/>'
    s+=f'<rect x="20" y="19" width="4" height="20" rx="2" fill="url(#accent)"/>'
    s+=txt(35,34,title,17,C["blue"],650)+txt(20,62,desc,12,C["muted"])
    s+=txt(20,111,"●  "+language,12,C["green"],600)
    s+=txt(175,111,"★  "+str(r.get("stargazers_count",0)),12)
    s+=txt(260,111,"⑂  "+str(r.get("forks_count",0)),12)
    s+=txt(20,135,"Updated "+r["updated_at"][:10],10,C["muted"])
    write(filename,s)

def contribution_data():
    # Parse GitHub's own public contribution calendar HTML, not an external image service.
    raw=request(f"https://github.com/users/{USER}/contributions")
    cells={}
    for tag in re.findall(r'<[^>]*\bdata-date="[^"]+"[^>]*>',raw):
        date_match=re.search(r'\bdata-date="(\d{4}-\d{2}-\d{2})"',tag)
        if not date_match: continue
        level_match=re.search(r'\bdata-level="(\d+)"',tag)
        count_match=re.search(r'\bdata-count="([\d,]+)"',tag)
        level=int(level_match.group(1)) if level_match else 0
        count=int(count_match.group(1).replace(",","")) if count_match else (1 if level else 0)
        cells[date_match.group(1)]=(max(0,min(4,level)),count)
    if not cells:
        raise RuntimeError("GitHub contribution calendar returned no parseable daily data")
    total_match=re.search(r'([\d,]+) contributions? in the last year',raw,re.I)
    total=int(total_match.group(1).replace(",","")) if total_match else sum(v[1] for v in cells.values())
    return cells,total

def activity_card(user):
    cells,total=contribution_data()
    today=datetime.date.today()
    start_date=today-datetime.timedelta(days=363)
    start_date-=datetime.timedelta(days=(start_date.weekday()+1)%7) # Sunday
    end_date=today
    total_match=re.search(r'([\d,]+) contributions? in the last year',raw,re.I)
    total=int(total_match.group(1).replace(",","")) if total_match else sum(v[1] for v in cells.values())
    active=sum(1 for _,count in cells.values() if count>0)
    # Longest consecutive active-day streak in the displayed period.
    streak=best=0
    d=start_date
    while d<=end_date:
        _,count=cells.get(d.isoformat(),(0,0))
        streak=streak+1 if count else 0
        best=max(best,streak)
        d+=datetime.timedelta(days=1)
    s=start(880,252,"GitHub contribution activity over the last year")
    s+=f'<rect x=".5" y=".5" width="879" height="251" rx="13" fill="none" stroke="{C["border"]}"/>'
    s+='<rect x="1" y="1" width="878" height="3" rx="2" fill="url(#accent)"/>'
    s+=txt(24,32,"CONTRIBUTION ACTIVITY",11,C["green"],700)
    s+=txt(24,69,f"{total:,}",30,C["text"],700)
    s+=txt(24,91,"contributions in the last year",11,C["muted"])
    # compact KPI separators and values
    for x,label,value in [(315,"ACTIVE DAYS",f"{active}"),(485,"LONGEST STREAK",f"{best} days"),(690,"PUBLIC REPOS",str(user.get("public_repos",0)))]:
        s+=f'<line x1="{x-18}" y1="42" x2="{x-18}" y2="83" stroke="{C["border"]}"/>'
        s+=txt(x,54,label,9,C["muted"],650)+txt(x,77,value,17,C["text"],650)
    # Month labels and heatmap grid
    grid_x=25; grid_y=119; cell=10; step=13
    months_seen=set()
    d=start_date
    while d<=end_date:
        week=(d-start_date).days//7
        weekday=(d.weekday()+1)%7
        x=grid_x+week*step; y=grid_y+weekday*step
        level,count=cells.get(d.isoformat(),(0,0))
        s+=f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2.2" fill="{LEVELS[level]}"><title>{d.isoformat()}: {count} contributions</title></rect>'
        if d.day==1:
            month_key=(d.year,d.month)
            if month_key not in months_seen:
                s+=txt(x,108,calendar.month_abbr[d.month],9,C["muted"])
                months_seen.add(month_key)
        d+=datetime.timedelta(days=1)
    # legend
    s+=txt(25,238,"Less",9,C["muted"])
    for i,color in enumerate(LEVELS):
        s+=f'<rect x="{63+i*14}" y="227" width="10" height="10" rx="2" fill="{color}"/>'
    s+=txt(145,238,"More",9,C["muted"])
    s+=txt(760,238,"Updated automatically",9,C["muted"])
    write("github-activity.svg",s)

def languages_card(repos):
    totals={}
    for r in repos:
        if r.get("fork"): continue
        try:
            for lang,count in api(f'/repos/{USER}/{r["name"]}/languages').items():
                totals[lang]=totals.get(lang,0)+count
        except Exception: continue
    top=sorted(totals.items(),key=lambda p:p[1],reverse=True)[:6]
    overall=sum(totals.values()) or 1
    palette=["#3572A5","#f1e05a","#00ADD8","#563d7c","#e34c26","#4F5D95"]
    s=start(880,118,"Most used programming languages across public repositories")
    s+=f'<rect x=".5" y=".5" width="879" height="117" rx="13" fill="none" stroke="{C["border"]}"/>'
    s+=txt(22,29,"LANGUAGE DISTRIBUTION",11,C["blue"],700)
    x=22; bar_y=43; bar_w=836
    for i,(lang,count) in enumerate(top):
        w=bar_w*count/overall
        s+=f'<rect x="{x:.2f}" y="{bar_y}" width="{max(2,w):.2f}" height="8" rx="3" fill="{palette[i%len(palette)]}"/>'
        x+=w
    for i,(lang,count) in enumerate(top):
        x=24+(i%3)*285; y=78+(i//3)*23
        pct=count/overall*100
        s+=f'<circle cx="{x}" cy="{y-4}" r="4" fill="{palette[i%len(palette)]}"/>'
        s+=txt(x+11,y,lang,11,C["text"],550)+txt(x+170,y,f"{pct:.1f}%",10,C["muted"])
    write("top-languages.svg",s)

def main():
    user=api(f"/users/{USER}")
    repos=api(f"/users/{USER}/repos?per_page=100&sort=updated")
    public=[r for r in repos if not r.get("fork")]
    project_card("gateway-hub","project-gateway-hub.svg","Payment infrastructure with Java and Spring Boot")
    project_card("car-shoping","project-car-shoping.svg","Backend project built with Go")
    activity_card(user)
    languages_card(public)

if __name__=="__main__": main()
