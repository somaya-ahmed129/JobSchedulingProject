"""A matplotlib figure inside a horizontally scrollable area.

If the chart is wider than the window, it keeps its natural size and a scrollbar
appears underneath (the mouse wheel scrolls it sideways too). If it fits, there is
no scrollbar and the chart simply fills the area.

    chart = ScrollableFigure(parent)
    chart.pack(fill="both", expand=True)
    ax = chart.fig.add_subplot(111)          # draw on chart.fig as usual
    chart.set_content_width(pixels)          # wanted width; 0 = just fit the window
    chart.draw()
"""
import tkinter as tk
from tkinter import ttk

from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

MAX_WIDTH = 20000       # pixels; keeps the image from getting too big for memory


class ScrollableFigure(ttk.Frame):
    def __init__(self, parent, dpi=100):
        super().__init__(parent)
        self.content_width = 0
        self.fig = Figure(figsize=(7.4, 3.6), dpi=dpi, layout="tight")

        self.area = tk.Canvas(self, highlightthickness=0, xscrollincrement=40)
        self.hbar = ttk.Scrollbar(self, orient="horizontal", command=self.area.xview)
        self.area.configure(xscrollcommand=self.hbar.set)
        self.area.grid(row=0, column=0, sticky="nsew")
        self.hbar.grid(row=1, column=0, sticky="ew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self.figure_canvas = FigureCanvasTkAgg(self.fig, master=self.area)
        self.widget = self.figure_canvas.get_tk_widget()
        self.window_id = self.area.create_window(0, 0, window=self.widget, anchor="nw")

        self.area.bind("<Configure>", lambda e: self._layout())
        for w in (self.area, self.widget):
            w.bind("<MouseWheel>", self._wheel)

    def set_content_width(self, pixels):
        """Wanted chart width in pixels (0 = just fit the window)."""
        self.content_width = min(int(pixels), MAX_WIDTH)
        self._layout()

    def draw(self):
        self.figure_canvas.draw_idle()

    def _layout(self):
        view_w = max(self.area.winfo_width(), 1)
        view_h = max(self.area.winfo_height(), 1)
        width = max(view_w, self.content_width)
        self.area.itemconfigure(self.window_id, width=width, height=view_h)
        self.area.configure(scrollregion=(0, 0, width, view_h))
        if width > view_w:
            self.hbar.grid()                 # chart is wider than the window: show scrollbar
        else:
            self.hbar.grid_remove()
            self.area.xview_moveto(0)

    def _wheel(self, event):
        self.area.xview_scroll(-2 if event.delta > 0 else 2, "units")