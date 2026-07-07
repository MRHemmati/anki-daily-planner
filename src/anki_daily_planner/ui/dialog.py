"""
PyQt Dialog for displaying the Daily Study Plan.
"""
from aqt import mw
from aqt.qt import QDialog, QVBoxLayout, QLabel, QTextBrowser, QPushButton, Qt
from ..data.stats import get_due_counts_by_deck, get_average_review_times
from ..planner import generate_study_plan

class PlannerDialog(QDialog):
    def __init__(self, plan_data, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Daily Study Plan")
        self.resize(600, 500)
        self.plan_data = plan_data
        
        layout = QVBoxLayout()
        
        # Header
        header = QLabel("<h2>Your Cognitive Study Plan</h2>")
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(header)
        
        # Content
        content = QTextBrowser()
        content.setHtml(self._generate_html(plan_data))
        layout.addWidget(content)
        
        # Close Button
        btn = QPushButton("Got it!")
        btn.clicked.connect(self.accept)
        layout.addWidget(btn)
        
        self.setLayout(layout)
        
    def _generate_html(self, data):
        is_dark = mw.pm.night_mode()
        
        if is_dark:
            css = """
            body { font-family: -apple-system, system-ui, sans-serif; font-size: 14px; line-height: 1.6; background-color: #2c2c2c; color: #e0e0e0; }
            .summary { background: #1e3a5f; padding: 15px; border-radius: 8px; margin-bottom: 20px; }
            .highlight { font-weight: bold; color: #80c2ff; font-size: 1.1em; }
            .warning { background: #5c4000; color: #ffeb99; padding: 10px; border-radius: 6px; margin: 10px 0; }
            .block { background: #3a3a3a; border: 1px solid #555; padding: 12px; margin-bottom: 10px; border-radius: 6px; }
            .block-title { font-weight: bold; color: #e0e0e0; font-size: 1.1em; margin-bottom: 5px; }
            table { width: 100%; border-collapse: collapse; margin-top: 20px; }
            th, td { text-align: left; padding: 8px; border-bottom: 1px solid #555; }
            th { background-color: #3a3a3a; border-color: #555; }
            """
        else:
            css = """
            body { font-family: -apple-system, system-ui, sans-serif; font-size: 14px; line-height: 1.6; color: #333; }
            .summary { background: #f0f7ff; padding: 15px; border-radius: 8px; margin-bottom: 20px; }
            .highlight { font-weight: bold; color: #0056b3; font-size: 1.1em; }
            .warning { background: #fff3cd; color: #856404; padding: 10px; border-radius: 6px; margin: 10px 0; }
            .block { background: #f8f9fa; border: 1px solid #dee2e6; padding: 12px; margin-bottom: 10px; border-radius: 6px; }
            .block-title { font-weight: bold; color: #2c3e50; font-size: 1.1em; margin-bottom: 5px; }
            table { width: 100%; border-collapse: collapse; margin-top: 20px; }
            th, td { text-align: left; padding: 8px; border-bottom: 1px solid #ddd; }
            th { background-color: #f8f9fa; }
            """
            
        html = f"""
        <style>
            {css}
        </style>
        
        <div class="summary">
            You have <b>{data['total_cards']} cards</b> due today.<br>
            Raw Estimate: {data['base_minutes']:.1f} minutes.<br>
            <span class="highlight">Fatigue-Adjusted Estimate: {data['adjusted_minutes']:.1f} minutes.</span>
        </div>
        """
        
        if data['adjusted_minutes'] > data['base_minutes']:
            html += f"""
            <div class="warning">
                ⚠️ <b>High Volume Detected:</b> Your plan includes a cognitive fatigue buffer because reviewing {data['total_cards']} cards decreases your speed over time. 
            </div>
            """
            
        html += "<h3>Recommended Spaced Schedule</h3>"
        html += "<p><i>To maximize retention, distribute these blocks across the day and interleave (mix) your decks within each block.</i></p>"
        
        for block in data['blocks']:
            html += f"""
            <div class="block">
                <div class="block-title">🕒 {block['label']}</div>
                Focus Time: ~{block['duration']:.1f} minutes
            </div>
            """
            
        html += """
        <h3>Deck Breakdown</h3>
        <table>
            <tr><th>Deck</th><th>Due</th><th>Avg Speed (s/card)</th><th>Est. Time (min)</th></tr>
        """
        for est in data['deck_estimates']:
            html += f"<tr><td>{est['name']}</td><td>{est['count']}</td><td>{est['avg_seconds']:.1f}</td><td>{est['estimated_minutes']:.1f}</td></tr>"
            
        html += "</table>"
        return html

def show_planner_dialog():
    # 1. Get Data
    deck_counts = get_due_counts_by_deck(mw.col)
    deck_averages, global_avg = get_average_review_times(mw.col, days_history=30)
    
    # 2. Generate Plan
    plan_data = generate_study_plan(deck_counts, deck_averages, global_avg)
    
    # 3. Show UI
    dialog = PlannerDialog(plan_data, mw)
    dialog.exec()
