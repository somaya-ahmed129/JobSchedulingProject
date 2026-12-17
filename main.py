import tkinter as tk
from tkinter import ttk

from gui.input_frame import InstancePage
from gui.algorithm_frame import AlgorithmsPage
from gui.result_frame import ResultsFrame        
from gui.compare_frame import CompareFrame        
from gui.runners import RUNNERS

root = tk.Tk()
root.title("Job Scheduling Solver")
root.geometry("760x520")

tabs = ttk.Notebook(root)        
tabs.pack(fill="both", expand=True)


results_page = ResultsFrame(tabs, on_compare=lambda: tabs.select(3))
compare_page = CompareFrame(tabs, runners=RUNNERS)


def go_to_results(results):        
    results_page.set_results(algo_page.problem, results)
    compare_page.set_results(algo_page.problem, results, algo_page.last_params,
                             known_optimum=instance_page.get_known_optimum(),   
                             instance_name=instance_page.instance_name)         
    tabs.select(2)                


algo_page = AlgorithmsPage(tabs, runners=RUNNERS, on_done=go_to_results)


def go_to_algorithms(problem):     
    algo_page.set_problem(problem)
    tabs.select(1)                

instance_page = InstancePage(tabs, on_next=go_to_algorithms)

tabs.add(instance_page, text="1. Instance")
tabs.add(algo_page, text="2. Algorithms")
tabs.add(results_page, text="3. Results")          
tabs.add(compare_page, text="4. Compare")       

root.mainloop()