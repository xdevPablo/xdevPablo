#!/usr/bin/env python3
"""Generate Fate/stay night (Heaven's Feel) themed GitHub activity SVGs.

Produces 4 self-contained, GitHub-safe SVGs in ./assets/:
  - activity-streak-dark.svg
  - activity-streak-light.svg
  - activity-radar-dark.svg
  - activity-radar-light.svg

Uses only the Python 3 standard library.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

GRAPHQL_ENDPOINT = "https://api.github.com/graphql"

GRAPHQL_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions
      totalIssueContributions
      totalRepositoryContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""

MONTH_ABBR = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "card_bg_top": "#160E1C",
        "card_bg_bottom": "#110B14",
        "card_border": "#2D1B30",
        "divider": "#2D1B30",
        "grid": "#2D1B30",
        "pill_bg_top": "#22152A",
        "pill_bg_bottom": "#191020",
        "pill_border": "#3A2342",
        "text_primary": "#F5F0F6",
        "text_secondary": "#B0A2B8",
        "text_title_stroke": "#881337",
        "crimson": "#C81D4E",
        "crimson_bright": "#E11D48",
        "purple": "#9333EA",
        "purple_bright": "#A855F7",
        "purple_soft": "#C084FC",
        "glow_fade": "#110B14",
        "node_core": "#FAF5FF",
        "top_glow_opacity": "0.08",
        "bottom_glow_opacity": "0.08",
        "radar_aura_opacity": "0.13",
        "radar_grid": "#3A2342",
        "radar_spoke": "#4C2E57",
        "radar_spoke_opacity": "0.82",
        "arcane_ring": "#A855F7",
        "arcane_ring_opacity": "0.34",
        "arcane_tick_opacity": "0.48",
        "corner_opacity": "0.55",
        "area_top_opacity": "0.34",
        "area_mid_opacity": "0.12",
        "band_top_opacity": "0.24",
        "band_bot_opacity": "0.08",
        "radar_fill_a_opacity": "0.46",
        "radar_fill_b_opacity": "0.32",
        "radar_halo_opacity": "0.15",
        "title_stroke_width": "0.28",
    },
    "light": {
        "card_bg_top": "#160E1C",
        "card_bg_bottom": "#110B14",
        "card_border": "#2D1B30",
        "divider": "#2D1B30",
        "grid": "#2D1B30",
        "pill_bg_top": "#22152A",
        "pill_bg_bottom": "#191020",
        "pill_border": "#3A2342",
        "text_primary": "#F5F0F6",
        "text_secondary": "#B0A2B8",
        "text_title_stroke": "#881337",
        "crimson": "#C81D4E",
        "crimson_bright": "#E11D48",
        "purple": "#9333EA",
        "purple_bright": "#A855F7",
        "purple_soft": "#C084FC",
        "glow_fade": "#110B14",
        "node_core": "#FAF5FF",
        "top_glow_opacity": "0.08",
        "bottom_glow_opacity": "0.08",
        "radar_aura_opacity": "0.13",
        "radar_grid": "#3A2342",
        "radar_spoke": "#4C2E57",
        "radar_spoke_opacity": "0.82",
        "arcane_ring": "#A855F7",
        "arcane_ring_opacity": "0.34",
        "arcane_tick_opacity": "0.48",
        "corner_opacity": "0.55",
        "area_top_opacity": "0.34",
        "area_mid_opacity": "0.12",
        "band_top_opacity": "0.24",
        "band_bot_opacity": "0.08",
        "radar_fill_a_opacity": "0.46",
        "radar_fill_b_opacity": "0.32",
        "radar_halo_opacity": "0.15",
        "title_stroke_width": "0.28",
    },
}


def fetch_github_activity(username: str, token: str) -> tuple[dict[str, Any], str, str]:
    """Fetch 12-month contribution collection via GitHub GraphQL API.

    Uses a strict 364-day UTC ISO-8601 window ending at `now_utc` so the span
    never exceeds GitHub's 1-year GraphQL limit and never uses future timestamps.
    """
    to_dt = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    from_dt = to_dt - dt.timedelta(days=364)
    from_iso = from_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    to_iso = to_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    variables = {
        "login": username,
        "from": from_iso,
        "to": to_iso,
    }
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_ENDPOINT,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "xdevPablo-activity-svg-generator",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw_body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub GraphQL HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"GitHub GraphQL network error: {exc.reason}") from exc

    try:
        body = json.loads(raw_body)
    except ValueError as exc:
        raise RuntimeError(f"GitHub GraphQL invalid JSON response: {raw_body[:500]}") from exc

    if body.get("errors"):
        formatted_errors = json.dumps(body["errors"], ensure_ascii=False)
        raise RuntimeError(f"GitHub GraphQL returned errors: {formatted_errors}")

    user = (body.get("data") or {}).get("user")
    if not user or not user.get("contributionsCollection"):
        raise RuntimeError(
            f"No contributionsCollection found for user '{username}' "
            f"(data={json.dumps(body.get('data'), ensure_ascii=False)})."
        )

    return user["contributionsCollection"], from_iso, to_iso


def build_demo_activity() -> dict[str, Any]:
    """Build deterministic realistic 12-month demo data for local preview/testing."""
    today = dt.date.today()
    start = today - dt.timedelta(days=364)
    # Align start back to Sunday for clean GitHub-style calendar weeks
    start_sunday = start - dt.timedelta(days=(start.weekday() + 1) % 7)

    total_days = (today - start_sunday).days + 1
    weeks: list[dict[str, Any]] = []
    current_week: list[dict[str, Any]] = []

    # Plant a realistic 19-day longest streak ~3 months ago
    streak_end = today - dt.timedelta(days=74)
    streak_start = streak_end - dt.timedelta(days=18)

    total_contributions = 0
    for idx in range(total_days):
        day = start_sunday + dt.timedelta(days=idx)
        if day < start:
            count = 0
        elif streak_start <= day <= streak_end:
            wave = (idx * 7 + day.day * 3) % 6
            count = 2 + wave
        else:
            # Deterministic organic developer cadence with seasonal waves
            season = 0.55 + 0.45 * math.sin(idx / 29.0)
            weekday_factor = 1.0 if day.weekday() < 5 else 0.45
            hash_val = ((idx * 37 + day.day * 17 + day.month * 13) % 100) / 100.0
            if hash_val < (0.44 * season * weekday_factor):
                count = 1 + int(((idx * 19 + day.day * 11) % 7) * season)
            else:
                count = 0

        total_contributions += count
        current_week.append({"date": day.isoformat(), "contributionCount": count})
        if len(current_week) == 7:
            weeks.append({"contributionDays": current_week})
            current_week = []

    if current_week:
        weeks.append({"contributionDays": current_week})

    return {
        "totalCommitContributions": max(1, int(total_contributions * 0.78)),
        "totalPullRequestContributions": 24,
        "totalPullRequestReviewContributions": 14,
        "totalIssueContributions": 19,
        "totalRepositoryContributions": 11,
        "restrictedContributionsCount": int(total_contributions * 0.10),
        "contributionCalendar": {
            "totalContributions": total_contributions,
            "weeks": weeks,
        },
    }


def parse_iso_date(value: str) -> dt.date:
    return dt.date.fromisoformat(value[:10])


def format_short_date(value: dt.date) -> str:
    return f"{MONTH_ABBR[value.month - 1]} {value.day}"


def compute_metrics(collection: dict[str, Any]) -> dict[str, Any]:
    """Compute streak stats, weekly series, radar axes, and editorial copy."""
    calendar = collection.get("contributionCalendar") or {}
    raw_weeks = calendar.get("weeks") or []

    day_map: dict[dt.date, int] = {}
    weekly_series: list[dict[str, Any]] = []

    for week in raw_weeks:
        days = week.get("contributionDays") or []
        if not days:
            continue
        week_total = 0
        week_dates: list[dt.date] = []
        for entry in days:
            d = parse_iso_date(entry["date"])
            c = max(0, int(entry.get("contributionCount") or 0))
            day_map[d] = c
            week_total += c
            week_dates.append(d)
        weekly_series.append(
            {
                "start": min(week_dates),
                "end": max(week_dates),
                "count": week_total,
            }
        )

    sorted_days = sorted(day_map.items(), key=lambda kv: kv[0])
    if len(sorted_days) > 365:
        sorted_days = sorted_days[-365:]
    active_days = sum(1 for _, c in sorted_days if c > 0)
    total_days = max(1, len(sorted_days))

    # Longest consecutive streak (tie-breaks toward the most recent streak)
    longest_len = 0
    longest_start: dt.date | None = None
    longest_end: dt.date | None = None

    cur_len = 0
    cur_start: dt.date | None = None
    prev_day: dt.date | None = None

    for day, count in sorted_days:
        if count > 0:
            if cur_len > 0 and prev_day is not None and (day - prev_day).days == 1:
                cur_len += 1
            else:
                cur_len = 1
                cur_start = day
            if cur_len >= longest_len:
                longest_len = cur_len
                longest_start = cur_start
                longest_end = day
        else:
            cur_len = 0
            cur_start = None
        prev_day = day

    public_commits = int(collection.get("totalCommitContributions") or 0)
    restricted_contributions = int(collection.get("restrictedContributionsCount") or 0)
    commits = public_commits + restricted_contributions
    prs = int(collection.get("totalPullRequestContributions") or 0)
    reviews = int(collection.get("totalPullRequestReviewContributions") or 0)
    issues = int(collection.get("totalIssueContributions") or 0)
    repos = int(collection.get("totalRepositoryContributions") or 0)

    total_contributions = int(calendar.get("totalContributions") or 0)
    if total_contributions == 0 and sorted_days:
        total_contributions = sum(c for _, c in sorted_days)

    peak_week = max((w["count"] for w in weekly_series), default=0)

    axes = [
        ("Commits", commits),
        ("Pull requests", prs),
        ("Reviews", reviews),
        ("Issues", issues),
        ("New repos", repos),
    ]

    summary_lines = choose_radar_summary(commits, prs, reviews, issues, repos)
    dominant_axis = max(axes, key=lambda pair: pair[1])[0] if any(v > 0 for _, v in axes) else "Commits"

    return {
        "total_contributions": total_contributions,
        "public_commits": public_commits,
        "restricted_contributions": restricted_contributions,
        "commits": commits,
        "prs": prs,
        "reviews": reviews,
        "issues": issues,
        "new_repos": repos,
        "active_days": active_days,
        "total_days": total_days,
        "peak_week": peak_week,
        "longest_streak": longest_len,
        "streak_start": longest_start,
        "streak_end": longest_end,
        "weekly_series": weekly_series,
        "axes": axes,
        "summary_lines": summary_lines,
        "dominant_axis": dominant_axis,
    }


def choose_radar_summary(
    commits: int, prs: int, reviews: int, issues: int, repos: int
) -> tuple[str, str]:
    """Generate a concise, authentic two-line editorial headline from activity ratios."""
    total = commits + prs + reviews + issues + repos
    if total == 0:
        return ("Building steadily", "behind the scenes.")

    non_zero = sum(1 for v in (commits, prs, reviews, issues, repos) if v > 0)
    collab = prs + reviews

    if reviews >= max(10, int(commits * 0.25)) and reviews >= prs:
        return ("Reviewing & collaborating", "across active codebases.")
    if collab >= max(20, int(commits * 0.28)):
        return ("Shipping features &", "collaborating via PRs.")
    if issues >= max(15, int(commits * 0.22)):
        return ("Triaging issues &", "driving software delivery.")
    if repos >= max(8, int(commits * 0.08)) and commits >= 20:
        return ("Shipping code &", "building new projects.")
    if non_zero >= 4 and prs >= 5 and reviews >= 5:
        return ("Balanced full-stack &", "open-source activity.")
    if commits >= 10:
        return ("Shipping code &", "iterating consistently.")
    return ("Exploring ideas &", "building projects.")


def monotone_cubic_path(points: list[tuple[float, float]], y_min: float, y_max: float) -> str:
    """Build a smooth SVG cubic Bezier path with Fritsch-Carlson monotone tangents.

    Clamped to [y_min, y_max] so curves never overshoot below the baseline.
    """
    n = len(points)
    if n == 0:
        return ""
    if n == 1:
        x0, y0 = points[0]
        return f"M {x0:.2f} {y0:.2f}"
    if n == 2:
        (x0, y0), (x1, y1) = points
        return f"M {x0:.2f} {y0:.2f} L {x1:.2f} {y1:.2f}"

    dx = [points[i + 1][0] - points[i][0] for i in range(n - 1)]
    dy = [points[i + 1][1] - points[i][1] for i in range(n - 1)]
    slopes = [dy[i] / dx[i] if dx[i] != 0 else 0.0 for i in range(n - 1)]

    tangents = [0.0] * n
    tangents[0] = slopes[0]
    tangents[-1] = slopes[-1]

    for i in range(1, n - 1):
        if slopes[i - 1] * slopes[i] <= 0:
            tangents[i] = 0.0
        else:
            tangents[i] = 0.5 * (slopes[i - 1] + slopes[i])

    # Fritsch-Carlson monotonicity limiter
    for i in range(n - 1):
        if slopes[i] == 0.0:
            tangents[i] = 0.0
            tangents[i + 1] = 0.0
        else:
            alpha = tangents[i] / slopes[i]
            beta = tangents[i + 1] / slopes[i]
            hypot = math.hypot(alpha, beta)
            if hypot > 3.0:
                scale = 3.0 / hypot
                tangents[i] = scale * alpha * slopes[i]
                tangents[i + 1] = scale * beta * slopes[i]

    def clamp_y(val: float) -> float:
        return max(y_min, min(y_max, val))

    cmds = [f"M {points[0][0]:.2f} {points[0][1]:.2f}"]
    for i in range(n - 1):
        x0, y0 = points[i]
        x1, y1 = points[i + 1]
        step = (x1 - x0) / 3.0
        c1x = x0 + step
        c1y = clamp_y(y0 + tangents[i] * step)
        c2x = x1 - step
        c2y = clamp_y(y1 - tangents[i + 1] * step)
        cmds.append(f"C {c1x:.2f} {c1y:.2f}, {c2x:.2f} {c2y:.2f}, {x1:.2f} {y1:.2f}")

    return " ".join(cmds)


def format_number(value: int) -> str:
    return f"{value:,}"


def render_streak_svg(metrics: dict[str, Any], mode: str) -> str:
    """Render activity-streak-{dark,light}.svg (840x228)."""
    t = THEMES[mode]
    weeks = metrics["weekly_series"]
    longest = metrics["longest_streak"]
    s_start: dt.date | None = metrics["streak_start"]
    s_end: dt.date | None = metrics["streak_end"]
    total_contribs = metrics["total_contributions"]
    peak_week = metrics["peak_week"]

    day_word = "day" if longest == 1 else "days"
    if longest > 0 and s_start and s_end:
        if s_start == s_end:
            subtitle = f"On {format_short_date(s_start)}, highlighted below."
        else:
            subtitle = f"From {format_short_date(s_start)} to {format_short_date(s_end)}, highlighted below."
    else:
        subtitle = "No consecutive streak recorded in the last 12 months."

    aria = (
        f"GitHub Activity — Longest streak: {longest} {day_word} in a row. "
        f"{format_number(total_contribs)} contributions in the last 12 months."
    )

    # Chart bounds
    x_left, x_right = 34.0, 806.0
    y_top, y_bottom = 94.0, 188.0
    chart_w = x_right - x_left
    chart_h = y_bottom - y_top

    max_count = max(peak_week, 4)
    # Round up ceiling nicely for clean visual headroom
    y_ceil = max_count * 1.12

    points: list[tuple[float, float]] = []
    if weeks:
        span_n = max(1, len(weeks) - 1)
        for idx, wk in enumerate(weeks):
            px = x_left + (idx / span_n) * chart_w
            py = y_bottom - (wk["count"] / y_ceil) * chart_h
            points.append((px, py))
    else:
        points = [(x_left, y_bottom), (x_right, y_bottom)]

    line_d = monotone_cubic_path(points, y_top, y_bottom)
    area_d = f"{line_d} L {points[-1][0]:.2f} {y_bottom:.2f} L {points[0][0]:.2f} {y_bottom:.2f} Z"

    # Streak highlight vertical band geometry
    streak_band_svg = ""
    if longest > 0 and s_start and s_end and weeks:
        first_date = weeks[0]["start"]
        last_date = weeks[-1]["end"]
        total_span_days = max(1, (last_date - first_date).days)

        raw_x1 = x_left + max(0.0, (s_start - first_date).days / total_span_days) * chart_w
        raw_x2 = x_left + min(1.0, ((s_end - first_date).days + 1) / total_span_days) * chart_w

        min_band_w = 18.0
        if raw_x2 - raw_x1 < min_band_w:
            mid = 0.5 * (raw_x1 + raw_x2)
            raw_x1 = max(x_left, mid - min_band_w / 2.0)
            raw_x2 = min(x_right, raw_x1 + min_band_w)

        band_w = max(4.0, raw_x2 - raw_x1)
        band_cx = raw_x1 + band_w / 2.0
        # Clamp label x so pill never clips edges
        label_cx = max(x_left + 32.0, min(x_right - 32.0, band_cx))
        pill_text = f"{longest}D STREAK"
        pill_w = max(56.0, len(pill_text) * 5.8 + 14.0)
        pill_x = label_cx - pill_w / 2.0

        streak_band_svg = (
            f'  <rect x="{raw_x1:.2f}" y="{y_top - 4:.2f}" width="{band_w:.2f}" height="{chart_h + 4:.2f}" rx="3" fill="url(#streakBand)" />\n'
            f'  <line x1="{raw_x1:.2f}" y1="{y_top - 4:.2f}" x2="{raw_x1:.2f}" y2="{y_bottom:.2f}" stroke="{t["purple_bright"]}" stroke-opacity="0.48" stroke-width="1" stroke-dasharray="2 3" />\n'
            f'  <line x1="{raw_x2:.2f}" y1="{y_top - 4:.2f}" x2="{raw_x2:.2f}" y2="{y_bottom:.2f}" stroke="{t["purple_bright"]}" stroke-opacity="0.48" stroke-width="1" stroke-dasharray="2 3" />\n'
            f'  <rect x="{pill_x:.2f}" y="76" width="{pill_w:.2f}" height="15" rx="7.5" fill="url(#pillBg)" stroke="{t["purple_bright"]}" stroke-opacity="0.55" stroke-width="0.8" />\n'
            f'  <text x="{label_cx:.2f}" y="86.5" text-anchor="middle" class="streak-tag">{xml_escape(pill_text)}</text>'
        )

    # Peak point marker
    peak_marker_svg = ""
    if weeks and peak_week > 0:
        peak_idx = max(range(len(weeks)), key=lambda i: weeks[i]["count"])
        pk_x, pk_y = points[peak_idx]
        peak_marker_svg = (
            f'  <circle cx="{pk_x:.2f}" cy="{pk_y:.2f}" r="6" fill="{t["crimson_bright"]}" opacity="0.22" />\n'
            f'  <circle cx="{pk_x:.2f}" cy="{pk_y:.2f}" r="3" fill="{t["node_core"]}" stroke="{t["crimson_bright"]}" stroke-width="1.6" />'
        )

    # Month labels along X-axis without collisions
    month_labels: list[str] = []
    seen_ym: set[tuple[int, int]] = set()
    last_label_x = -100.0
    if weeks:
        span_n = max(1, len(weeks) - 1)
        for idx, wk in enumerate(weeks):
            # Attribute week to the month of its Wednesday/midpoint for clean boundaries
            mid_day = wk["start"] + dt.timedelta(days=3)
            ym = (mid_day.year, mid_day.month)
            if ym in seen_ym:
                continue
            seen_ym.add(ym)
            lx = x_left + (idx / span_n) * chart_w
            if lx - last_label_x < 44.0:
                continue
            if lx > x_right - 14.0:
                continue
            last_label_x = lx
            label = MONTH_ABBR[mid_day.month - 1]
            month_labels.append(
                f'  <text x="{lx:.2f}" y="208" text-anchor="middle" class="axis">{label}</text>'
            )

    y_mid = y_top + chart_h / 2.0
    mid_val = max(1, round(y_ceil / 2.0))
    top_val = max(2, round(y_ceil))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 228" width="840" height="228" role="img" aria-label="{xml_escape(aria)}">
  <defs>
    <linearGradient id="cardBg" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="228">
      <stop offset="0%" stop-color="{t["card_bg_top"]}" />
      <stop offset="100%" stop-color="{t["card_bg_bottom"]}" />
    </linearGradient>
    <linearGradient id="pillBg" gradientUnits="userSpaceOnUse" x1="0" y1="76" x2="0" y2="91">
      <stop offset="0%" stop-color="{t["pill_bg_top"]}" />
      <stop offset="100%" stop-color="{t["pill_bg_bottom"]}" />
    </linearGradient>
    <linearGradient id="topGlint" gradientUnits="userSpaceOnUse" x1="140" y1="0" x2="700" y2="0">
      <stop offset="0%" stop-color="{t["purple"]}" stop-opacity="0" />
      <stop offset="28%" stop-color="{t["purple"]}" stop-opacity="0.8" />
      <stop offset="50%" stop-color="{t["crimson"]}" stop-opacity="1" />
      <stop offset="72%" stop-color="{t["purple"]}" stop-opacity="0.8" />
      <stop offset="100%" stop-color="{t["purple"]}" stop-opacity="0" />
    </linearGradient>
    <radialGradient id="topGlow" cx="35%" cy="0%" r="65%">
      <stop offset="0%" stop-color="{t["crimson"]}" stop-opacity="{t["top_glow_opacity"]}" />
      <stop offset="60%" stop-color="{t["purple"]}" stop-opacity="0.025" />
      <stop offset="100%" stop-color="{t["glow_fade"]}" stop-opacity="0" />
    </radialGradient>
    <radialGradient id="bottomRightGlow" cx="94%" cy="94%" r="36%">
      <stop offset="0%" stop-color="{t["purple"]}" stop-opacity="{t["bottom_glow_opacity"]}" />
      <stop offset="100%" stop-color="{t["glow_fade"]}" stop-opacity="0" />
    </radialGradient>
    <linearGradient id="areaGrad" gradientUnits="userSpaceOnUse" x1="0" y1="{y_top:.0f}" x2="0" y2="{y_bottom:.0f}">
      <stop offset="0%" stop-color="{t["crimson_bright"]}" stop-opacity="{t["area_top_opacity"]}" />
      <stop offset="58%" stop-color="{t["purple"]}" stop-opacity="{t["area_mid_opacity"]}" />
      <stop offset="100%" stop-color="{t["glow_fade"]}" stop-opacity="0" />
    </linearGradient>
    <linearGradient id="lineGrad" gradientUnits="userSpaceOnUse" x1="{x_left:.0f}" y1="0" x2="{x_right:.0f}" y2="0">
      <stop offset="0%" stop-color="{t["purple_bright"]}" />
      <stop offset="38%" stop-color="{t["crimson_bright"]}" />
      <stop offset="70%" stop-color="{t["crimson"]}" />
      <stop offset="100%" stop-color="{t["purple_bright"]}" />
    </linearGradient>
    <linearGradient id="streakBand" gradientUnits="userSpaceOnUse" x1="0" y1="{y_top - 4:.0f}" x2="0" y2="{y_bottom:.0f}">
      <stop offset="0%" stop-color="{t["purple_bright"]}" stop-opacity="{t["band_top_opacity"]}" />
      <stop offset="100%" stop-color="{t["purple"]}" stop-opacity="{t["band_bot_opacity"]}" />
    </linearGradient>
    <clipPath id="cardClip">
      <rect x="0.5" y="0.5" width="839" height="227" rx="10" ry="10" />
    </clipPath>
  </defs>

  <style>
    .title      {{ font: 600 15px system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; fill: {t["text_primary"]}; }}
    .sub        {{ font: 400 12px system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; fill: {t["text_secondary"]}; }}
    .kpi        {{ font: 600 14px system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; fill: {t["text_primary"]}; }}
    .kpi-label  {{ font: 400 12px system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; fill: {t["text_secondary"]}; }}
    .kpi-sub    {{ font: 400 11px system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; fill: {t["text_secondary"]}; }}
    .axis       {{ font: 500 10.5px system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; fill: {t["text_secondary"]}; }}
    .ytick      {{ font: 400 9.5px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; fill: {t["text_secondary"]}; opacity: 0.72; }}
    .streak-tag {{ font: 600 8.5px system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; fill: {t["purple_soft"]}; letter-spacing: 0.7px; }}
  </style>

  <rect x="0.5" y="0.5" width="839" height="227" rx="10" ry="10" fill="url(#cardBg)" stroke="{t["card_border"]}" stroke-width="1" />

  <g clip-path="url(#cardClip)">
    <rect x="0" y="0" width="840" height="228" fill="url(#topGlow)" />
    <rect x="0" y="0" width="840" height="228" fill="url(#bottomRightGlow)" />
    <rect x="140" y="0.5" width="560" height="1.5" rx="0.75" fill="url(#topGlint)" opacity="0.6" />
  </g>

  <g fill="none" stroke-width="1.15" opacity="{t["corner_opacity"]}">
    <path d="M 10 22 L 10 10 L 22 10" stroke="{t["crimson"]}" />
    <path d="M 830 206 L 830 218 L 818 218" stroke="{t["purple"]}" />
  </g>

  <!-- Header -->
  <polygon points="27.5,27.5 31,31 27.5,34.5 24,31" fill="{t["crimson"]}" />
  <text x="39" y="35.5" class="title">Longest streak: <tspan fill="{t["crimson_bright"]}">{longest} {day_word}</tspan> in a row</text>
  <text x="24" y="54.5" class="sub">{xml_escape(subtitle)}</text>

  <text x="816" y="35.5" text-anchor="end"><tspan class="kpi">{format_number(total_contribs)}</tspan><tspan class="kpi-label"> contributions</tspan></text>
  <text x="816" y="54.5" text-anchor="end" class="kpi-sub">Last 12 months &#xB7; Peak {peak_week}/wk</text>

  <line x1="24" y1="68" x2="816" y2="68" stroke="{t["divider"]}" stroke-width="1" />

  <!-- Gridlines -->
  <line x1="{x_left:.0f}" y1="{y_top:.0f}" x2="{x_right:.0f}" y2="{y_top:.0f}" stroke="{t["grid"]}" stroke-opacity="0.5" stroke-width="1" stroke-dasharray="3 4" />
  <line x1="{x_left:.0f}" y1="{y_mid:.0f}" x2="{x_right:.0f}" y2="{y_mid:.0f}" stroke="{t["grid"]}" stroke-opacity="0.5" stroke-width="1" stroke-dasharray="3 4" />
  <line x1="{x_left:.0f}" y1="{y_bottom:.0f}" x2="{x_right:.0f}" y2="{y_bottom:.0f}" stroke="{t["grid"]}" stroke-opacity="0.9" stroke-width="1" />

  <text x="{x_right + 6:.0f}" y="{y_top + 3:.0f}" class="ytick">{top_val}</text>
  <text x="{x_right + 6:.0f}" y="{y_mid + 3:.0f}" class="ytick">{mid_val}</text>
  <text x="{x_right + 6:.0f}" y="{y_bottom + 3:.0f}" class="ytick">0</text>

  <!-- Longest streak highlight band -->
{streak_band_svg}

  <!-- Area & curve -->
  <path d="{area_d}" fill="url(#areaGrad)" />
  <path d="{line_d}" fill="none" stroke="url(#lineGrad)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />

  <!-- Peak marker -->
{peak_marker_svg}

  <!-- Month labels -->
{chr(10).join(month_labels)}
</svg>
"""


def render_radar_svg(metrics: dict[str, Any], mode: str) -> str:
    """Render activity-radar-{dark,light}.svg (840x264)."""
    t = THEMES[mode]
    axes: list[tuple[str, int]] = metrics["axes"]
    line1, line2 = metrics["summary_lines"]
    active_days = metrics["active_days"]
    total_days = metrics["total_days"]
    dominant = metrics["dominant_axis"]

    summary_plain = f"{line1} {line2}"
    axis_summary = ", ".join(f"{name}: {val}" for name, val in axes)
    aria = f"GitHub Activity Radar — {summary_plain} ({axis_summary}, last 12 months, logarithmic scale)."

    cx, cy = 215.0, 146.5
    radius = 87.0
    arcane_r = 94.0
    angles_deg = (-90.0, -18.0, 54.0, 126.0, 198.0)

    def polar(r: float, deg: float) -> tuple[float, float]:
        rad = math.radians(deg)
        return cx + r * math.cos(rad), cy + r * math.sin(rad)

    # Outer Fate arcane circle + 5 discreet axis ticks
    arcane_ticks: list[str] = []
    for a in angles_deg:
        tx1, ty1 = polar(arcane_r - 1.0, a)
        tx2, ty2 = polar(arcane_r + 2.0, a)
        arcane_ticks.append(
            f'  <line x1="{tx1:.2f}" y1="{ty1:.2f}" x2="{tx2:.2f}" y2="{ty2:.2f}" stroke="{t["arcane_ring"]}" stroke-opacity="{t["arcane_tick_opacity"]}" stroke-width="0.85" />'
        )

    # 4 concentric pentagon rings
    ring_polys: list[str] = []
    for level_idx, frac in enumerate((0.25, 0.50, 0.75, 1.00)):
        pts = " ".join(f"{x:.2f},{y:.2f}" for x, y in (polar(radius * frac, a) for a in angles_deg))
        opacity = "0.95" if level_idx == 3 else "0.52"
        width = "1.15" if level_idx == 3 else "0.8"
        ring_polys.append(
            f'  <polygon points="{pts}" fill="none" stroke="{t["radar_grid"]}" stroke-opacity="{opacity}" stroke-width="{width}" />'
        )

    # Subtle radial lines connecting center to the 5 outer vertices
    spokes: list[str] = []
    for a in angles_deg:
        ox, oy = polar(radius, a)
        spokes.append(
            f'  <line x1="{cx:.2f}" y1="{cy:.2f}" x2="{ox:.2f}" y2="{oy:.2f}" stroke="{t["radar_spoke"]}" stroke-opacity="{t["radar_spoke_opacity"]}" stroke-width="0.9" />\n'
            f'  <circle cx="{ox:.2f}" cy="{oy:.2f}" r="1.4" fill="{t["radar_spoke"]}" opacity="0.8" />'
        )

    # Logarithmic normalized vertices with visual floor
    log_vals = [math.log1p(v) for _, v in axes]
    max_log = max(max(log_vals), math.log1p(10))

    data_pts: list[tuple[float, float]] = []
    for (_, val), lv, a in zip(axes, log_vals, angles_deg):
        if val <= 0:
            ratio = 0.14
        else:
            ratio = 0.20 + 0.80 * (lv / max_log)
        data_pts.append(polar(radius * ratio, a))

    data_poly_str = " ".join(f"{x:.2f},{y:.2f}" for x, y in data_pts)

    vertex_nodes: list[str] = []
    for idx, (vx, vy) in enumerate(data_pts):
        accent = t["crimson_bright"] if idx % 2 == 0 else t["purple_bright"]
        vertex_nodes.append(
            f'  <circle cx="{vx:.2f}" cy="{vy:.2f}" r="5.5" fill="{accent}" opacity="0.26" />\n'
            f'  <circle cx="{vx:.2f}" cy="{vy:.2f}" r="3.0" fill="{t["node_core"]}" stroke="{accent}" stroke-width="1.6" />'
        )

    # Axis labels (secondary) + numeric values (primary crisp highlight)
    label_specs = (
        (cx, 24.5, "middle"),          # Top: Commits
        (317.0, 113.0, "start"),       # Upper-right: Pull requests
        (292.0, 219.0, "start"),       # Lower-right: Reviews
        (138.0, 219.0, "end"),         # Lower-left: Issues
        (113.0, 113.0, "end"),         # Upper-left: New repos
    )
    label_svgs: list[str] = []
    for (name, val), (lx, ly, anchor) in zip(axes, label_specs):
        label_svgs.append(
            f'  <text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" class="axis-name">{xml_escape(name)}</text>\n'
            f'  <text x="{lx:.1f}" y="{ly + 16.0:.1f}" text-anchor="{anchor}" class="axis-val">{format_number(val)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 264" width="840" height="264" role="img" aria-label="{xml_escape(aria)}">
  <defs>
    <linearGradient id="cardBg" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="0" y2="264">
      <stop offset="0%" stop-color="{t["card_bg_top"]}" />
      <stop offset="100%" stop-color="{t["card_bg_bottom"]}" />
    </linearGradient>
    <linearGradient id="pillBg" gradientUnits="userSpaceOnUse" x1="0" y1="188" x2="0" y2="228">
      <stop offset="0%" stop-color="{t["pill_bg_top"]}" />
      <stop offset="100%" stop-color="{t["pill_bg_bottom"]}" />
    </linearGradient>
    <linearGradient id="topGlint" gradientUnits="userSpaceOnUse" x1="140" y1="0" x2="700" y2="0">
      <stop offset="0%" stop-color="{t["purple"]}" stop-opacity="0" />
      <stop offset="28%" stop-color="{t["purple"]}" stop-opacity="0.8" />
      <stop offset="50%" stop-color="{t["crimson"]}" stop-opacity="1" />
      <stop offset="72%" stop-color="{t["purple"]}" stop-opacity="0.8" />
      <stop offset="100%" stop-color="{t["purple"]}" stop-opacity="0" />
    </linearGradient>
    <radialGradient id="radarAura" cx="26%" cy="55%" r="38%">
      <stop offset="0%" stop-color="{t["purple"]}" stop-opacity="{t["radar_aura_opacity"]}" />
      <stop offset="55%" stop-color="{t["crimson"]}" stop-opacity="0.045" />
      <stop offset="100%" stop-color="{t["glow_fade"]}" stop-opacity="0" />
    </radialGradient>
    <radialGradient id="bottomRightGlow" cx="94%" cy="94%" r="36%">
      <stop offset="0%" stop-color="{t["crimson"]}" stop-opacity="{t["bottom_glow_opacity"]}" />
      <stop offset="100%" stop-color="{t["glow_fade"]}" stop-opacity="0" />
    </radialGradient>
    <linearGradient id="radarFill" gradientUnits="userSpaceOnUse" x1="128" y1="59" x2="302" y2="217">
      <stop offset="0%" stop-color="{t["crimson_bright"]}" stop-opacity="{t["radar_fill_a_opacity"]}" />
      <stop offset="100%" stop-color="{t["purple"]}" stop-opacity="{t["radar_fill_b_opacity"]}" />
    </linearGradient>
    <linearGradient id="radarStroke" gradientUnits="userSpaceOnUse" x1="128" y1="59" x2="302" y2="217">
      <stop offset="0%" stop-color="{t["crimson_bright"]}" />
      <stop offset="100%" stop-color="{t["purple_bright"]}" />
    </linearGradient>
    <linearGradient id="bladeAccent" gradientUnits="userSpaceOnUse" x1="470" y1="132" x2="646" y2="132">
      <stop offset="0%" stop-color="{t["crimson_bright"]}" stop-opacity="0.95" />
      <stop offset="55%" stop-color="{t["purple_bright"]}" stop-opacity="0.7" />
      <stop offset="100%" stop-color="{t["purple"]}" stop-opacity="0" />
    </linearGradient>
    <clipPath id="cardClip">
      <rect x="0.5" y="0.5" width="839" height="263" rx="10" ry="10" />
    </clipPath>
  </defs>

  <style>
    .eyebrow   {{ font: 600 10px system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; fill: {t["text_secondary"]}; letter-spacing: 1.5px; }}
    .headline  {{ font-family: Georgia, "Times New Roman", serif; font-size: 22px; font-weight: 600; fill: {t["text_primary"]}; stroke: {t["text_title_stroke"]}; stroke-width: {t["title_stroke_width"]}; paint-order: stroke fill; letter-spacing: 0.4px; }}
    .body      {{ font: 400 12px system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; fill: {t["text_secondary"]}; }}
    .axis-name {{ font: 500 10.5px system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; fill: {t["text_secondary"]}; }}
    .axis-val  {{ font: 700 13px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; fill: {t["text_primary"]}; }}
    .stat-lbl  {{ font: 600 9.5px system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; fill: {t["text_secondary"]}; letter-spacing: 0.9px; }}
    .stat-val  {{ font: 600 12.5px system-ui, -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; fill: {t["text_primary"]}; }}
  </style>

  <rect x="0.5" y="0.5" width="839" height="263" rx="10" ry="10" fill="url(#cardBg)" stroke="{t["card_border"]}" stroke-width="1" />

  <g clip-path="url(#cardClip)">
    <rect x="0" y="0" width="840" height="264" fill="url(#radarAura)" />
    <rect x="0" y="0" width="840" height="264" fill="url(#bottomRightGlow)" />
    <rect x="140" y="0.5" width="560" height="1.5" rx="0.75" fill="url(#topGlint)" opacity="0.6" />
  </g>

  <g fill="none" stroke-width="1.15" opacity="{t["corner_opacity"]}">
    <path d="M 10 22 L 10 10 L 22 10" stroke="{t["crimson"]}" />
    <path d="M 830 242 L 830 254 L 818 254" stroke="{t["purple"]}" />
  </g>

  <!-- Outer Fate Arcane Ring -->
  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{arcane_r:.1f}" fill="none" stroke="{t["arcane_ring"]}" stroke-opacity="{t["arcane_ring_opacity"]}" stroke-width="0.75" stroke-dasharray="5 4 1.5 4" />
{chr(10).join(arcane_ticks)}

  <!-- Radar Grid -->
{chr(10).join(ring_polys)}
{chr(10).join(spokes)}
  <polygon points="{cx:.1f},{cy - 3.2:.1f} {cx + 3.2:.1f},{cy:.1f} {cx:.1f},{cy + 3.2:.1f} {cx - 3.2:.1f},{cy:.1f}" fill="{t["purple"]}" opacity="0.62" />

  <!-- Radar Data Polygon -->
  <polygon points="{data_poly_str}" fill="none" stroke="url(#radarStroke)" stroke-width="5.2" stroke-opacity="{t["radar_halo_opacity"]}" stroke-linejoin="round" />
  <polygon points="{data_poly_str}" fill="url(#radarFill)" stroke="url(#radarStroke)" stroke-width="2.3" stroke-linejoin="round" />

  <!-- Radar Vertices -->
{chr(10).join(vertex_nodes)}

  <!-- Axis Labels -->
{chr(10).join(label_svgs)}

  <!-- Panel Divider -->
  <line x1="438" y1="26" x2="438" y2="238" stroke="{t["divider"]}" stroke-opacity="0.78" stroke-width="1" />

  <!-- Editorial Summary Panel -->
  <polygon points="473.5,47.0 477,50.5 473.5,54.0 470,50.5" fill="{t["crimson"]}" />
  <text x="486" y="54.0" class="eyebrow">ACTIVITY PROFILE &#xB7; 12M</text>

  <text x="470" y="86" class="headline">{xml_escape(line1)}</text>
  <text x="470" y="113" class="headline">{xml_escape(line2)}</text>

  <polygon points="470,132 638,131 646,132 638,133" fill="url(#bladeAccent)" />

  <text x="470" y="154" class="body">Contribution balance across commits, pull requests,</text>
  <text x="470" y="171" class="body">reviews, issues, and new repos on a logarithmic scale.</text>

  <!-- Summary Stat Pills -->
  <rect x="470" y="188" width="162" height="40" rx="8" fill="url(#pillBg)" stroke="{t["pill_border"]}" stroke-width="1" />
  <text x="482" y="203" class="stat-lbl">ACTIVE DAYS</text>
  <text x="482" y="219.5" class="stat-val">{active_days} <tspan fill="{t["text_secondary"]}" font-weight="400">/ {total_days}</tspan></text>

  <rect x="646" y="188" width="162" height="40" rx="8" fill="url(#pillBg)" stroke="{t["pill_border"]}" stroke-width="1" />
  <text x="658" y="203" class="stat-lbl">PRIMARY SIGNAL</text>
  <text x="658" y="219.5" class="stat-val">{xml_escape(dominant)}</text>
</svg>
"""


def is_ci_environment() -> bool:
    """Return True when running inside GitHub Actions or another CI environment."""
    ci_flag = os.getenv("CI", "").strip().lower() in {"1", "true", "yes"}
    gha_flag = os.getenv("GITHUB_ACTIONS", "").strip().lower() == "true"
    return ci_flag or gha_flag


def resolve_token() -> tuple[str, str]:
    """Resolve GitHub API token and non-sensitive source label."""
    gh_token = (os.getenv("GH_TOKEN") or "").strip()
    github_token = (os.getenv("GITHUB_TOKEN") or "").strip()
    token = gh_token or github_token

    explicit_source = (os.getenv("TOKEN_SOURCE") or "").strip()
    if token:
        if explicit_source:
            source = explicit_source
        elif gh_token:
            source = "GH_TOKEN"
        else:
            source = "GITHUB_TOKEN"
    else:
        source = "NONE"

    return token, source


def redact_secret(message: str, secret: str) -> str:
    """Ensure the API token is never printed to logs."""
    if secret and secret in message:
        return message.replace(secret, "***REDACTED***")
    return message


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate dark/light GitHub activity SVGs (Longest Streak + Pentagonal Radar)."
    )
    parser.add_argument(
        "--username",
        default=os.getenv("GITHUB_USERNAME", "xdevPablo"),
        help="GitHub username to query (default: GITHUB_USERNAME env or xdevPablo).",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Generate SVGs using deterministic demo data instead of calling the GitHub API.",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Output directory for generated SVGs (default: <repo>/assets).",
    )
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parent.parent
    out_dir = Path(args.output_dir) if args.output_dir else repo_root / "assets"
    out_dir.mkdir(parents=True, exist_ok=True)

    ci_mode = is_ci_environment()
    token, token_source = resolve_token()
    window_label = "demo-365d"

    if args.demo:
        if ci_mode:
            print(
                "[activity] ERROR: --demo mode is forbidden in CI environments; refusing to generate fake data.",
                file=sys.stderr,
            )
            return 1
        token_source = "DEMO"
        print(f"[activity] Generating SVGs in --demo mode for '{args.username}'.")
        collection = build_demo_activity()
    elif token:
        print(
            f"[activity] Fetching 12-month GraphQL activity for '{args.username}' "
            f"(token_source={token_source})..."
        )
        if token_source == "GITHUB_TOKEN":
            print(
                "[activity] NOTE: Using GITHUB_TOKEN fallback — private/restricted contributions "
                "may be excluded unless secrets.METRICS_TOKEN (PAT with read:user/repo) is configured."
            )
        try:
            collection, from_iso, to_iso = fetch_github_activity(args.username, token)
            window_label = f"{from_iso}..{to_iso}"
        except Exception as exc:
            safe_msg = redact_secret(str(exc), token)
            print(f"[activity] ERROR: {safe_msg}", file=sys.stderr)
            return 1
    else:
        if ci_mode:
            print(
                "[activity] ERROR: Neither GH_TOKEN nor GITHUB_TOKEN is set in CI environment; "
                "refusing to fall back to --demo.",
                file=sys.stderr,
            )
            return 1
        token_source = "DEMO_LOCAL_FALLBACK"
        print("[activity] No GH_TOKEN/GITHUB_TOKEN found locally; falling back to --demo data.")
        collection = build_demo_activity()

    metrics = compute_metrics(collection)

    outputs = {
        "activity-streak-dark.svg": render_streak_svg(metrics, "dark"),
        "activity-streak-light.svg": render_streak_svg(metrics, "light"),
        "activity-radar-dark.svg": render_radar_svg(metrics, "dark"),
        "activity-radar-light.svg": render_radar_svg(metrics, "light"),
    }

    for filename, svg_content in outputs.items():
        target = out_dir / filename
        target.write_text(svg_content, encoding="utf-8", newline="\n")
        print(f"[activity] Wrote {target}")

    print(
        f"[activity] Audit summary — user={args.username} | token_source={token_source} | window={window_label}\n"
        f"[activity]   totalContributions={metrics['total_contributions']} | "
        f"restrictedContributionsCount={metrics['restricted_contributions']}\n"
        f"[activity]   commits={metrics['commits']} (public={metrics['public_commits']} + "
        f"restricted={metrics['restricted_contributions']}) | PRs={metrics['prs']} | "
        f"reviews={metrics['reviews']} | issues={metrics['issues']} | new_repos={metrics['new_repos']}\n"
        f"[activity]   longest_streak={metrics['longest_streak']}d | "
        f"active_days={metrics['active_days']}/{metrics['total_days']} | "
        f"peak_week={metrics['peak_week']}/wk"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
