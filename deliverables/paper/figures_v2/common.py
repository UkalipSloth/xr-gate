import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
for name in ["Malgun Gothic", "WenQuanYi Zen Hei"]:
    if any(f.name == name for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = name; break
plt.rcParams["axes.unicode_minus"] = False
MODEL, CODE, HUMAN, NEUTRAL = "#dbe9fb", "#dff3e2", "#fde7cc", "#ffffff"
EDGE, INK, MUTED = "#5f6b76", "#1f2328", "#6b7280"
