# creado por:
# Uber Banquez Martinez 6902510040
# Luifer De Aguas 6902510032


"""Red dirigida, recorridos, reconstrucción y consulta."""
from dataclasses import dataclass
from fractions import Fraction
from .structures import HashTable, LinkedList, Queue, Stack


@dataclass(frozen=True)
class Pipe:
    id: str
    start: str
    end: str
    inches: Fraction
    diameter: Fraction
    roughness: Fraction
    slope: Fraction
    capacity: Fraction
    mark: str
    length: Fraction


class Graph:
    def __init__(self):
        self.nodes = HashTable()
        self.pipes = HashTable()

    def add(self, pipe):
        if pipe.id in self.pipes:
            raise ValueError(f"Tubería duplicada {pipe.id}")
        for node in (pipe.start, pipe.end):
            if node not in self.nodes:
                self.nodes[node] = LinkedList()
        self.nodes[pipe.start].append(pipe)
        self.pipes[pipe.id] = pipe

    def walk(self, start, depth=False, end=None):
        if start not in self.nodes:
            raise KeyError(start)
        pending = Stack() if depth else Queue()
        pending.append((start, None))
        parents = HashTable()
        order = []
        while pending:
            node, parent = pending.pop()
            if node in parents:
                continue
            parents[node] = parent
            order.append(node)
            if node == end:
                break
            for pipe in self.nodes[node]:
                if pipe.end not in parents:
                    pending.append((pipe.end, node))
        return order, parents

    def bfs(self, start):
        return self.walk(start)[0]

    def dfs(self, start):
        return self.walk(start, depth=True)[0]

    def path(self, start, end):
        _, parents = self.walk(start, end=end)
        return self.reconstruct(parents, end)

    @staticmethod
    def reconstruct(parents, end):
        if end not in parents:
            return []
        reverse = Stack()
        while end is not None:
            reverse.append(end)
            end = parents[end]
        result = []
        while reverse:
            result.append(reverse.pop())
        return result
