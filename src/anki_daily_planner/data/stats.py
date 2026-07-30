"""
Data layer for extracting Anki stats and due counts.
"""

FATIGUE_BINS = (
    (1, 100),
    (101, 200),
    (201, 300),
    (301, 400),
    (401, 600),
    (601, 800),
    (801, 1000),
    (1001, None),
)
MIN_FATIGUE_SESSIONS = 3
MIN_FATIGUE_REVIEWS = 300
MIN_POST_BASELINE_REVIEWS = 60
MIN_BIN_SAMPLES = 25
BASELINE_POSITION_LIMIT = 100
MEANINGFUL_SLOWDOWN = 1.05
MAX_REVIEW_TIME_MS = 60000.0
MIN_REVIEW_TIME_MS = 250.0
MAX_LEARNED_MULTIPLIER = 1.50


def _median(values):
    ordered = sorted(values)
    count = len(ordered)
    if count == 0:
        return None
    midpoint = count // 2
    if count % 2:
        return ordered[midpoint]
    return (ordered[midpoint - 1] + ordered[midpoint]) / 2.0


def _clamp(value, lower, upper):
    return max(lower, min(float(value), upper))


def _bin_index_for_position(position):
    for index, (start, end) in enumerate(FATIGUE_BINS):
        if position >= start and (end is None or position <= end):
            return index
    return len(FATIGUE_BINS) - 1


def _bin_midpoint(fatigue_bin):
    start = fatigue_bin["start"]
    end = fatigue_bin["end"]
    if end is None:
        return float(start)
    return (start + end) / 2.0


def _round_to_nearest_10(value):
    return int(((value + 5) // 10) * 10)


def _default_fatigue_profile(reason, days_history, session_gap_minutes,
                             sessions_analyzed=0, reviews_analyzed=0,
                             long_sessions_analyzed=0):
    return {
        "source": "default",
        "reason": reason,
        "days_history": days_history,
        "session_gap_minutes": session_gap_minutes,
        "sessions_analyzed": sessions_analyzed,
        "reviews_analyzed": reviews_analyzed,
        "long_sessions_analyzed": long_sessions_analyzed,
    }


def _estimate_slowdown_start(bins):
    previous_midpoint = None
    previous_multiplier = 1.0

    for fatigue_bin in bins:
        midpoint = _bin_midpoint(fatigue_bin)
        multiplier = fatigue_bin["multiplier"]

        if fatigue_bin["end"] is not None and fatigue_bin["end"] <= BASELINE_POSITION_LIMIT:
            previous_midpoint = midpoint
            previous_multiplier = multiplier
            continue

        if fatigue_bin["samples"] < MIN_BIN_SAMPLES:
            continue

        if multiplier >= MEANINGFUL_SLOWDOWN:
            if previous_midpoint is not None and multiplier > previous_multiplier:
                fraction = (
                    (MEANINGFUL_SLOWDOWN - previous_multiplier)
                    / (multiplier - previous_multiplier)
                )
                estimate = previous_midpoint + fraction * (midpoint - previous_midpoint)
            else:
                estimate = fatigue_bin["start"]
            return _round_to_nearest_10(estimate)

        previous_midpoint = midpoint
        previous_multiplier = multiplier

    return None


def build_fatigue_profile_from_rows(rows, days_history=30, session_gap_minutes=20):
    """
    Learns a conservative within-session slowdown curve from revlog-like rows.
    Rows should contain: review timestamp ms, deck id, review time ms, revlog type.
    """
    if not rows:
        return _default_fatigue_profile(
            "no review history",
            days_history,
            session_gap_minutes,
        )

    gap_ms = session_gap_minutes * 60 * 1000
    sessions = []
    current_session = []
    previous_review_id = None

    for row in sorted(rows, key=lambda item: item[0]):
        review_id = row[0]
        did = row[1]
        review_time_ms = row[2]
        review_type = row[3] if len(row) > 3 else None

        if previous_review_id is not None and review_id - previous_review_id > gap_ms:
            if current_session:
                sessions.append(current_session)
            current_session = []

        current_session.append({
            "did": did,
            "type": review_type,
            "time_ms": _clamp(review_time_ms or 0, MIN_REVIEW_TIME_MS, MAX_REVIEW_TIME_MS),
            "position": len(current_session) + 1,
        })
        previous_review_id = review_id

    if current_session:
        sessions.append(current_session)

    reviews_analyzed = sum(len(session) for session in sessions)
    long_sessions = [
        session for session in sessions
        if len(session) > BASELINE_POSITION_LIMIT
    ]

    if reviews_analyzed < MIN_FATIGUE_REVIEWS:
        return _default_fatigue_profile(
            "not enough review history",
            days_history,
            session_gap_minutes,
            len(sessions),
            reviews_analyzed,
            len(long_sessions),
        )

    if len(long_sessions) < MIN_FATIGUE_SESSIONS:
        return _default_fatigue_profile(
            "not enough long review sessions",
            days_history,
            session_gap_minutes,
            len(sessions),
            reviews_analyzed,
            len(long_sessions),
        )

    early_times_by_key = {}
    all_times_by_key = {}
    early_global_times = []
    all_global_times = []

    for session in sessions:
        for review in session:
            key = (review["did"], review["type"])
            all_times_by_key.setdefault(key, []).append(review["time_ms"])
            all_global_times.append(review["time_ms"])

            if review["position"] <= BASELINE_POSITION_LIMIT:
                early_times_by_key.setdefault(key, []).append(review["time_ms"])
                early_global_times.append(review["time_ms"])

    global_baseline = (
        _median(early_global_times)
        if len(early_global_times) >= MIN_BIN_SAMPLES
        else _median(all_global_times)
    ) or 10000.0

    baselines = {}
    for key, all_times in all_times_by_key.items():
        early_times = early_times_by_key.get(key, [])
        if len(early_times) >= 10:
            baselines[key] = _median(early_times)
        elif len(all_times) >= MIN_BIN_SAMPLES:
            baselines[key] = _median(all_times)
        else:
            baselines[key] = global_baseline

    ratio_bins = [[] for _ in FATIGUE_BINS]
    for session in sessions:
        for review in session:
            key = (review["did"], review["type"])
            baseline = max(baselines.get(key, global_baseline), MIN_REVIEW_TIME_MS)
            ratio = _clamp(
                review["time_ms"] / baseline,
                0.50,
                MAX_LEARNED_MULTIPLIER,
            )
            ratio_bins[_bin_index_for_position(review["position"])].append(ratio)

    post_baseline_reviews = sum(
        len(ratios)
        for index, ratios in enumerate(ratio_bins)
        if FATIGUE_BINS[index][0] > BASELINE_POSITION_LIMIT
    )
    if post_baseline_reviews < MIN_POST_BASELINE_REVIEWS:
        return _default_fatigue_profile(
            "not enough post-baseline review history",
            days_history,
            session_gap_minutes,
            len(sessions),
            reviews_analyzed,
            len(long_sessions),
        )

    learned_bins = []
    previous_multiplier = 1.0

    for index, ratios in enumerate(ratio_bins):
        start, end = FATIGUE_BINS[index]
        samples = len(ratios)

        if index == 0:
            multiplier = 1.0
        elif samples >= MIN_BIN_SAMPLES:
            raw_multiplier = max(_median(ratios) or 1.0, 1.0)
            raw_multiplier = min(raw_multiplier, MAX_LEARNED_MULTIPLIER)
            evidence_weight = min(samples / 200.0, 1.0)
            multiplier = 1.0 + (raw_multiplier - 1.0) * evidence_weight
            multiplier = max(multiplier, previous_multiplier)
        else:
            multiplier = previous_multiplier

        multiplier = round(multiplier, 3)
        learned_bins.append({
            "start": start,
            "end": end,
            "multiplier": multiplier,
            "samples": samples,
        })
        previous_multiplier = multiplier

    confidence = "high" if len(long_sessions) >= 5 and post_baseline_reviews >= 500 else "medium"

    return {
        "source": "adaptive",
        "days_history": days_history,
        "session_gap_minutes": session_gap_minutes,
        "sessions_analyzed": len(sessions),
        "reviews_analyzed": reviews_analyzed,
        "long_sessions_analyzed": len(long_sessions),
        "post_baseline_reviews": post_baseline_reviews,
        "slowdown_start": _estimate_slowdown_start(learned_bins),
        "confidence": confidence,
        "bins": learned_bins,
    }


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


def get_fatigue_profile(col, days_history=30, session_gap_minutes=20):
    """
    Returns a per-user session fatigue profile learned from recent revlog data.
    Falls back to source="default" when there is not enough long-session history.
    """
    import time
    cutoff_time = int((time.time() - (days_history * 86400)) * 1000)

    query = f"""
        SELECT r.id, c.did, r.time, r.type
        FROM revlog r
        JOIN cards c ON r.cid = c.id
        WHERE r.id >= {cutoff_time} AND r.time > 0
        ORDER BY r.id
    """

    rows = col.db.all(query)
    return build_fatigue_profile_from_rows(
        rows,
        days_history=days_history,
        session_gap_minutes=session_gap_minutes,
    )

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
