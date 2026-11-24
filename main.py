import tkinter as tk
from tkinter import ttk

from gui.input_frame import InstancePage
from gui.algorithm_frame import AlgorithmsPage
from gui.runners import RUNNERS

root = tk.Tk()
root.title("Job Scheduling Solver")
root.geometry("760x520")

tabs = ttk.Notebook(root)          # the bar that holds the tabs
tabs.pack(fill="both", expand=True)


def go_to_results(results):        # for now it only prints; the Results page comes later
    print(results)


algo_page = AlgorithmsPage(tabs, runners=RUNNERS, on_done=go_to_results)


def go_to_algorithms(problem):     # runs when the user presses Next on the Instance page
    algo_page.set_problem(problem)
    tabs.select(1)                 # switch to the second tab


instance_page = InstancePage(tabs, on_next=go_to_algorithms)

tabs.add(instance_page, text="1. Instance")
tabs.add(algo_page, text="2. Algorithms")

root.mainloop()