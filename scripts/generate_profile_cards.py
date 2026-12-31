#!/usr/bin/env python3
"""Generate locally hosted, automatically refreshed GitHub profile SVG cards."""
import json, os, urllib.request, xml.sax.saxutils
from pathlib import Path

USER = "mohammad-ebrahimi-it"
OUT = Path("assets")
OUT.mkdir(exist_ok=True)
TOKEN = os.environ.get("GITHUB_TOKEN", "")
COLORS = {"bg":"#0d1117","panel":"#161b22","border":"#30363d","text":"#c9d1d9","muted":"#8b949e","green":"#00c2a8","blue":"#58a6ff"}

def api(path):
    req = urllib.request.Request("https://api.github.com" + path, headers={
        "Accept":"application/vnd.github+json", "User-Agent":"profile-readme-stats",
        **({"Authorization":"Bearer " + TOKEN} if TOKEN else {})
    })
    with urllib.request.urlopen(req, timeout=25) as res:
        return json.load(res)

def esc(value):
    return xml.sax.saxutils.escape(str(value))

def svg_start(width, height, title):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}"><title>{esc(title)}</title><rect width="100%" height="100%" rx="8" fill="{COLORS["bg"]}"/>'

def write(name, content):
    (OUT/name).write_text(content + "</svg>\n", encoding="utf-8")

def text(x,y,value,size=13,color=None,weight=400):
    return f'<text x="{x}" y="{y}" fill="{color or COLORS["text"]}" font-family="Segoe UI,Arial,sans-serif" font-size="{size}" font-weight="{weight}">{esc(value)}</text>'

def project_card(repo_name, filename, description):
    r = api(f"/repos/{USER}/{repo_name}")
    langs = api(f"/repos/{USER}/{repo_name}/languages")
    language = max(langs, key=langs.get) if langs else "Code"
    title = r["name"]
    desc = (r.get("description") or description).strip()
    if len(desc) > 52: desc = desc[:49] + "..."
    s = svg_start(400, 150, title + " repository card")
    s += f'<rect x="0.5" y="0.5" width="399" height="149" rx="8" fill="none" stroke="{COLORS["border"]}"/>'
    s += text(20,31,"◉  " + title,17,COLORS["blue"],600)
    s += text(20,59,desc,12,COLORS["muted"])
    s += text(20,111,"●  " + language,12,COLORS["green"],600)
    s += text(175,111,"★  " + str(r.get("stargazers_count",0)),12)
    s += text(260,111,"⑂  " + str(r.get("forks_count",0)),12)
    s += text(20,135,"Updated " + r["updated_at"][:10],10,COLORS["muted"])
    write(filename,s)

def main():
    user = api(f"/users/{USER}")
    repos = api(f"/users/{USER}/repos?per_page=100&sort=updated")
    public = [r for r in repos if not r.get("fork")]
    stars = sum(r.get("stargazers_count",0) for r in public)
    forks = sum(r.get("forks_count",0) for r in public)
    project_card("gateway-hub","project-gateway-hub.svg","Payment infrastructure with Java and Spring Boot")
    project_card("car-shoping","project-car-shoping.svg","Backend project built with Go")
    # Profile statistics card
    s = svg_start(495,165,"GitHub profile statistics")
    s += f'<rect x="0.5" y="0.5" width="494" height="164" rx="8" fill="none" stroke="{COLORS["border"]}"/>'
    s += text(22,31,"GitHub Statistics",17,COLORS["blue"],600)
    metrics=[("Public repos",user.get("public_repos",0)),("Followers",user.get("followers",0)),("Total stars",stars),("Forks",forks)]
    for i,(label,value) in enumerate(metrics):
        x=25+(i%2)*235; y=72+(i//2)*57
        s += text(x,y,str(value),22,COLORS["green"],600)
        s += text(x,y+19,label,11,COLORS["muted"])
    write("github-stats.svg",s)
    # Aggregate languages across non-fork public repositories
    totals={}
    for r in public:
        try:
            for lang,count in api(f'/repos/{USER}/{r["name"]}/languages').items():
                totals[lang]=totals.get(lang,0)+count
        except Exception:
            continue
    top=sorted(totals.items(),key=lambda item:item[1],reverse=True)[:6]
    total=sum(v for _,v in top) or 1
    s=svg_start(495,165,"Most used programming languages")
    s += f'<rect x="0.5" y="0.5" width="494" height="164" rx="8" fill="none" stroke="{COLORS["border"]}"/>'
    s += text(22,31,"Top Languages",17,COLORS["blue"],600)
    palette=["#3572A5","#f1e05a","#00ADD8","#563d7c","#e34c26","#4F5D95"]
    x=22
    for i,(lang,count) in enumerate(top):
        w=max(8,451*count/total)
        s += f'<rect x="{x:.1f}" y="53" width="{w:.1f}" height="9" rx="3" fill="{palette[i%len(palette)]}"/>'
        x+=w
    for i,(lang,count) in enumerate(top):
        x=25+(i%2)*235; y=91+(i//2)*23
        pct=count/sum(totals.values())*100 if totals else 0
        s += f'<circle cx="{x}" cy="{y-4}" r="4" fill="{palette[i%len(palette)]}"/>'
        s += text(x+12,y,lang,11)
        s += text(x+190,y,f"{pct:.1f}%",10,COLORS["muted"])
    write("top-languages.svg",s)

if __name__=="__main__":
    main()
