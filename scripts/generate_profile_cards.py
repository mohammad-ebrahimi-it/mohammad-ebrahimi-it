#!/usr/bin/env python3
"""Build locally hosted, data-driven SVG cards for the GitHub profile README."""
import calendar
import datetime as dt
import html
import json
import os
import re
import urllib.request
import xml.sax.saxutils
from collections import Counter
from pathlib import Path

USER = "mohammad-ebrahimi-it"
OUT = Path("assets")
OUT.mkdir(exist_ok=True)
TOKEN = os.environ.get("GITHUB_TOKEN", "")
BG, PANEL, BORDER = "#0d1117", "#161b22", "#30363d"
TEXT, MUTED, GREEN, BLUE = "#e6edf3", "#8b949e", "#39d353", "#58a6ff"
LEVELS = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
LANG_COLORS = {
    "PHP": "#777bb4", "JavaScript": "#f1e05a", "TypeScript": "#3178c6",
    "Go": "#00add8", "Java": "#b07219", "Python": "#3572a5",
    "HTML": "#e34c26", "CSS": "#563d7c", "Blade": "#f7523f",
    "Vue": "#41b883", "Shell": "#89e051", "Ruby": "#701516",
    "Kotlin": "#a97bff", "C#": "#178600", "Dart": "#00b4ab",
}
FALLBACK_COLORS = ["#58a6ff", "#d2a8ff", "#f0883e", "#79c0ff", "#a5d6ff"]

def request(url, github_api=False):
    headers = {
        "User-Agent": "mohammad-ebrahimi-profile-cards",
        "Accept": "application/vnd.github+json" if github_api else "text/html",
    }
    if TOKEN and github_api:
        headers["Authorization"] = "Bearer " + TOKEN
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=35) as response:
        return response.read().decode("utf-8")

def api(path):
    return json.loads(request("https://api.github.com" + path, True))

def esc(value):
    return xml.sax.saxutils.escape(str(value))

def svg_start(width, height, title):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}">'
        f'<title>{esc(title)}</title><defs>'
        '<linearGradient id="accent" x1="0" x2="1">'
        '<stop stop-color="#00c2a8"/><stop offset="1" stop-color="#58a6ff"/>'
        '</linearGradient></defs>'
        f'<rect width="100%" height="100%" rx="16" fill="{BG}"/>'
    )

def text(x, y, value, size=12, color=TEXT, weight=400, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" '
        'font-family="Inter,Segoe UI,Arial,sans-serif" '
        f'font-size="{size}" font-weight="{weight}">{esc(value)}</text>'
    )

def panel(x, y, width, height, radius=12):
    return (
        f'<rect x="{x}" y="{y}" width="{width}" height="{height}" '
        f'rx="{radius}" fill="{PANEL}" stroke="{BORDER}"/>'
    )

def write_svg(filename, markup):
    (OUT / filename).write_text(markup + "</svg>\n", encoding="utf-8")

def project_card(repo_name, filename, fallback_description):
    repo = api(f"/repos/{USER}/{repo_name}")
    languages = api(f"/repos/{USER}/{repo_name}/languages")
    language = max(languages, key=languages.get) if languages else "Code"
    title = repo["name"]
    description = (repo.get("description") or fallback_description).strip()
    if len(description) > 52:
        description = description[:49] + "..."
    s = svg_start(400, 150, title + " repository card")
    s += panel(1, 1, 398, 148)
    s += '<rect x="20" y="19" width="4" height="20" rx="2" fill="url(#accent)"/>'
    s += text(35, 34, title, 17, BLUE, 650)
    s += text(20, 62, description, 12, MUTED)
    s += text(20, 111, "●  " + language, 12, GREEN, 600)
    s += text(175, 111, "★  " + str(repo.get("stargazers_count", 0)), 12)
    s += text(260, 111, "⑂  " + str(repo.get("forks_count", 0)), 12)
    s += text(20, 135, "Updated " + repo["updated_at"][:10], 10, MUTED)
    write_svg(filename, s)

def contribution_calendar():
    """Fetch exact daily counts from GitHub GraphQL, not lossy HTML intensity levels."""
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN is required for the contribution calendar GraphQL query.")
    query = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                contributionLevel
              }
            }
          }
        }
      }
    }
    """
    today = dt.date.today()
    start = today - dt.timedelta(days=364)
    payload = {
        "query": query,
        "variables": {
            "login": USER,
            "from": start.isoformat() + "T00:00:00Z",
            "to": today.isoformat() + "T23:59:59Z",
        },
    }
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "User-Agent": "mohammad-ebrahimi-profile-cards",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "Authorization": "Bearer " + TOKEN,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=35) as response:
        result = json.loads(response.read().decode("utf-8"))
    if result.get("errors"):
        raise RuntimeError("GitHub GraphQL contribution query failed: " + json.dumps(result["errors"]))
    user_data = result.get("data", {}).get("user")
    if not user_data:
        raise RuntimeError("GitHub GraphQL did not return the public user profile.")
    calendar_data = user_data["contributionsCollection"]["contributionCalendar"]
    level_map = {
        "NONE": 0,
        "FIRST_QUARTILE": 1,
        "SECOND_QUARTILE": 2,
        "THIRD_QUARTILE": 3,
        "FOURTH_QUARTILE": 4,
    }
    cells = {}
    for week in calendar_data["weeks"]:
        for day in week["contributionDays"]:
            cells[day["date"]] = (
                level_map.get(day["contributionLevel"], 0),
                int(day["contributionCount"]),
            )
    if len(cells) < 350:
        raise RuntimeError(f"GitHub GraphQL returned an incomplete contribution calendar ({len(cells)} days).")
    exact_total = sum(count for _, count in cells.values())
    reported_total = int(calendar_data["totalContributions"])
    if exact_total != reported_total:
        raise RuntimeError(
            f"Contribution totals do not reconcile: daily sum {exact_total}, "
            f"GitHub total {reported_total}."
        )
    return cells
def streak_metrics(cells):
    dates = sorted(dt.date.fromisoformat(day) for day in cells)
    active_dates = {dt.date.fromisoformat(day) for day, (_, count) in cells.items() if count > 0}
    total = sum(count for _, count in cells.values())
    active_days = len(active_dates)
    longest = current = 0
    run = 0
    previous = None
    for day in dates:
        if day in active_dates and (previous is None or day == previous + dt.timedelta(days=1)):
            run += 1
        elif day in active_dates:
            run = 1
        else:
            run = 0
        longest = max(longest, run)
        previous = day
    today = dt.date.today()
    cursor = today if today in active_dates else today - dt.timedelta(days=1)
    while cursor in active_dates:
        current += 1
        cursor -= dt.timedelta(days=1)
    return total, active_days, current, longest

def draw_heatmap(s, cells, x=130, y=245):
    dates = sorted(dt.date.fromisoformat(day) for day in cells)
    first = dates[0]
    # Sunday-first grid, same reading direction as GitHub's contribution calendar.
    first -= dt.timedelta(days=(first.weekday() + 1) % 7)
    last = dates[-1]
    step, size = 16, 12
    month_labels = set()
    day = first
    while day <= last:
        week = (day - first).days // 7
        weekday = (day.weekday() + 1) % 7
        px, py = x + week * step, y + weekday * step
        level, count = cells.get(day.isoformat(), (0, 0))
        s += (
            f'<rect x="{px}" y="{py}" width="{size}" height="{size}" rx="3" '
            f'fill="{LEVELS[level]}"><title>{day.isoformat()}: {count} contributions</title></rect>'
        )
        if day.day == 1 and (day.year, day.month) not in month_labels:
            s += text(px, y - 12, calendar.month_abbr[day.month], 10, MUTED)
            month_labels.add((day.year, day.month))
        day += dt.timedelta(days=1)
    return s

def activity_dashboard(user, repos, cells):
    total, active_days, current_streak, longest_streak = streak_metrics(cells)
    today = dt.date.today()
    monthly = Counter()
    for day, (_, count) in cells.items():
        monthly[day[:7]] += count

    months = []
    month = today.replace(day=1)
    for _ in range(11):
        month = (month - dt.timedelta(days=1)).replace(day=1)
    for _ in range(12):
        months.append(month.strftime("%Y-%m"))
        month = (
            month.replace(day=calendar.monthrange(month.year, month.month)[1])
            + dt.timedelta(days=1)
        ).replace(day=1)
    month_values = [monthly[key] for key in months]
    public_repos = [repo for repo in repos if not repo.get("fork")]
    stars = sum(repo.get("stargazers_count", 0) for repo in public_repos)

    # A taller canvas gives every visual its own row and prevents the heatmap
    # legend, graph, and language panel from colliding at narrow display scales.
    s = svg_start(1100, 710, "GitHub activity dashboard for " + USER)
    s += '<rect x=".5" y=".5" width="1099" height="709" rx="16" fill="none" stroke="' + BORDER + '"/>'
    s += '<rect x="1" y="1" width="1098" height="4" rx="2" fill="url(#accent)"/>'
    s += text(32, 38, "GITHUB ACTIVITY", 12, GREEN, 750)
    s += text(32, 62, "A year of building, contributing and shipping.", 13, MUTED)
    s += text(1068, 42, USER, 11, BLUE, 600, anchor="end")

    metrics = [
        ("CONTRIBUTIONS", f"{total:,}", "last 12 months"),
        ("ACTIVE DAYS", f"{active_days:,}", "days with activity"),
        ("CURRENT STREAK", f"{current_streak} days", "through today / yesterday"),
        ("BEST STREAK", f"{longest_streak} days", "within this period"),
        ("PUBLIC REPOS", str(user.get("public_repos", 0)), f"{stars:,} total stars"),
    ]
    tile_x, tile_gap, tile_w = 32, 12, 196
    for index, (label, value, caption) in enumerate(metrics):
        x = tile_x + index * (tile_w + tile_gap)
        s += panel(x, 82, tile_w, 86)
        s += text(x + 14, 105, label, 9, MUTED, 700)
        s += text(x + 14, 137, value, 22, TEXT, 700)
        s += text(x + 14, 155, caption, 9, MUTED)

    # Heatmap row: 53 weeks × 7 days, centered with a dedicated legend row.
    s += panel(32, 184, 1036, 212)
    s += text(50, 210, "DAILY CONTRIBUTIONS", 10, MUTED, 700)
    s = draw_heatmap(s, cells, x=130, y=245)
    s += text(60, 380, "Less", 9, MUTED)
    for index, color in enumerate(LEVELS):
        s += f'<rect x="{96 + index * 15}" y="370" width="11" height="11" rx="2" fill="{color}"/>'
    s += text(181, 380, "More", 9, MUTED)
    s += text(1048, 380, "One square = one day", 9, MUTED, anchor="end")

    # Separate lower panels. No text or data points extend beyond their cards.
    s += panel(32, 414, 625, 230)
    s += text(50, 440, "MONTHLY CONTRIBUTIONS", 10, MUTED, 700)
    chart_x, chart_y, chart_h = 55, 590, 112
    max_value = max(month_values) or 1
    bar_gap, bar_width = 10, 34
    for index, (month_key, value) in enumerate(zip(months, month_values)):
        x = chart_x + index * (bar_width + bar_gap)
        height = max(3, chart_h * value / max_value) if value else 2
        y = chart_y - height
        s += (
            f'<rect x="{x}" y="{y:.1f}" width="{bar_width}" height="{height:.1f}" '
            f'rx="4" fill="url(#accent)"><title>{month_key}: {value} contributions</title></rect>'
        )
        month_date = dt.date.fromisoformat(month_key + "-01")
        s += text(x + 1, 612, calendar.month_abbr[month_date.month], 9, MUTED)
        s += text(x + 1, max(466, y - 7), str(value), 8, TEXT)

    s += panel(675, 414, 393, 230)
    s += text(694, 440, "LANGUAGES IN PUBLIC REPOSITORIES", 10, MUTED, 700)
    language_totals = {}
    for repo in repos:
        if repo.get("fork"):
            continue
        try:
            for language, byte_count in api(f'/repos/{USER}/{repo["name"]}/languages').items():
                language_totals[language] = language_totals.get(language, 0) + byte_count
        except Exception as error:
            print(f"Skipping language data for {repo.get('name')}: {error}")
    top_languages = sorted(language_totals.items(), key=lambda item: item[1], reverse=True)[:5]
    language_total = sum(language_totals.values()) or 1
    for index, (language, byte_count) in enumerate(top_languages):
        y = 475 + index * 31
        color = LANG_COLORS.get(language, FALLBACK_COLORS[index % len(FALLBACK_COLORS)])
        percent = byte_count / language_total * 100
        s += f'<circle cx="700" cy="{y - 4}" r="4.5" fill="{color}"/>'
        s += text(713, y, language, 11, TEXT, 550)
        s += f'<rect x="790" y="{y - 11}" width="185" height="7" rx="3.5" fill="{BORDER}"/>'
        s += f'<rect x="790" y="{y - 11}" width="{185 * percent / 100:.1f}" height="7" rx="3.5" fill="{color}"/>'
        s += text(1038, y, f"{percent:.1f}%", 10, MUTED, anchor="end")
    if not top_languages:
        s += text(700, 485, "Language data is not available.", 11, MUTED)

    s += text(32, 682, "Language share is based on repository code size, not time spent coding.", 9, MUTED)
    s += text(1068, 682, "AUTO-UPDATED", 9, GREEN, 700, anchor="end")
    write_svg("github-activity.svg", s)

def languages_card(repos):
    totals = {}
    for repo in repos:
        if repo.get("fork"):
            continue
        try:
            for language, count in api(f'/repos/{USER}/{repo["name"]}/languages').items():
                totals[language] = totals.get(language, 0) + count
        except Exception:
            continue
    top = sorted(totals.items(), key=lambda item: item[1], reverse=True)[:6]
    overall = sum(totals.values()) or 1
    s = svg_start(880, 132, "Programming language distribution across public repositories")
    s += panel(1, 1, 878, 130)
    s += text(22, 29, "LANGUAGE DISTRIBUTION", 11, BLUE, 700)
    x, bar_y, bar_w = 22, 43, 836
    for index, (language, count) in enumerate(top):
        width = bar_w * count / overall
        color = LANG_COLORS.get(language, FALLBACK_COLORS[index % len(FALLBACK_COLORS)])
        s += f'<rect x="{x:.2f}" y="{bar_y}" width="{max(2, width):.2f}" height="9" rx="3" fill="{color}"/>'
        x += width
    for index, (language, count) in enumerate(top):
        x = 24 + (index % 3) * 285
        y = 79 + (index // 3) * 23
        color = LANG_COLORS.get(language, FALLBACK_COLORS[index % len(FALLBACK_COLORS)])
        s += f'<circle cx="{x}" cy="{y - 4}" r="4" fill="{color}"/>'
        s += text(x + 11, y, language, 11, TEXT, 550)
        s += text(x + 170, y, f"{count / overall * 100:.1f}%", 10, MUTED)
    write_svg("top-languages.svg", s)

def main():
    user = api(f"/users/{USER}")
    repos = api(f"/users/{USER}/repos?per_page=100&sort=updated")
    cells = contribution_calendar()
    project_card("gateway-hub", "project-gateway-hub.svg", "Payment infrastructure with Java and Spring Boot")
    project_card("car-shoping", "project-car-shoping.svg", "Backend project built with Go")
    activity_dashboard(user, repos, cells)
    languages_card(repos)
    print(
        f"Generated dashboard: {len(cells)} daily records, "
        f"{sum(count for _, count in cells.values())} contributions, "
        f"{len([r for r in repos if not r.get('fork')])} non-fork public repositories."
    )

if __name__ == "__main__":
    main()
