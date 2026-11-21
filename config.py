"""App settings in one place."""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
SECRET_KEY = "change-this-before-submitting"
BORROW_LIMIT = 2
SLOTS = ["1st Period", "2nd Period", "Recess", "3rd Period", "Lunch", "Afternoon"]
CONDITIONS = ["Good", "Fair", "Needs repair"]
HOURS = [f"{t // 60:02d}:{t % 60:02d}" for t in range(7 * 60, 17 * 60 + 1, 15)]   # specific times, every 15 minutes
DAMAGE_RATE = 0.5                                  # damaged item = 50% of its price; lost = 100%
ICONS = ["🔌", "📽️", "💻", "🎤", "📷", "🔊", "🖱️", "⌨️", "🎧", "📦"]
LATE_FEE_PER_DAY = 10                              # pesos per overdue day, paid at the LCO office
