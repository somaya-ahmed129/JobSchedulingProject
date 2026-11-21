import tkinter as tk
from tkinter import ttk
from gui.input_frame import InstancePage
from gui.algorithm_frame import AlgorithmsPage

root = tk.Tk()
root.title("Job Scheduling Solver")
root.geometry("950x600")

notebook = ttk.Notebook(root)
notebook.pack(fill="both", expand=True)

tab_instance = ttk.Frame(notebook)
tab_algorithms = ttk.Frame(notebook)
tab_results = ttk.Frame(notebook)

notebook.add(tab_instance, text="Instance")
notebook.add(tab_algorithms, text="Algorithms")
notebook.add(tab_results, text="Results")


def show_tab(index):
  notebook.select(index)


def go_to_results(results):
  show_tab(2)
  print("Results:", results)


# مؤقتاً لحد ما زمايلك يربطوا الدوال الحقيقية
runners = {}

algo_page = AlgorithmsPage(
    tab_algorithms, runners=runners, on_done=go_to_results
)
algo_page.pack(fill="both", expand=True)

instance_page = InstancePage(
    tab_instance, on_next=lambda p: (algo_page.set_problem(p), show_tab(1))
)
instance_page.pack(fill="both", expand=True)

root.mainloop()