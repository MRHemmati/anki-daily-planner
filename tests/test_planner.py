"""
Tests for the planner algorithm.
"""
import pytest
from anki_daily_planner.data.stats import build_fatigue_profile_from_rows
from anki_daily_planner.planner import (
    calculate_fatigue_adjusted_time,
    calculate_retention_overhead,
    generate_study_plan,
    get_fatigue_adjustment,
)


# --- Principle 1: Cognitive Fatigue ---

def test_fatigue_penalty_low_volume():
    """No penalty for under 100 cards."""
    # 50 cards, 10 min base
    adjusted = calculate_fatigue_adjusted_time(10.0, 50)
    assert adjusted == 10.0

def test_fatigue_penalty_high_volume():
    """Penalty scales for high volume."""
    # 300 cards = +10% penalty (since it's 200 extra, 2 extra hundreds = 2 * 0.05 = 0.10)
    adjusted = calculate_fatigue_adjusted_time(30.0, 300)
    assert adjusted == 33.0

def test_fatigue_penalty_max_cap():
    """Penalty is capped at 30%."""
    # 1000 cards = +45% theoretically, but capped at 30%
    adjusted = calculate_fatigue_adjusted_time(100.0, 1000)
    assert adjusted == 130.0

def test_adaptive_fatigue_profile_weights_session_bins():
    """A learned profile applies position-bin multipliers across the session."""
    profile = {
        "source": "adaptive",
        "bins": [
            {"start": 1, "end": 100, "multiplier": 1.0, "samples": 100},
            {"start": 101, "end": 200, "multiplier": 1.1, "samples": 100},
            {"start": 201, "end": None, "multiplier": 1.2, "samples": 100},
        ],
    }

    adjusted = calculate_fatigue_adjusted_time(30.0, 300, profile)

    # Weighted multiplier: (100*1.0 + 100*1.1 + 100*1.2) / 300 = 1.10
    assert round(adjusted, 2) == 33.0

def test_build_fatigue_profile_learns_personal_slowdown_start():
    """Synthetic sessions with later slowdowns should produce an adaptive profile."""
    rows = []
    base_timestamp = 1_704_110_400_000
    day_ms = 24 * 60 * 60 * 1000

    for day in range(5):
        timestamp = base_timestamp + (day * day_ms)
        for position in range(1, 601):
            review_time_ms = 10000 if position <= 400 else 11000
            rows.append((timestamp, 1, review_time_ms, 1))
            timestamp += review_time_ms + 1000

    profile = build_fatigue_profile_from_rows(
        rows,
        days_history=30,
        session_gap_minutes=20,
    )

    assert profile["source"] == "adaptive"
    assert profile["long_sessions_analyzed"] == 5
    assert profile["long_days_analyzed"] == 5
    assert 400 <= profile["slowdown_start"] <= 450
    assert profile["aggregation"] == "day-median-dose"
    assert max(fatigue_bin["multiplier"] for fatigue_bin in profile["bins"]) >= 1.09

def test_build_fatigue_profile_uses_minimum_dose_unit_for_lower_volume_user():
    """10% of typical daily volume is floored so tiny count changes do not jump."""
    rows = []
    base_timestamp = 1_704_110_400_000
    day_ms = 24 * 60 * 60 * 1000

    for day in range(5):
        timestamp = base_timestamp + (day * day_ms)
        for position in range(1, 121):
            review_time_ms = 10000 if position <= 100 else 11000
            rows.append((timestamp, 1, review_time_ms, 1))
            timestamp += review_time_ms + 1000

    profile = build_fatigue_profile_from_rows(
        rows,
        days_history=30,
        session_gap_minutes=20,
    )

    assert profile["source"] == "adaptive"
    assert profile["typical_daily_reviews"] == 120
    assert profile["dose_unit"] == 25

def test_build_fatigue_profile_dose_penalties_come_from_revlog():
    """Dose-band multipliers should follow observed slowdown ratios from revlog."""
    rows = []
    base_timestamp = 1_704_110_400_000
    day_ms = 24 * 60 * 60 * 1000

    for day in range(5):
        timestamp = base_timestamp + (day * day_ms)
        for position in range(1, 501):
            if position <= 100:
                review_time_ms = 10000
            elif position <= 200:
                review_time_ms = 11000
            elif position <= 300:
                review_time_ms = 12000
            else:
                review_time_ms = 13000
            rows.append((timestamp, 1, review_time_ms, 1))
            timestamp += review_time_ms + 1000

    profile = build_fatigue_profile_from_rows(
        rows,
        days_history=30,
        session_gap_minutes=20,
    )

    assert profile["source"] == "adaptive"
    assert profile["typical_daily_reviews"] == 500
    assert profile["dose_unit"] == 50
    assert profile["aggregation"] == "day-median-dose"

    observed_multipliers = [
        fatigue_bin["multiplier"]
        for fatigue_bin in profile["bins"]
        if fatigue_bin["start"] >= profile["slowdown_start"]
    ]
    assert 1.1 in observed_multipliers
    assert 1.2 in observed_multipliers
    assert 1.3 in observed_multipliers

    multiplier_150 = get_fatigue_adjustment(150, profile)["multiplier"]
    multiplier_300 = get_fatigue_adjustment(300, profile)["multiplier"]
    multiplier_500 = get_fatigue_adjustment(500, profile)["multiplier"]
    assert multiplier_150 < multiplier_300 < multiplier_500

def test_build_fatigue_profile_does_not_overweight_one_large_day():
    """One unusual high-volume day should not dominate many normal days."""
    rows = []
    base_timestamp = 1_704_110_400_000
    day_ms = 24 * 60 * 60 * 1000
    timestamp = base_timestamp

    # A single unusual day with three long, slow sessions.
    for _session in range(3):
        for position in range(1, 251):
            review_time_ms = 10000 if position <= 100 else 16000
            rows.append((timestamp, 1, review_time_ms, 1))
            timestamp += review_time_ms + 1000
        timestamp += 25 * 60 * 1000

    # Ten ordinary days with normal-sized sessions.
    for day in range(1, 11):
        timestamp = base_timestamp + (day * day_ms)
        for _position in range(1, 101):
            rows.append((timestamp, 1, 10000, 1))
            timestamp += 11000

    profile = build_fatigue_profile_from_rows(
        rows,
        days_history=30,
        session_gap_minutes=20,
    )

    assert profile["source"] == "default"
    assert profile["reason"] == "not enough long review days"
    assert profile["long_sessions_analyzed"] == 3
    assert profile["long_days_analyzed"] == 1


# --- Principle 4: Retention Overhead ---

def test_retention_overhead_perfect():
    """100% retention means zero re-review overhead."""
    overhead = calculate_retention_overhead(30.0, 1.0)
    assert overhead == 0.0

def test_retention_overhead_90pct():
    """90% retention: overhead = 30 * (0.1/0.9) * 0.5 ≈ 1.667 min."""
    overhead = calculate_retention_overhead(30.0, 0.90)
    assert round(overhead, 2) == 1.67

def test_retention_overhead_70pct():
    """70% retention (clamped floor): overhead = 30 * (0.3/0.7) * 0.5 ≈ 6.43 min."""
    overhead = calculate_retention_overhead(30.0, 0.70)
    assert round(overhead, 2) == 6.43

def test_retention_overhead_custom_discount():
    """Custom retry_time_discount changes the overhead proportionally."""
    overhead = calculate_retention_overhead(30.0, 0.90, retry_time_discount=1.0)
    # Without discount: 30 * (0.1/0.9) * 1.0 = 3.333
    assert round(overhead, 2) == 3.33


# --- Study Plan Generation ---

def test_generate_study_plan():
    deck_counts = {
        1: {"name": "Deck A", "count": 200, "new_count": 0, "review_count": 200},
        2: {"name": "Deck B", "count": 100, "new_count": 0, "review_count": 100},
    }
    deck_averages = {
        1: 10000, # 10 seconds per card
        # Deck B missing, uses global avg
    }
    global_avg = 12000 # 12 seconds per card
    
    plan = generate_study_plan(deck_counts, deck_averages, global_avg)
    
    assert plan["total_cards"] == 300
    
    # Base time: 
    # Deck A: 200 * 10s = 2000s = 33.33 mins
    # Deck B: 100 * 12s = 1200s = 20.0 mins
    # Total Base = 53.33 mins
    assert round(plan["base_minutes"], 2) == 53.33
    
    # Without retention data, no retention overhead
    assert plan["retention_rate"] is None
    assert plan["retention_overhead_minutes"] == 0.0
    
    # Adjusted Time: 300 cards -> 200 extra -> 10% penalty
    # 53.33 * 1.10 = 58.66 mins
    assert round(plan["adjusted_minutes"], 2) == 58.67
    
    # Blocks: 58.66 / 30 = 1.95 -> 2 blocks
    assert len(plan["blocks"]) == 2
    assert plan["blocks"][0]["label"] == "Block 1 (Morning)"
    assert round(plan["blocks"][0]["duration"], 1) == 29.3

def test_plan_with_retention():
    """Retention data adds overhead to the estimate."""
    deck_counts = {
        1: {"name": "Deck A", "count": 100, "new_count": 10, "review_count": 90},
    }
    deck_averages = {1: 10000}  # 10s per card
    global_avg = 10000
    deck_retentions = {1: 0.90}
    global_retention = 0.90
    
    plan = generate_study_plan(deck_counts, deck_averages, global_avg,
                               deck_retentions, global_retention)
    
    assert plan["retention_rate"] == 0.90
    
    # Review cards: 90 * 10s = 900s = 15 min
    # Retention overhead: 15 * (0.1/0.9) * 0.5 = 0.833 min
    assert round(plan["retention_overhead_minutes"], 2) == 0.83
    
    # Base: 100 * 10s = 16.67 min
    # With overhead: 16.67 + 0.83 = 17.50 min
    # Under 100 cards: no fatigue penalty
    assert round(plan["adjusted_minutes"], 2) == 17.50

def test_plan_without_retention_backward_compat():
    """Without retention data, plan works exactly as before."""
    deck_counts = {
        1: {"name": "Deck A", "count": 50, "new_count": 5, "review_count": 45},
    }
    deck_averages = {1: 10000}
    global_avg = 10000
    
    plan = generate_study_plan(deck_counts, deck_averages, global_avg)
    
    assert plan["retention_rate"] is None
    assert plan["retention_overhead_minutes"] == 0.0
    # 50 * 10s = 8.33 min, no fatigue (under 100 cards)
    assert round(plan["adjusted_minutes"], 2) == 8.33

def test_plan_new_cards_excluded_from_retention():
    """New cards should not contribute to retention overhead."""
    deck_counts = {
        1: {"name": "Deck A", "count": 100, "new_count": 100, "review_count": 0},
    }
    deck_averages = {1: 10000}
    global_avg = 10000
    deck_retentions = {1: 0.80}
    global_retention = 0.80
    
    plan = generate_study_plan(deck_counts, deck_averages, global_avg,
                               deck_retentions, global_retention)
    
    # All new cards, no review cards → no retention overhead
    assert plan["retention_overhead_minutes"] == 0.0

def test_generate_plan_uses_adaptive_fatigue_profile():
    """Study plans use an adaptive fatigue profile when one is available."""
    deck_counts = {
        1: {"name": "Deck A", "count": 300, "new_count": 0, "review_count": 300},
    }
    deck_averages = {1: 10000}
    global_avg = 10000
    profile = {
        "source": "adaptive",
        "bins": [
            {"start": 1, "end": 100, "multiplier": 1.0, "samples": 100},
            {"start": 101, "end": 200, "multiplier": 1.1, "samples": 100},
            {"start": 201, "end": None, "multiplier": 1.2, "samples": 100},
        ],
    }

    plan = generate_study_plan(
        deck_counts,
        deck_averages,
        global_avg,
        fatigue_profile=profile,
    )

    assert plan["fatigue_source"] == "adaptive"
    assert plan["fatigue_profile"] is profile
    assert round(plan["fatigue_multiplier"], 2) == 1.10
    assert round(plan["fatigue_buffer_minutes"], 2) == 5.0
    assert round(plan["adjusted_minutes"], 2) == 55.0
