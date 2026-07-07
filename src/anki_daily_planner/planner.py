"""
Cognitive science based planning engine.
"""

def calculate_fatigue_adjusted_time(base_minutes, total_cards):
    """
    Applies a non-linear fatigue penalty for high volume days.
    """
    # E.g., for every 100 cards beyond the first 100, add a 5% time penalty, capped at 30%
    if total_cards <= 100:
        return base_minutes
        
    extra_hundreds = (total_cards - 100) / 100.0
    penalty_percent = min(extra_hundreds * 0.05, 0.30)
    
    return base_minutes * (1.0 + penalty_percent)

def generate_study_plan(deck_counts, deck_averages, global_avg):
    """
    Generates a structured plan based on due cards and average times.
    """
    total_cards = 0
    base_time_ms = 0
    deck_estimates = []
    
    for did, data in deck_counts.items():
        count = data["count"]
        name = data["name"]
        
        avg_ms = deck_averages.get(did, global_avg)
        deck_time_ms = count * avg_ms
        
        total_cards += count
        base_time_ms += deck_time_ms
        
        deck_estimates.append({
            "name": name,
            "count": count,
            "estimated_minutes": deck_time_ms / 60000.0,
            "avg_seconds": avg_ms / 1000.0
        })
        
    base_minutes = base_time_ms / 60000.0
    adjusted_minutes = calculate_fatigue_adjusted_time(base_minutes, total_cards)
    
    # Generate Blocks
    # We aim for blocks of ~30 minutes.
    block_target = 30.0
    num_blocks = max(1, int(round(adjusted_minutes / block_target)))
    actual_block_time = adjusted_minutes / num_blocks
    
    # Chronological time-of-day distribution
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
        "deck_estimates": deck_estimates,
        "blocks": blocks
    }
