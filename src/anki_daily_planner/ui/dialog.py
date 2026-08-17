"""
PyQt Dialog for displaying the Daily Study Plan.
"""
from aqt import mw
from aqt.qt import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QTextBrowser, QPushButton, QSlider, Qt, QCheckBox, QScrollArea, QWidget, QFrame
from ..data.stats import (
    get_average_review_times,
    get_due_counts_by_deck,
    get_fatigue_profile,
    get_retention_rates,
)
from ..planner import generate_study_plan

class PlannerDialog(QDialog):
    def __init__(self, deck_counts, deck_averages, global_avg,
                 deck_retentions, global_retention, fatigue_profile, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Daily Study Plan")
        self.resize(600, 650)
        
        self.deck_counts = deck_counts
        self.deck_averages = deck_averages
        self.global_avg = global_avg
        self.deck_retentions = deck_retentions
        self.global_retention = global_retention
        self.fatigue_profile = fatigue_profile
        
        layout = QVBoxLayout()
        
        # Header
        header = QLabel("<h2>Your Cognitive Study Plan</h2>")
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(header)
        
        # Simulator Control
        self.sim_label = QLabel("<b>Speed Simulator:</b> Actual Speed")
        layout.addWidget(self.sim_label)
        
        sim_layout = QHBoxLayout()
        self.sim_slider = QSlider(Qt.Orientation.Horizontal)
        
        actual_s = self.global_avg / 1000.0
        self.sim_slider.setRange(50, 600) # 5.0s to 60.0s
        self.sim_slider.setValue(int(actual_s * 10))
        self.sim_slider.valueChanged.connect(self.on_slider_change)
        
        sim_layout.addWidget(QLabel("🚀 Faster"))
        sim_layout.addWidget(self.sim_slider)
        sim_layout.addWidget(QLabel("Slower 🐢"))
        layout.addLayout(sim_layout)
        
        # Deck Filter
        filter_header = QHBoxLayout()
        filter_header.addWidget(QLabel("<b>📋 Decks:</b>"))
        select_all_btn = QPushButton("All")
        select_all_btn.setFixedWidth(40)
        select_all_btn.clicked.connect(self._select_all_decks)
        select_none_btn = QPushButton("None")
        select_none_btn.setFixedWidth(50)
        select_none_btn.clicked.connect(self._select_no_decks)
        filter_header.addWidget(select_all_btn)
        filter_header.addWidget(select_none_btn)
        filter_header.addStretch()
        layout.addLayout(filter_header)
        
        self.deck_checkboxes = {}
        checkbox_container = QWidget()
        checkbox_layout = QVBoxLayout(checkbox_container)
        checkbox_layout.setContentsMargins(4, 2, 4, 2)
        checkbox_layout.setSpacing(2)
        for did, data in sorted(deck_counts.items(), key=lambda x: x[1]["name"]):
            cb = QCheckBox(f"{data['name']}  ({data['count']} cards)")
            cb.setChecked(True)
            cb.stateChanged.connect(self._on_deck_toggle)
            checkbox_layout.addWidget(cb)
            self.deck_checkboxes[did] = cb
        
        deck_scroll = QScrollArea()
        deck_scroll.setWidget(checkbox_container)
        deck_scroll.setWidgetResizable(True)
        deck_scroll.setMaximumHeight(90)
        deck_scroll.setFrameShape(QFrame.Shape.NoFrame)
        layout.addWidget(deck_scroll)
        
        # Content
        self.content = QTextBrowser()
        layout.addWidget(self.content)
        
        # Close Button
        btn = QPushButton("Got it!")
        btn.clicked.connect(self.accept)
        layout.addWidget(btn)
        
        self.setLayout(layout)
        
        # Initial render
        self.target_s_value = None
        self.on_slider_change()
        
    def on_slider_change(self):
        target_s = self.sim_slider.value() / 10.0
        actual_s = self.global_avg / 1000.0
        
        # Snap to actual if close
        if abs(target_s - actual_s) < 0.5:
            self.sim_label.setText(f"<b>Speed Simulator:</b> {actual_s:.1f} s/card (100% - Actual Speed)")
            self.target_s_value = None
        else:
            speed_percent = (actual_s / target_s) * 100.0
            self.sim_label.setText(f"<b>Speed Simulator:</b> {target_s:.1f} s/card ({speed_percent:.0f}% speed)")
            self.target_s_value = target_s
            
        self.update_view()

    def _get_active_deck_counts(self):
        return {did: self.deck_counts[did]
                for did, cb in self.deck_checkboxes.items()
                if cb.isChecked()}

    def _select_all_decks(self):
        for cb in self.deck_checkboxes.values():
            cb.blockSignals(True)
            cb.setChecked(True)
            cb.blockSignals(False)
        self.update_view()

    def _select_no_decks(self):
        for cb in self.deck_checkboxes.values():
            cb.blockSignals(True)
            cb.setChecked(False)
            cb.blockSignals(False)
        self.update_view()

    def _on_deck_toggle(self):
        self.update_view()

    def update_view(self):
        active_counts = self._get_active_deck_counts()
        if not active_counts:
            self.content.setHtml(
                "<p style='text-align:center; color:#888; padding:40px;'>"
                "Select at least one deck above.</p>")
            return
        plan_data = generate_study_plan(
            active_counts, self.deck_averages, self.global_avg,
            self.deck_retentions, self.global_retention,
            target_speed_s=self.target_s_value,
            fatigue_profile=self.fatigue_profile)
        self.content.setHtml(self._generate_html(plan_data))
        
    def _generate_html(self, data):
        is_dark = mw.pm.night_mode()
        
        if is_dark:
            css = """
            body { font-family: -apple-system, system-ui, sans-serif; font-size: 14px; line-height: 1.6; background-color: #2c2c2c; color: #e0e0e0; }
            .summary { background: #1e3a5f; padding: 15px; border-radius: 8px; margin-bottom: 20px; }
            .highlight { font-weight: bold; color: #80c2ff; font-size: 1.1em; }
            .warning { background: #5c4000; color: #ffeb99; padding: 10px; border-radius: 6px; margin: 10px 0; }
            .info { background: #1a3a2a; color: #a3d9b1; padding: 10px; border-radius: 6px; margin: 10px 0; }
            .small { font-size: 0.9em; opacity: 0.86; }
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
            .info { background: #d4edda; color: #155724; padding: 10px; border-radius: 6px; margin: 10px 0; }
            .small { font-size: 0.9em; opacity: 0.86; }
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
        """
        
        if data.get('simulated'):
            saved = data['actual_adjusted_minutes'] - data['adjusted_minutes']
            html += f"""
            <span class="highlight">⚡ Simulated Estimate: {data['adjusted_minutes']:.1f} minutes.</span><br>
            <i>(You would save {saved:.1f} minutes compared to your actual speed of {data['actual_adjusted_minutes']:.1f} min!)</i>
            """
        else:
            html += f"""
            <span class="highlight">Fatigue-Adjusted Estimate: {data['adjusted_minutes']:.1f} minutes.</span>
            """
            
        html += "</div>"
        
        fatigue_buffer = data.get('fatigue_buffer_minutes', 0)
        fatigue_profile = data.get('fatigue_profile') or {}
        if data.get('fatigue_source') == 'adaptive':
            days = fatigue_profile.get('days_history', 30)
            sessions = fatigue_profile.get('sessions_analyzed', 0)
            review_days = fatigue_profile.get('days_analyzed', 0)
            reviews = fatigue_profile.get('reviews_analyzed', 0)
            dose_unit = fatigue_profile.get('dose_unit')
            slowdown_start = fatigue_profile.get('slowdown_start')
            confidence = fatigue_profile.get('confidence', 'medium')

            if slowdown_start is not None:
                fatigue_sentence = (
                    f"Based on your last {days} days, your slowdown usually "
                    f"starts around <b>~{slowdown_start} cards/session</b>."
                )
            else:
                fatigue_sentence = (
                    f"Based on your last {days} days, there is no reliable "
                    "slowdown point yet; your learned curve is close to flat."
                )

            html += f"""
            <div class="info">
                <b>Personal fatigue model:</b> {fatigue_sentence}<br>
                <span class="small">Learned conservatively from {reviews} reviews across {sessions} sessions
                on {review_days} days
                ({confidence} confidence). Dose unit: ~<b>{dose_unit} cards</b>; dose penalties come from
                observed revlog slowdowns. Today's fatigue buffer is ~<b>{fatigue_buffer:.1f} min</b>
                ({data.get('fatigue_multiplier', 1.0):.2f}x).</span>
            </div>
            """
        elif fatigue_buffer > 0.1:
            reason = fatigue_profile.get('reason', 'not enough personal long-session history')
            html += f"""
            <div class="warning">
                ⚠️ <b>High Volume Detected:</b> Your plan uses the default fatigue curve because
                there is {reason}. Reviewing {data['total_cards']} cards may decrease your speed over time.
            </div>
            """
        
        # Retention overhead info
        retention_rate = data.get('retention_rate')
        overhead = data.get('retention_overhead_minutes', 0)
        if retention_rate is not None and overhead > 0.1:
            html += f"""
            <div class="info">
                📊 <b>30-day Retention: {retention_rate*100:.0f}%</b> → re-reviews add ~<b>{overhead:.1f} min</b> to your session.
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
            <tr><th>Deck</th><th>Due</th><th>Avg Speed (s/card)</th><th>Retention</th><th>Est. Time (min)</th></tr>
        """
        for est in data['deck_estimates']:
            ret_str = f"{est['retention']*100:.0f}%" if est.get('retention') is not None else "—"
            html += f"<tr><td>{est['name']}</td><td>{est['count']}</td><td>{est['avg_seconds']:.1f}</td><td>{ret_str}</td><td>{est['estimated_minutes']:.1f}</td></tr>"
            
        html += "</table>"
        return html

def show_planner_dialog():
    # 1. Get Data
    deck_counts = get_due_counts_by_deck(mw.col)
    deck_averages, global_avg = get_average_review_times(mw.col, days_history=30)
    deck_retentions, global_retention = get_retention_rates(mw.col, days_history=30)
    fatigue_profile = get_fatigue_profile(mw.col, days_history=30)
    
    # 2. Show UI
    dialog = PlannerDialog(deck_counts, deck_averages, global_avg,
                           deck_retentions, global_retention,
                           fatigue_profile, mw)
    dialog.exec()
