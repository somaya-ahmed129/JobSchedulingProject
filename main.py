import tkinter as tk
from tkinter import ttk

from gui.input_frame import InstancePage
from gui.algorithm_frame import AlgorithmsPage
from gui.result_frame import ResultsFrame        # ADDED: tab 3
from gui.compare_frame import CompareFrame         # ADDED: tab 4
from gui.runners import RUNNERS

root = tk.Tk()
root.title("Job Scheduling Solver")
root.geometry("760x520")

tabs = ttk.Notebook(root)          # the bar that holds the tabs
tabs.pack(fill="both", expand=True)

# ADDED: the Results page ("Compare all" jumps to tab 4) and the Compare page
results_page = ResultsFrame(tabs, on_compare=lambda: tabs.select(3))
compare_page = CompareFrame(tabs, runners=RUNNERS)


def go_to_results(results):        # runs when the Algorithms page finishes
    results_page.set_results(algo_page.problem, results)
    compare_page.set_results(algo_page.problem, results, algo_page.last_params,
                             known_optimum=instance_page.get_known_optimum(),   # ADDED
                             instance_name=instance_page.instance_name)          # ADDED
    tabs.select(2)                 # switch to the third tab


algo_page = AlgorithmsPage(tabs, runners=RUNNERS, on_done=go_to_results)


def go_to_algorithms(problem):     # runs when the user presses Next on the Instance page
    algo_page.set_problem(problem)
    tabs.select(1)                 # switch to the second tab


instance_page = InstancePage(tabs, on_next=go_to_algorithms)

tabs.add(instance_page, text="1. Instance")
tabs.add(algo_page, text="2. Algorithms")
tabs.add(results_page, text="3. Results")          # ADDED
tabs.add(compare_page, text="4. Compare")          # ADDED

root.mainloop()