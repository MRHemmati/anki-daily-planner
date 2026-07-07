"""
Cognitive science based planning engine.
Applies principles of Cognitive Fatigue, Distributed Practice (Spacing Effect), and Interleaving.
"""

def calculate_fatigue_adjusted_time(base_minutes, total_cards):
    """
    Principle 1: Cognitive Fatigue
    Human attention and processing speed degrade over a continuous session.
    This applies a non-linear fatigue penalty for high volume days.
    """
    # Base cognitive threshold is roughly 100 cards before speed degradation begins
    if total_cards <= 100:
        return base_minutes
        
    # Apply a 5% cognitive load penalty per 100 cards, capped at a 30% absolute reduction in speed
    extra_hundreds = (total_cards - 100) / 100.0
    penalty_percent = min(extra_hundreds * 0.05, 0.30)
    
    return base_minutes * (1.0 + penalty_percent)

def generate_study_plan(deck_counts, deck_averages, global_avg, target_speed_s=None):
    """
    Generates a structured plan based on due cards and average times.
    """
    total_cards = 0
    base_time_ms = 0
    actual_base_time_ms = 0
    deck_estimates = []
    
    for did, data in deck_counts.items():
        count = data["count"]
        name = data["name"]
        
        actual_avg_ms = deck_averages.get(did, global_avg)
        
        if target_speed_s is not None:
            avg_ms = target_speed_s * 1000.0
        else:
            avg_ms = actual_avg_ms
            
        deck_time_ms = count * avg_ms
        actual_base_time_ms += (count * actual_avg_ms)
        
        total_cards += count
        base_time_ms += deck_time_ms
        
        deck_estimates.append({
            "name": name,
            "count": count,
            "estimated_minutes": deck_time_ms / 60000.0,
            "avg_seconds": avg_ms / 1000.0,
            "actual_avg_seconds": actual_avg_ms / 1000.0
        })
        
    base_minutes = base_time_ms / 60000.0
    adjusted_minutes = calculate_fatigue_adjusted_time(base_minutes, total_cards)
    
    actual_base_minutes = actual_base_time_ms / 60000.0
    actual_adjusted_minutes = calculate_fatigue_adjusted_time(actual_base_minutes, total_cards)
    
    # Principle 2: Distributed Practice (Spacing Effect)
    # Target optimal focus blocks of ~30 minutes to maximize retention and prevent burnout.
    block_target = 30.0
    num_blocks = max(1, int(round(adjusted_minutes / block_target)))
    actual_block_time = adjusted_minutes / num_blocks
    
    # Principle 3: Interleaved Practice
    # Blocks are distributed across the day rather than consecutively.
    # The UI encourages the user to mix their decks during these blocks to strengthen retrieval pathways.
    labels = ["Morning", "Afternoon", "Evening", "Night"]
    
    blocks = []
    for i in range(num_blocks):
        # Distribute blocks evenly across the 4 time periods chronologically
        label_index = (i * len(labels)) // num_blocks
        label = labels[label_index]
        
        blocks.append({
            "label": f"Block {i+1} ({label})",
            "duration": actual_block_time
        })
        
    return {
        "total_cards": total_cards,
        "base_minutes": base_minutes,
        "adjusted_minutes": adjusted_minutes,
        "actual_adjusted_minutes": actual_adjusted_minutes,
        "deck_estimates": deck_estimates,
        "blocks": blocks,
        "simulated": target_speed_s is not None
    }
