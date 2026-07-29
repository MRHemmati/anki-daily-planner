"""
Data layer for extracting Anki stats and due counts.
"""

def get_due_counts_by_deck(col):
    """
    Returns a dictionary of due card counts grouped by deck ID.
    due counts include 'new' cards today, 'learning' cards, and 'review' cards.
    Each entry includes a breakdown: new_count (new cards) and review_count
    (learning + review cards) so the retention multiplier can target only reviews.
    
    col: Anki collection object (mw.col)
    """
    deck_counts = {}
    
    def traverse_tree(node):
        # A node's counts include all of its children's counts.
        # To avoid double-counting in our flat list, we need the *exclusive* count for this specific deck.
        total_due_inclusive = node.new_count + node.learn_count + node.review_count
        
        children_due_inclusive = 0
        children_new = 0
        children_learn = 0
        children_review = 0
        for child in node.children:
            children_due_inclusive += (child.new_count + child.learn_count + child.review_count)
            children_new += child.new_count
            children_learn += child.learn_count
            children_review += child.review_count
            
        exclusive_due = total_due_inclusive - children_due_inclusive
        exclusive_new = node.new_count - children_new
        exclusive_review = (node.learn_count + node.review_count) - (children_learn + children_review)
        
        if exclusive_due > 0:
            deck_counts[node.deck_id] = {
                "name": node.name,
                "count": exclusive_due,
                "new_count": exclusive_new,
                "review_count": exclusive_review,
            }
        
        for child in node.children:
            traverse_tree(child)
            
    # In modern Anki, deck_due_tree() returns the exact counts shown on the home screen,
    # respecting all limits like daily new/review limits set to 0.
    try:
        tree = col.sched.deck_due_tree()
        traverse_tree(tree)
    except Exception as e:
        # Fallback for very old Anki versions if needed, though min_point_version is 45
        pass
        
    return deck_counts

def get_average_review_times(col, days_history=30):
    """
    Returns average review time per deck in milliseconds based on the revlog.
    """
    import time
    cutoff_time = int((time.time() - (days_history * 86400)) * 1000)
    
    # revlog has: id (timestamp), cid (card id), usn, ease, ivl, lastIvl, factor, time (ms), type
    # We need to join with cards to get the did (deck id).
    
    query = f"""
        SELECT c.did, AVG(r.time), COUNT(r.id)
        FROM revlog r
        JOIN cards c ON r.cid = c.id
        WHERE r.id >= {cutoff_time}
        GROUP BY c.did
    """
    
    results = col.db.all(query)
    
    deck_averages = {}
    for did, avg_time_ms, count in results:
        # Ignore outliers or too few reviews
        if count >= 10:
            # Cap average time to a reasonable max (e.g. 60 seconds) to avoid inflated averages from AFK
            clamped_avg = min(avg_time_ms, 60000)
            deck_averages[did] = clamped_avg
            
    # Calculate a global average as a fallback for decks without enough history
    global_query = f"""
        SELECT AVG(time)
        FROM revlog
        WHERE id >= {cutoff_time}
    """
    global_res = col.db.scalar(global_query)
    global_avg = min(global_res or 10000, 60000) # Default to 10s if no history
    
    return deck_averages, global_avg

def get_retention_rates(col, days_history=30):
    """
    Returns per-deck retention rates and a global retention rate.
    Retention = fraction of reviews answered correctly (ease > 1).
    Only considers review-type entries (revlog type = 1) to exclude
    learning-step reps which would artificially deflate the rate.

    Returns: (deck_retentions: dict[int, float], global_retention: float)
    Retention values are clamped to [0.70, 1.0].
    """
    import time
    cutoff_time = int((time.time() - (days_history * 86400)) * 1000)

    # Per-deck retention
    query = f"""
        SELECT c.did,
               COUNT(CASE WHEN r.ease > 1 THEN 1 END) * 1.0 / COUNT(*) AS retention,
               COUNT(*) AS total
        FROM revlog r
        JOIN cards c ON r.cid = c.id
        WHERE r.id >= {cutoff_time} AND r.type = 1
        GROUP BY c.did
    """
    results = col.db.all(query)

    deck_retentions = {}
    for did, retention, total in results:
        # Require at least 20 reviews for a meaningful retention rate
        if total >= 20 and retention is not None:
            deck_retentions[did] = max(min(retention, 1.0), 0.70)

    # Global retention as fallback
    global_query = f"""
        SELECT COUNT(CASE WHEN ease > 1 THEN 1 END) * 1.0 / COUNT(*)
        FROM revlog
        WHERE id >= {cutoff_time} AND type = 1
    """
    global_res = col.db.scalar(global_query)
    global_retention = max(min(global_res or 0.90, 1.0), 0.70)

    return deck_retentions, global_retention
