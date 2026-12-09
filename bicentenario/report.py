# creado por:
# Uber Banquez Martinez 6902510040
# Luifer De Aguas 6902510032


"""Resumen y exportación del historial de una corrida."""
import csv
from .simulation import category


def fmt(value, digits=5):
    return f"{float(value):.{digits}f}".rstrip("0").rstrip(".") or "0"


class RunSummary:
    """Actualiza los indicadores leyendo solo los nuevos registros del historial."""
    def __init__(self, run):
        self.run = run
        self.last = None
        self.peak, self.pipe, self.time = 0, "—", 0
        self.exceeded = set()
        self.sink = "31" if "31" in run.data.sinks else run.data.sinks[0]
        self.inlets = [p.id for _, p in run.data.graph.pipes.items() if p.end == self.sink]
        self.volume = self.flow = 0

    def update(self):
        cell = self.last.next if self.last else self.run.history.first
        while cell:
            frame = cell.value
            for key, state in frame.states.items():
                if state.utilization > self.peak:
                    self.peak, self.pipe, self.time = state.utilization, key, frame.time
                if state.utilization > 100:
                    self.exceeded.add(key)
            if len(self.run.data.sinks) == 1:
                self.volume, self.flow = frame.discharged, frame.sink_flow
            elif self.last:
                previous = self.last.value
                rain = (frame.supplied - previous.supplied) * self.run.source_weights.get(self.sink, 0)
                released = rain + sum(frame.states[key].released for key in self.inlets)
                self.volume += released
                self.flow = released / (frame.time - previous.time)
            self.last = cell
            cell = cell.next


def summary(run):
    stats = RunSummary(run)
    stats.update()
    return stats.peak, stats.pipe, stats.time, len(stats.exceeded)


def export(run, path):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow("escenario intensidad_mm_h duracion_s intervalo_s lluvia_s tiempo_s tuberia qmax_m3_s entrada_m3_s utilizacion_pct estado excedida salida_m3_s salida_m3 retenido_m3 transito_m3 aporte_red_acum_m3 descarga_red_acum_m3 descarga_red_m3_s".split())
        for frame in run.history:
            for key in frame.ranked():
                s = frame.states[key]
                writer.writerow([run.scenario, fmt(run.data.scenarios[run.scenario][0]),
                                 run.options.duration, run.options.interval, run.options.rainfall, frame.time, key,
                                 float(run.data.graph.pipes[key].capacity), float(s.incoming), float(s.utilization),
                                 category(s.utilization)[2], int(s.utilization > 100), float(s.outgoing),
                                 float(s.released), float(s.retained), float(s.transit),
                                 float(frame.supplied), float(frame.discharged), float(frame.sink_flow)])
