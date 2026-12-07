import random
from dataclasses import dataclass

from algorithms.genetic import GeneticAlgorithm, Individual
from algorithms.fitness import Chromosome

@dataclass
class MemeticAlgorithm(GeneticAlgorithm):
    local_search_steps: int = 20
    local_search_percent: float= 20.0


    def __post_init__(self):
        super().__post_init__()

        if self.local_search_steps <0:
            raise ValueError("Invalid local search steps.")

        if not 0 <= self.local_search_percent <= 100:
            raise ValueError("Invalid local search percentage.")

    def local_search(self, individual: Individual) -> Individual:
        if self.rng.random()*100 >= self.local_search_percent:
            return individual

        current= individual

        for _ in range(self.local_search_steps):
            chromosome= current.chromosome.copy()
            # MODIFIED: the original built a list of ALL possible swaps (about 20,000 pairs
            # for 200 genes) in every step just to pick one of them - this was the main
            # reason the Memetic Algorithm was so slow.
            # ADDED: pick two random positions directly. It is the same idea (a random
            # swap between two different jobs) but costs almost nothing.
            i, j= self.rng.sample(range(len(chromosome)), 2)
            if chromosome[i] == chromosome[j]:   # ADDED: same job -> swap does nothing, skip this step
                continue
            chromosome[i], chromosome[j]=(
                chromosome[j], chromosome[i]
            )

            candidate= self.evaluate_individual(chromosome)
            if candidate.fitness > current.fitness:
                current= candidate

        return current