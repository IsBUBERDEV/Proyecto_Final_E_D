# creado por:
# Uber Banquez Martinez 6902510040
# Luifer De Aguas 6902510032


"""Motor discreto. Caudales en m³/s, volúmenes en m³ y tiempos en segundos."""
import math
from dataclasses import dataclass, field
from fractions import Fraction as F
from .data import number
from .structures import LinkedList, Queue

SCALE = (
    (25, "#39834d", "Baja utilización", "0–25 %"),
    (50, "#e1bb31", "Utilización moderada", ">25–50 %"),
    (75, "#e87c28", "Utilización alta", ">50–75 %"),
    (100, "#d64038", "Cercana a la capacidad máxima", ">75–100 %"),
    (math.inf, "#78132d", "Capacidad excedida", ">100 %"),
)


def category(percent):
    return next(item for item in SCALE if percent <= item[0])


@dataclass
class Options:
    duration: int = 14400
    interval: int = 60
    rainfall: int = 3600
    source_weights: dict = field(default_factory=dict)
    speeds: dict = field(default_factory=dict)
    outlet_weights: dict = field(default_factory=dict)
    discharge_factor: str = "1"


def weights(keys, configured, defaults):
    if not configured:
        total = sum(defaults)
        return {k: v / total for k, v in zip(keys, defaults)}
    if set(configured) != set(keys):
        raise ValueError(f"Se requieren pesos para {', '.join(keys)}")
    result = {k: number(configured[k], k, allow_equal=True) for k in keys}
    if sum(result.values()) != 1:
        raise ValueError("Los pesos deben sumar exactamente 1")
    return result


@dataclass(frozen=True, slots=True)
class State:
    incoming: F = F(0)
    outgoing: F = F(0)
    released: F = F(0)
    retained: F = F(0)
    transit: F = F(0)
    utilization: F = F(0)


@dataclass(frozen=True)
class Frame:
    time: int
    states: dict
    supplied: F
    discharged: F
    sink_flow: F
    transit: F
    retained: F

    def ranked(self):
        # Inserción estable por utilización descendente, luego por identificador.
        ordered = []
        for key, state in self.states.items():
            index = len(ordered)
            while index:
                prev = ordered[index - 1]
                if (-self.states[prev].utilization, prev) <= (-state.utilization, key):
                    break
                index -= 1
            ordered.insert(index, key)
        return ordered


class Channel:
    def __init__(self, travel):
        self.travel = travel
        self.pending = Queue()
        self.transit = F(0)
        self.retained = F(0)

    def admit(self, time, volume):
        if volume:
            self.pending.append((time + self.travel, volume))
            self.transit += volume

    def release(self, time, limit):
        while self.pending and self.pending.peek()[0] <= time:
            _, volume = self.pending.pop()
            self.transit -= volume
            self.retained += volume
        released = min(self.retained, limit)
        self.retained -= released
        return released


class Simulation:
    def __init__(self, dataset, scenario, options=None):
        self.data = dataset
        self.scenario = scenario
        self.options = opt = options or Options()
        if any(type(v) is not int for v in (opt.duration, opt.interval, opt.rainfall)):
            raise ValueError("Usa segundos enteros para duración, intervalo y lluvia")
        if min(opt.duration, opt.interval) <= 0 or opt.rainfall < 0:
            raise ValueError("Duración e intervalo positivos y duración de lluvia ≥ 0")
        self.factor = number(opt.discharge_factor, "Factor de descarga")
        if self.factor > 1:
            raise ValueError("El factor de descarga debe ser ≤ 1")
        g = dataset.graph
        if set(opt.speeds) - set(g.pipes) or set(opt.outlet_weights) - set(g.nodes):
            raise ValueError("ID desconocido en velocidades o repartos")
        self.source_weights = weights(dataset.sources, opt.source_weights, [F(1)] * len(dataset.sources))
        self.splits = {}
        for node, adjacency in g.nodes.items():
            if adjacency:
                edges = list(adjacency)
                self.splits[node] = weights([p.id for p in edges], opt.outlet_weights.get(node),
                                            [p.capacity for p in edges])
            elif node in opt.outlet_weights:
                raise ValueError(f"El sumidero {node} carece de salidas")
        self.channels = {}
        self.speeds = {}
        for key, pipe in g.pipes.items():
            area = F(str(math.pi)) * pipe.diameter ** 2 / 4
            speed = number(opt.speeds.get(key, pipe.capacity / area), f"V de {key}")
            self.speeds[key] = speed
            self.channels[key] = Channel(pipe.length / speed)
        intensity = dataset.scenarios[scenario][0]
        self.rain_flow = F("0.00278") * dataset.coefficient * intensity * dataset.area
        self.history = LinkedList()
        self.history.append(Frame(0, {k: State() for k in g.pipes}, 0, 0, 0, 0, 0))

    @property
    def current(self):
        return self.history.last.value

    def step(self):
        previous = self.current
        start = previous.time
        end = min(start + self.options.interval, self.options.duration)
        dt = end - start
        if dt <= 0:
            raise StopIteration
        graph = self.data.graph
        admitted = {key: F(0) for key in graph.pipes}
        at_nodes = {node: F(0) for node in graph.nodes}
        outputs = {}

        def distribute(node, time, volume):
            if node in self.splits:
                for key, weight in self.splits[node].items():
                    share = volume * weight
                    self.channels[key].admit(time, share)
                    admitted[key] += share
            else:
                at_nodes[node] += volume

        wet_seconds = max(0, min(end, self.options.rainfall) - start)
        rain = self.rain_flow * wet_seconds
        for source, weight in self.source_weights.items():
            distribute(source, start, rain * weight)

        # Barrera temporal: primero se calculan TODAS las salidas del intervalo.
        for key, pipe in graph.pipes.items():
            volume = self.channels[key].release(end, pipe.capacity * dt * self.factor)
            outputs[key] = volume
            at_nodes[pipe.end] += volume
        # Los volúmenes recibidos al cierre empiezan su nuevo tránsito en 'end'.
        for node in self.splits:
            distribute(node, end, at_nodes[node])
        discharged = sum(at_nodes[k] for k in self.data.sinks)
        states = {}
        for key, channel in self.channels.items():
            q = admitted[key] / dt
            states[key] = State(q, outputs[key] / dt, outputs[key], channel.retained,
                                channel.transit, 100 * q / graph.pipes[key].capacity)
        frame = Frame(end, states, previous.supplied + rain, previous.discharged + discharged,
                      discharged / dt, sum(s.transit for s in states.values()),
                      sum(s.retained for s in states.values()))
        if frame.supplied != frame.discharged + frame.transit + frame.retained:
            raise ArithmeticError(f"Balance de volumen inconsistente en t={end} s")
        self.history.append(frame)
        return frame
