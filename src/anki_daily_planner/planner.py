"""
Cognitive science based planning engine.
Applies principles of Cognitive Fatigue, Distributed Practice (Spacing Effect),
Interleaving, and Retention Overhead.
"""

DEFAULT_FATIGUE_THRESHOLD = 100
DEFAULT_FATIGUE_PENALTY_PER_100 = 0.05
DEFAULT_FATIGUE_CAP = 0.30


def _default_fatigue_multiplier(total_cards):
    if total_cards <= DEFAULT_FATIGUE_THRESHOLD:
        return 1.0

    extra_hundreds = (total_cards - DEFAULT_FATIGUE_THRESHOLD) / 100.0
    penalty_percent = min(
        extra_hundreds * DEFAULT_FATIGUE_PENALTY_PER_100,
        DEFAULT_FATIGUE_CAP,
    )
    return 1.0 + penalty_percent


def _learned_fatigue_multiplier(total_cards, fatigue_profile):
    if not fatigue_profile or fatigue_profile.get("source") != "adaptive":
        return None

    bins = fatigue_profile.get("bins") or []
    if total_cards <= 0 or not bins:
        return None

    weighted_multiplier = 0.0
    covered_cards = 0
    last_multiplier = 1.0

    for fatigue_bin in bins:
        start = int(fatigue_bin.get("start", 1))
        end = fatigue_bin.get("end")
        multiplier = max(float(fatigue_bin.get("multiplier", 1.0)), 1.0)
        last_multiplier = multiplier

        if total_cards < start:
            break

        effective_end = total_cards if end is None else min(int(end), total_cards)
        cards_in_bin = max(0, effective_end - start + 1)
        if cards_in_bin == 0:
            continue

        weighted_multiplier += cards_in_bin * multiplier
        covered_cards += cards_in_bin

    if covered_cards < total_cards:
        weighted_multiplier += (total_cards - covered_cards) * last_multiplier
        covered_cards = total_cards

    if covered_cards == 0:
        return None

    return max(weighted_multiplier / covered_cards, 1.0)


def get_fatigue_adjustment(total_cards, fatigue_profile=None):
    learned_multiplier = _learned_fatigue_multiplier(total_cards, fatigue_profile)
    if learned_multiplier is not None:
        return {
            "source": "adaptive",
            "multiplier": learned_multiplier,
            "profile": fatigue_profile,
        }

    return {
        "source": "default",
        "multiplier": _default_fatigue_multiplier(total_cards),
        "profile": fatigue_profile,
    }


def calculate_fatigue_adjusted_time(base_minutes, total_cards, fatigue_profile=None):
    """
    Principle 1: Cognitive Fatigue
    Human attention and processing speed degrade over a continuous session.
    This applies a learned session-fatigue profile when enough personal history
    exists, otherwise it falls back to the original conservative default curve.
    """
    adjustment = get_fatigue_adjustment(total_cards, fatigue_profile)
    return base_minutes * adjustment["multiplier"]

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
                        target_speed_s=None, fatigue_profile=None):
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
    pre_fatigue_minutes = base_minutes + retention_overhead_minutes
    fatigue_adjustment = get_fatigue_adjustment(total_cards, fatigue_profile)
    adjusted_minutes = pre_fatigue_minutes * fatigue_adjustment["multiplier"]
    
    actual_base_minutes = actual_base_time_ms / 60000.0
    actual_retention_overhead_minutes = actual_retention_overhead_ms / 60000.0
    actual_pre_fatigue_minutes = actual_base_minutes + actual_retention_overhead_minutes
    actual_adjusted_minutes = actual_pre_fatigue_minutes * fatigue_adjustment["multiplier"]
    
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
        "fatigue_source": fatigue_adjustment["source"],
        "fatigue_profile": fatigue_adjustment["profile"],
        "fatigue_multiplier": fatigue_adjustment["multiplier"],
        "fatigue_buffer_minutes": adjusted_minutes - pre_fatigue_minutes,
        "retention_rate": avg_retention,
        "retention_overhead_minutes": retention_overhead_minutes,
        "deck_estimates": deck_estimates,
        "blocks": blocks,
        "simulated": target_speed_s is not None
    }
