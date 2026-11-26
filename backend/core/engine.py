from dataclasses import dataclass
from datetime import datetime, timedelta
from math import ceil

@dataclass(frozen=True)
class EngineProfile:
    focus_minutes: int = 25
    start_friction: int = 50
    structure: int = 50
    stress_sensitivity: int = 50
    chronotype: str = "middle"
    daily_focus_cap: int = 180
    buffer_bonus: float = 0.0

def technique(profile):
    if profile.start_friction >= 65: return "microstart", 5
    if profile.focus_minutes >= 60: return "deep_block", 15
    if profile.focus_minutes <= 30 and profile.structure >= 50: return "pomodoro", 5
    return "flowtime", max(5, round(profile.focus_minutes / 5))

def schedule(*, now, tasks, profile, horizon_days=7):
    tech, base_break_minutes = technique(profile)
    break_minutes = ceil(base_break_minutes * (1 + max(0.0, min(0.15, profile.buffer_bonus))))
    blocks, unplaced, cursor, daily = [], [], now.replace(second=0, microsecond=0), {}
    for task in sorted(tasks, key=lambda t: (-getattr(t, "priority", 2), getattr(t, "order", 0), str(getattr(t, "id", "")))):
        remaining = task.est_minutes
        while remaining > 0:
            minutes = min(profile.focus_minutes, remaining)
            if remaining > profile.focus_minutes and remaining - minutes < 10: minutes = remaining
            placed = False
            for _ in range(horizon_days * 96):
                day = cursor.date(); day_total = daily.get(day, 0)
                if day_total + minutes > profile.daily_focus_cap:
                    cursor = datetime.combine(day + timedelta(days=1), cursor.time(), tzinfo=now.tzinfo); continue
                start, end = cursor, cursor + timedelta(minutes=minutes)
                if start >= now and start.hour >= 7 and (end.hour < 23 or (end.hour == 23 and end.minute == 0)):
                    reasons = [{"code": "FOCUS_LENGTH", "text": f"{minutes} minutes matches your focus rhythm."}]
                    if tech == "microstart": reasons.append({"code": "MICRO_START", "text": "Starting is the hard part, so this begins gently."})
                    if profile.buffer_bonus > 0: reasons.append({"code": "LEARNED_BUFFER", "text": f"A {round(profile.buffer_bonus*100)}% recovery buffer reflects your recent check-ins."})
                    blocks.append({"task": task, "start_at": start, "end_at": end, "technique": tech, "reasons": reasons})
                    daily[day] = day_total + minutes; cursor = end + timedelta(minutes=break_minutes); remaining -= minutes; placed = True; break
                cursor += timedelta(minutes=15)
            if not placed: unplaced.append({"task": task, "minutes": remaining, "reason": "No free slot in the planning horizon."}); break
    return blocks, unplaced

