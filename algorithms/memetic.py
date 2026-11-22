import random
from dataclasses import dataclass

from algorithms.genetic import GeneticAlgorithm, Individual
from algorithms.fitness import Chromosome

@dataclass
class MemeticAlgorithm(GeneticAlgorithm):
    local_search_steps: int = 20
    local_search_percent: float= 20.0


    def __post__init__(self):
        super().__post__init__()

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
            possible_swaps= [
                (i,j)
                for i in range(len(chromosome))
                for j in range (i+1, len(chromosome))
                if chromosome[i] != chromosome[j]
            ]

            if not possible_swaps:
                break
            i, j= self.rng.choice(possible_swaps)
            chromosome[i], chromosome[j]=(
                chromosome[j], chromosome[i]
            )

            candidate= self.evaluate_individual(chromosome)
            if candidate.fitness > current.fitness:
                current= candidate

        return current