# Job Scheduling Problem Solver

A desktop application that solves the **Job Scheduling Problem (job-shop style)** with three algorithms and compares them:

- **Backtracking Search** (with Branch-and-Bound pruning)
- **Genetic Algorithm (GA)**
- **Memetic Algorithm (MA)** = GA + local search

Course project: *Artificial Intelligence (AI310 & CS361)*, Faculty of Computing & Artificial Intelligence, Capital University.

## The problem

A set of **jobs** must be scheduled on a set of **machines**. Each job is a sequence of **operations**; every operation needs one specific machine for a given duration, and a job's operations must run in order. A machine can run at most `capacity` operations at the same time (default 1).

The goal is to find a schedule that is valid and optimises the chosen **objective**:

| Objective | Meaning | Direction |
|---|---|---|
| `makespan` (default) | time at which the last operation finishes | minimise |
| `resource_utilisation` | busy machine time / available machine time | maximise |

Both objectives give the same ranking of schedules (the total work is fixed, so a shorter makespan always means a higher utilisation).

## Features

- Load a problem from a simple `.txt` file, build it by hand, or pick a preset
- Run Backtracking, GA and MA, with every parameter editable in the GUI
- Stop a run; GA/MA return the best schedule found so far
- Optional **random seed** to make GA/MA runs repeatable
- Gantt chart of every solution (scrolls sideways for big problems), export as PNG
- Comparison table: makespan, gap, runtime and evaluations per algorithm
- Convergence chart (best makespan per generation) for GA and MA
- **Run 30 times**: mean / best / worst / standard deviation for GA and MA
- Gap to the **known optimum** of classic benchmark problems, plus comparison charts
- Every schedule is checked by a validator (precedence, machine capacity, no missing operations)
- Export results as CSV

## Requirements

- Python **3.10 or newer** (the code uses `int | None` type hints)
- `matplotlib`
- Tkinter (included with Python on Windows and macOS; on Linux: `sudo apt install python3-tk`)

```bash
pip install matplotlib
```

## Run

From the project root (the folder that contains `main.py`):

```bash
python main.py
```

## How to use

The window has four tabs, used from left to right.

1. **Instance**: load the problem.
   - **Upload Example** loads a `.txt` file (format below). If the file states the best known makespan, it appears in **Known optimum**.
   - **+ Add Job** opens a small form (machine + duration for each operation). Double-click a row to edit it. **Remove Selected** and **Clear All** edit the table.
   - **Preset Problem** loads a small ready-made problem from `data/sample_problems.json`.
   - Set the number of machines, the capacity of each machine and the objective, then press **Validate** and **Next**.
   - Editing the jobs after loading a file clears *Known optimum*, because it no longer applies.
2. **Algorithms**: tick the algorithms to run, set their parameters (table below) and press **Run**. **Stop** ends the run.
3. **Results**: pick an algorithm to see its Gantt chart, makespan, runtime and utilisation. **Export PNG** saves the chart.
4. **Compare**: table of all algorithms, the convergence chart, **Run 30 times**, **Show Gantt side by side**, **Show chart** (makespan and gap bars) and **Export CSV**.

### Example file format

One job per line: the job name, a colon, then `machine duration` pairs in the order the operations must run. `#` starts a comment.

```text
# best known makespan: 55 (optimal)
J0: M2 1, M0 3, M1 6, M3 7, M5 3, M4 6
J1: M1 8, M2 5, M4 10, M5 10, M0 10, M3 4
```

If the file has no `best known makespan` line, the optimum is looked up by file name in a built-in table of classic benchmarks (`ft06`, `ft10`, `la01`, `la21`, `ta01`, ...). You can also type the number into *Known optimum* yourself.

### Algorithm parameters

| Algorithm | Parameter | Notes |
|---|---|---|
| Backtracking | Max states | Stops after this many search states; empty = no limit |
| GA | Population, Generations | |
| GA | Crossover rate, Mutation rate | probabilities between 0 and 1 |
| GA | Crossover type | `POX`, `PPX` or `Two-point` (with repair) |
| GA | Selection | `Tournament` or `Roulette` |
| MA | Population, Generations | |
| MA | Crossover / Mutation | written as `0.9 / 0.05` |
| MA | Local search steps, Apply to (%) | hill-climbing steps per child, and share of children improved |
| GA and MA | Random seed | empty = different every run; a number = same result every run |

The MA uses the same GA machinery with Tournament selection and POX crossover, tournament size 3 and elitism 2.

## How it works

**Encoding.** A chromosome is a list of job numbers in which every job appears once per operation (operation-based encoding with repetition). Example: `[1, 0, 2, 1, 0, 2, 1, 0]`. The k-th time a job number appears means "schedule that job's k-th operation next".

**Decoder.** Reading the chromosome from left to right, each operation is placed at the earliest start time that respects the previous operation of its job and the capacity of its machine (free gaps are reused). Every chromosome therefore decodes to a valid schedule, with no repair needed.

**Fitness.** `fitness = 1 / (1 + makespan)` for the makespan objective, or `fitness = utilisation` for the utilisation objective. GA and MA **maximise** fitness, which is the same as minimising makespan.

**Utilisation.** `total work / (makespan x total machine capacity)`.

**Gap.** `gap = (makespan - reference) / reference x 100`, where the reference is the known optimum (*Gap vs optimum*) or the best result of the run (*Gap vs best found*).

**Evaluations.** Every decode-and-score of a chromosome counts as one evaluation (GA: initial population plus every child; MA: also every local-search step). For Backtracking the table shows the number of states visited.

**Backtracking.** Depth-first search that places the next operation of one job at a time. It prunes a branch as soon as its partial makespan is not better than the best complete schedule found, and stops after *Max states*. On large problems it usually stops at the limit, which is why GA and MA are needed.

## Project structure

```text
main.py                     entry point: builds the window and connects the tabs
models/
    operation.py, job.py, problem.py     data model (Operation, Job, Problem)
algorithms/
    backtracking.py         Backtracking search with pruning
    genetic.py              Genetic Algorithm
    memetic.py              Memetic Algorithm (extends the GA with local search)
    fitness.py              encoding, decoder, makespan, utilisation, fitness
evaluation/
    validator.py            schedule validation
    evaluator.py            comparison table, gaps, repeated runs, statistics, CSV
gui/
    input_frame.py          tab 1: Instance
    algorithm_frame.py      tab 2: Algorithms
    result_frame.py         tab 3: Results
    compare_frame.py        tab 4: Compare
    runners.py              connects the Algorithms tab to the solvers
    scrollable_figure.py    chart area with a horizontal scrollbar
visualization/
    gantt_chart.py          Gantt charts
    convergence_chart.py    best makespan per generation
    compare_charts.py       makespan and gap bar charts
data/
    sample_problems.json    presets for the Instance tab
instances/                  example and benchmark problems (.txt)
```

## Benchmark problems

The classic job-shop benchmarks in `instances/` (`ft06`, `ft10`, `la01`, `la06`, `la21`, `la26`, `ta01`) come from [JSPLIB](https://github.com/tamy0612/JSPLIB), which collects the OR-Library instances of Fisher and Thompson (`ft`), Lawrence (`la`) and Taillard (`ta`). The optimal makespans are those published with the instances.

## Team

| Member | Role |
|---|---|
| Somaya Ahmed Farouk Hassan | GUI and report |
| Salma Mohamed Fatouh | GUI and report |
| Ebtesam AbdElGawad Mohammad | Genetic Algorithm |
| Mohammad Emad Hanafy | Models & Backtracking Algorithm |
| Jana Aladdin Ahmad | Memetic Algorithm |
| Mohab Mahmoud Ramadan | Models & Backtracking Algorithm |
