import random
import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Callable

from algorithms.fitness import Chromosome, Schedule, base_chromosome, decode, evaluate
from models.operation import Operation
from models.problem import Problem
from evaluation.validator import validate_schedule

@dataclass
class Individual:
    chromosome: Chromosome
    fitness: float
    makespan: int


@dataclass
class GeneticAlgorithm:
    problem: Problem
    population_size: int = 60
    generations: int = 200
    crossover_rate: float = 0.9
    mutation_rate: float = 0.2
    tournament_size: int = 3
    elitism_count: int = 2
    random_seed: int | None = None

    on_generation: Callable[[int, int, float], None] | None = None

    # ADDED: "tournament" (the original behaviour) or "roulette"
    selection_method: str = "tournament"
    # ADDED: the GUI passes a function that returns True when the user pressed Stop
    should_stop: Callable[[], bool] | None = None
    # ADDED: crossover type: "pox" (the original one), "ppx" or "two_point"
    crossover_method: str = "pox"

    best_chromosome: Chromosome = field(default_factory=list, init=False)
    best_fitness: float = field(default=0.0, init=False)
    best_makespan: int | None = field(default=None, init=False)
    best_schedule: Schedule = field(default_factory=list, init=False)
    best_history: list[int] = field(default_factory=list, init=False)
    avg_history: list[float] = field(default_factory=list, init=False)
    evaluations: int = field(default=0, init=False)
    runtime: float = field(default=0.0, init=False)
    is_valid: bool = field(default=False, init=False)
    # ADDED: True if the run ended early because of Stop (the best-so-far is still returned)
    stopped: bool = field(default=False, init=False)

    def __post_init__(self) -> None:
        if self.population_size < 2:
            raise ValueError("Population size must be at least 2.")
        if self.generations < 1:
            raise ValueError("Generations must be positive.")
        if not 0 <= self.crossover_rate <= 1:
            raise ValueError("Invalid crossover rate.")
        if not 0 <= self.mutation_rate <= 1:
            raise ValueError("Invalid mutation rate.")
        if not 1 <= self.tournament_size <= self.population_size:
            raise ValueError("Tournament size must be between 1 and population size.")
        if not 0 <= self.elitism_count < self.population_size:
            raise ValueError("Invalid elitism count.")
        # ADDED: check the new selection_method option
        if self.selection_method not in ("tournament", "roulette"):
            raise ValueError("Selection method must be 'tournament' or 'roulette'.")
        # ADDED: check the new crossover_method option
        if self.crossover_method not in ("pox", "ppx", "two_point"):
            raise ValueError("Crossover method must be 'pox', 'ppx' or 'two_point'.")
        self.rng = random.Random(self.random_seed)


    def evaluate_individual(self, chromosome: Chromosome) -> Individual:
        fitness, makespan, _ = evaluate(self.problem, chromosome)
        self.evaluations += 1
        return Individual(chromosome=chromosome, fitness=fitness, makespan=makespan)

    def create_individual(self) -> Individual:
        return self.evaluate_individual(base_chromosome(self.problem, self.rng))

    def initialize_population(self) -> list[Individual]:
        return [self.create_individual() for _ in range(self.population_size)]


    # MODIFIED: selection() now picks tournament or roulette according to selection_method
    def selection(self, population: list[Individual]) -> Individual:
        if self.selection_method == "roulette":
            return self.roulette_selection(population)
        candidates = self.rng.sample(population, self.tournament_size)
        return max(candidates, key=lambda ind: ind.fitness)

    # ADDED: roulette wheel. Chance of being picked grows with fitness.
    # Fitness is shifted by the lowest one so the weights are never negative
    # (the worst individual gets almost no chance; if all are equal, it is uniform).
    def roulette_selection(self, population: list[Individual]) -> Individual:
        lowest = min(ind.fitness for ind in population)
        weights = [ind.fitness - lowest + 1e-9 for ind in population]
        return self.rng.choices(population, weights=weights, k=1)[0]

    # MODIFIED: crossover() now uses the method chosen in crossover_method.
    # The rate check is the same as before and applies to every method.
    def crossover(self, parent1: Chromosome, parent2: Chromosome) -> Chromosome:

        num_jobs = len(self.problem.jobs)
        if num_jobs < 2 or self.rng.random() > self.crossover_rate:
            return parent1.copy()

        if self.crossover_method == "ppx":
            return self.ppx_crossover(parent1, parent2)
        if self.crossover_method == "two_point":
            return self.two_point_crossover(parent1, parent2)
        return self.pox_crossover(parent1, parent2)

    # POX (Precedence Operation Crossover): the ORIGINAL crossover code, unchanged.
    # Some jobs keep their positions from parent1; the rest are filled in parent2's order.
    def pox_crossover(self, parent1: Chromosome, parent2: Chromosome) -> Chromosome:

        num_jobs = len(self.problem.jobs)
        kept_jobs = set(self.rng.sample(range(num_jobs), self.rng.randint(1, num_jobs - 1)))
        filler = iter(g for g in parent2 if g not in kept_jobs)
        return [g if g in kept_jobs else next(filler) for g in parent1]

    # ADDED: PPX (Precedence Preservative Crossover). The child is built one gene at a time:
    # a coin decides which parent gives its first unused gene, and the same job's first
    # unused gene is removed from the other parent. Each parent's relative order is kept,
    # and the child always has every job the right number of times.
    def ppx_crossover(self, parent1: Chromosome, parent2: Chromosome) -> Chromosome:
        queues = [parent1.copy(), parent2.copy()]
        child = []
        for _ in range(len(parent1)):
            source = self.rng.randint(0, 1)
            gene = queues[source].pop(0)
            queues[1 - source].remove(gene)
            child.append(gene)
        return child

    # ADDED: two-point crossover with repair. The slice between two cut points is taken
    # from parent2, the rest from parent1. That can give some jobs too many genes and
    # others too few, so the extra genes outside the slice (left to right) are replaced
    # by the missing ones (in random order).
    def two_point_crossover(self, parent1: Chromosome, parent2: Chromosome) -> Chromosome:
        n = len(parent1)
        i, j = sorted(self.rng.sample(range(n), 2))
        child = parent1[:i] + parent2[i : j + 1] + parent1[j + 1 :]

        required = Counter(parent1)
        counts = Counter(child)
        missing = []
        for gene in required:
            missing += [gene] * (required[gene] - counts[gene])   # nothing if not missing
        self.rng.shuffle(missing)

        for idx in list(range(0, i)) + list(range(j + 1, n)):
            if not missing:
                break
            gene = child[idx]
            if counts[gene] > required[gene]:                      # this gene is in excess
                counts[gene] -= 1
                replacement = missing.pop()
                child[idx] = replacement
                counts[replacement] += 1
        return child

    def mutation(self, chromosome: Chromosome) -> Chromosome:
        mutated = chromosome.copy()
        if len(mutated) < 2 or self.rng.random() >= self.mutation_rate:
            return mutated

        i, j = sorted(self.rng.sample(range(len(mutated)), 2))
        kind = self.rng.choice(("swap", "insert", "reverse"))

        if kind == "swap":
            mutated[i], mutated[j] = mutated[j], mutated[i]
        elif kind == "insert":
            mutated.insert(i, mutated.pop(j))
        else:
            mutated[i : j + 1] = reversed(mutated[i : j + 1])
        return mutated

    def local_search(self, individual: Individual) -> Individual:
        return individual

    def get_best(self, population: list[Individual]) -> Individual:
        return max(population, key=lambda ind: ind.fitness)


    def record(self, generation: int, population: list[Individual], best: Individual) -> None:
        avg = sum(ind.makespan for ind in population) / len(population)
        self.best_history.append(best.makespan)
        self.avg_history.append(avg)
        if self.on_generation is not None:
            self.on_generation(generation, best.makespan, avg)

    def solve(self) -> list[tuple[Operation, int, int]]:
        start_time = time.perf_counter()

        self.best_chromosome = []
        self.best_fitness = 0.0
        self.best_makespan = None
        self.best_schedule = []
        self.best_history = []
        self.avg_history = []
        self.evaluations = 0
        self.runtime = 0.0
        self.is_valid = False
        self.stopped = False  # ADDED

        try:
            population = self.initialize_population()
            best = self.get_best(population)
            self.record(0, population, best)

            for generation in range(1, self.generations + 1):
                population.sort(key=lambda ind: ind.fitness, reverse=True)
                new_population = population[: self.elitism_count]

                while len(new_population) < self.population_size:
                    parent1 = self.selection(population)
                    parent2 = self.selection(population)

                    child_genes = self.crossover(parent1.chromosome, parent2.chromosome)
                    child_genes = self.mutation(child_genes)

                    child = self.evaluate_individual(child_genes)
                    child = self.local_search(child)
                    new_population.append(child)

                population = new_population

                current_best = self.get_best(population)
                if current_best.fitness > best.fitness:
                    best = current_best

                self.record(generation, population, best)

                # ADDED: Stop button. Leave the loop; the best-so-far is saved below as usual.
                if self.should_stop is not None and self.should_stop():
                    self.stopped = True
                    break

            self.best_chromosome = list(best.chromosome)
            self.best_fitness = best.fitness
            self.best_makespan = best.makespan
            self.best_schedule = decode(self.problem, best.chromosome)

            self.is_valid = validate_schedule(
                self.problem,
                self.best_schedule,
                require_all_operations=True,
            )
        finally:
            self.runtime = time.perf_counter() - start_time

        return list(self.best_schedule)