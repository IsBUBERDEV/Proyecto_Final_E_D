"""Resumen y exportación del historial de una corrida."""
import csv
from .simulation import category


def fmt(value, digits=5):
    return f"{float(value):.{digits}f}".rstrip("0").rstrip(".") or "0"


def summary(run):
    peak = 0
    peak_pipe = "—"
    peak_time = 0
    exceeded = set()
    for frame in run.history:
        for key, state in frame.states.items():
            if state.utilization > peak:
                peak, peak_pipe, peak_time = state.utilization, key, frame.time
            if state.utilization > 100:
                exceeded.add(key)
    return peak, peak_pipe, peak_time, len(exceeded)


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
