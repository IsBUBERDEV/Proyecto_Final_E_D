# creado por:
# Uber Banquez Martinez 6902510040
# Luifer De Aguas 6902510032


"""Contenedores propios. Las celdas enlazadas almacenan valores o referencias."""
from dataclasses import dataclass


@dataclass(slots=True)
class Cell:
    value: object
    next: object = None


class LinkedList:
    def __init__(self):
        self.first = self.last = None
        self.size = 0

    def append(self, value):
        cell = Cell(value)
        if self.last is None:
            self.first = cell
        else:
            self.last.next = cell
        self.last = cell
        self.size += 1

    def __iter__(self):
        cell = self.first
        while cell is not None:
            yield cell.value
            cell = cell.next

    def __len__(self):
        return self.size


class Queue(LinkedList):
    def peek(self):
        if not self.first:
            raise IndexError("Cola vacía")
        return self.first.value

    def pop(self):
        value = self.peek()
        self.first = self.first.next
        self.size -= 1
        if self.first is None:
            self.last = None
        return value


class Stack:
    def __init__(self):
        self.top = None

    def append(self, value):
        self.top = Cell(value, self.top)

    def pop(self):
        if not self.top:
            raise IndexError("Pila vacía")
        value = self.top.value
        self.top = self.top.next
        return value

    def __bool__(self):
        return self.top is not None


class HashTable:
    """Hash polinómico con encadenamiento separado y redimensionamiento."""
    def __init__(self, capacity=16):
        self.buckets = [None] * capacity
        self.size = 0

    def index(self, key):
        code = 0
        for char in key:
            code = (31 * code + ord(char)) % len(self.buckets)
        return code

    def find(self, key):
        cell = self.buckets[self.index(key)]
        while cell:
            if cell.value[0] == key:
                return cell
            cell = cell.next
        return None

    def __contains__(self, key):
        return self.find(key) is not None

    def __getitem__(self, key):
        cell = self.find(key)
        if cell is None:
            raise KeyError(key)
        return cell.value[1]

    def __setitem__(self, key, value):
        cell = self.find(key)
        if cell:
            cell.value = (key, value)
            return
        if self.size >= len(self.buckets):
            entries = list(self.items())
            self.buckets = [None] * (2 * self.size)
            self.size = 0
            for old_key, old_value in entries:
                self[old_key] = old_value
        i = self.index(key)
        self.buckets[i] = Cell((key, value), self.buckets[i])
        self.size += 1

    def items(self):
        for cell in self.buckets:
            while cell:
                yield cell.value
                cell = cell.next

    def __iter__(self):
        return (key for key, value in self.items())

    def __len__(self):
        return self.size
