"""
Tests for the planner algorithm.
"""
import pytest
from anki_daily_planner.planner import calculate_fatigue_adjusted_time, generate_study_plan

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

def test_generate_study_plan():
    deck_counts = {
        1: {"name": "Deck A", "count": 200},
        2: {"name": "Deck B", "count": 100},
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
    
    # Adjusted Time: 300 cards -> 200 extra -> 10% penalty
    # 53.33 * 1.10 = 58.66 mins
    assert round(plan["adjusted_minutes"], 2) == 58.67
    
    # Blocks: 58.66 / 30 = 1.95 -> 2 blocks
    assert len(plan["blocks"]) == 2
    assert plan["blocks"][0]["label"] == "Block 1 (Morning)"
    assert round(plan["blocks"][0]["duration"], 1) == 29.3
