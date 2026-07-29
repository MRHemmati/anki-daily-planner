"""
Cognitive science based planning engine.
Applies principles of Cognitive Fatigue, Distributed Practice (Spacing Effect),
Interleaving, and Retention Overhead.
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

def calculate_retention_overhead(base_minutes, retention_rate, retry_time_discount=0.5):
    """
    Principle 4: Retention Overhead
    Failed cards re-enter the learning queue and are reviewed again within the
    same session. The expected fraction of extra reviews per card is (1-r)/r
    (from the geometric series 1/r), but re-reviews are faster since the answer
    was just seen moments ago, so we apply a discount factor.
    
    Args:
        base_minutes: estimated time for review cards only (not new cards)
        retention_rate: fraction of reviews answered correctly (0.70 to 1.0)
        retry_time_discount: how fast re-reviews are relative to first reviews (0.5 = 50%)
    
    Returns:
        overhead_minutes: additional time from re-reviews
    """
    if retention_rate >= 1.0:
        return 0.0
    retry_fraction = (1.0 - retention_rate) / retention_rate
    overhead = base_minutes * retry_fraction * retry_time_discount
    return overhead

def generate_study_plan(deck_counts, deck_averages, global_avg,
                        deck_retentions=None, global_retention=None,
                        target_speed_s=None):
    """
    Generates a structured plan based on due cards and average times.
    """
    total_cards = 0
    base_time_ms = 0
    actual_base_time_ms = 0
    total_retention_overhead_ms = 0
    actual_retention_overhead_ms = 0
    deck_estimates = []
    
    # Weighted retention tracking for display
    weighted_retention_sum = 0.0
    weighted_retention_cards = 0
    
    for did, data in deck_counts.items():
        count = data["count"]
        name = data["name"]
        review_count = data.get("review_count", count)  # backward compat
        
        actual_avg_ms = deck_averages.get(did, global_avg)
        
        if target_speed_s is not None:
            avg_ms = target_speed_s * 1000.0
        else:
            avg_ms = actual_avg_ms
            
        deck_time_ms = count * avg_ms
        actual_base_time_ms += (count * actual_avg_ms)
        
        total_cards += count
        base_time_ms += deck_time_ms
        
        # Retention overhead: only for review+learning cards, not new cards
        retention = None
        if deck_retentions is not None:
            retention = deck_retentions.get(did, global_retention or 0.95)
        elif global_retention is not None:
            retention = global_retention
        
        deck_overhead_ms = 0.0
        actual_deck_overhead_ms = 0.0
        if retention is not None and review_count > 0:
            review_time_ms = review_count * avg_ms
            actual_review_time_ms = review_count * actual_avg_ms
            deck_overhead_ms = calculate_retention_overhead(
                review_time_ms / 60000.0, retention) * 60000.0
            actual_deck_overhead_ms = calculate_retention_overhead(
                actual_review_time_ms / 60000.0, retention) * 60000.0
            weighted_retention_sum += retention * review_count
            weighted_retention_cards += review_count
        
        total_retention_overhead_ms += deck_overhead_ms
        actual_retention_overhead_ms += actual_deck_overhead_ms
        
        deck_estimates.append({
            "name": name,
            "count": count,
            "estimated_minutes": deck_time_ms / 60000.0,
            "avg_seconds": avg_ms / 1000.0,
            "actual_avg_seconds": actual_avg_ms / 1000.0,
            "retention": retention,
        })
        
    base_minutes = base_time_ms / 60000.0
    retention_overhead_minutes = total_retention_overhead_ms / 60000.0
    adjusted_minutes = calculate_fatigue_adjusted_time(
        base_minutes + retention_overhead_minutes, total_cards)
    
    actual_base_minutes = actual_base_time_ms / 60000.0
    actual_retention_overhead_minutes = actual_retention_overhead_ms / 60000.0
    actual_adjusted_minutes = calculate_fatigue_adjusted_time(
        actual_base_minutes + actual_retention_overhead_minutes, total_cards)
    
    # Weighted average retention for display
    avg_retention = (weighted_retention_sum / weighted_retention_cards
                     if weighted_retention_cards > 0 else None)
    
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
        "retention_rate": avg_retention,
        "retention_overhead_minutes": retention_overhead_minutes,
        "deck_estimates": deck_estimates,
        "blocks": blocks,
        "simulated": target_speed_s is not None
    }

