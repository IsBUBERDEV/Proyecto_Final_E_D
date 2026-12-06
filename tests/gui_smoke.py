"""Prueba de escritorio. La opción --capturas usa Pillow en Windows solo para evidencias."""
import argparse
import ctypes
from dataclasses import replace
import tempfile
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch
from bicentenario.gui import App
from bicentenario.data import DEFAULT_DATA
from bicentenario.network import Graph
from bicentenario.report import fmt
from bicentenario.view import ANEXO2_POS, MARGIN


def check_diagram(view):
    data, c = view.data, view.canvas
    assert len(ANEXO2_POS) == 46 and ANEXO2_POS.keys() == set(data.graph.nodes)
    for size in ((740, 630), (780, 650), (1200, 800)):
        with patch.object(c, "winfo_width", return_value=size[0]), patch.object(c, "winfo_height", return_value=size[1]):
            view.draw()
        for item in c.find_withtag("node_id"):
            node, *marker = c.itemcget(item, "text").splitlines()
            assert marker == (["(S)"] if node in data.sources else ["(T)"] if node in data.sinks else [])
            expected = [MARGIN + axis*(span - 2*MARGIN) for axis, span in zip(ANEXO2_POS[node], size)]
            assert all(abs(a-b) < .001 for a,b in zip(c.coords(item), expected))
        labels = c.find_withtag("pipe_id")
        assert len(c.find_withtag("node_id")) == 46
        assert {c.itemcget(item, "text") for item in labels} == set(data.graph.pipes)
        for item in labels:
            l,t,r,b = c.bbox(item)
            assert 0 <= l < r <= size[0] and 0 <= t < b <= size[1]
            hits = c.find_overlapping(l,t,r,b)
            assert hits == (item,), (size, c.itemcget(item, "text"), [(c.type(i), c.coords(i)) for i in hits])
    # Una red externa de igual tamaño con un ID diferente también activa el respaldo.
    graph = Graph()
    for _, p in data.graph.pipes.items():
        graph.add(replace(p, start="EXT" if p.start == "1" else p.start))
    view.load(replace(data, graph=graph, sources=tuple("EXT" if n == "1" else n for n in data.sources)))
    assert not view.uses_annex and len(view.lines) == 59
    assert "EXT" in {n for layer in view.levels for n in layer}
    view.load(data)


def exercise(captures=None):
    root = tk.Tk()
    errors = []
    root.report_callback_exception = lambda kind, value, tb: errors.append(value)
    try:
        app = App(root)
        root.update()
        notebook = next(w for w in app.winfo_children() if isinstance(w, ttk.Notebook))
        def capture(name):
            if captures:
                from PIL import ImageGrab
                captures.mkdir(parents=True, exist_ok=True)
                root.update_idletasks()
                handle = ctypes.windll.user32.GetParent(root.winfo_id())
                shot = ImageGrab.grab(window=handle)
                if shot.convert("L").getextrema()[0] == shot.convert("L").getextrema()[1]:
                    raise RuntimeError("Captura vacía")
                shot.save(captures / (name + ".png"))
        def button(label):
            def descendants(widget):
                for child in widget.winfo_children():
                    yield child
                    yield from descendants(child)
            return next(w for w in descendants(app) if isinstance(w, ttk.Button) and w.cget("text") == label)

        def check_comparison():
            run = app.run
            f = run.current
            values = app.results.item(str(len(app.archived)), "values")
            assert values[2:4] == (fmt(run.rain_flow), fmt(f.supplied))
            peak = max(s.utilization for frame in run.history for s in frame.states.values())
            overloaded = {k for frame in run.history for k,s in frame.states.items() if s.utilization > 100}
            assert values[4] == fmt(peak, 2) and int(values[6]) == len(overloaded)
            key, time = values[5].split(" / ")
            at_peak = next(frame for frame in run.history if frame.time == int(time))
            assert at_peak.states[key].utilization == peak
            assert values[-2:] == (fmt(f.discharged), fmt(f.sink_flow))
            assert "31" in app.results.heading(7, "text")
            return values

        # Comparación en vivo, sin pulsar «Actualizar», con las dos rutas de carga.
        def rainfall_samples():
            notebook.select(2)
            root.update()
            samples = []
            for scenario in (1, 4):
                app.scenarios.current(scenario)
                app.start()
                app.pause()
                for _ in range(12):
                    app.tick()
                    app.pause()
                assert app.run.current.discharged > 0
                samples.append(check_comparison())
            assert len(app.results.get_children()) == 2
            return samples

        csv_sample = rainfall_samples()
        with patch("bicentenario.gui.filedialog.askopenfilename", return_value=str(DEFAULT_DATA.parent/"original"/"DataSetBicentenario.xlsx")):
            app.open_data(False)
            assert rainfall_samples() == csv_sample
            app.open_data(False)
        notebook.select(0)
        root.update()
        with tempfile.TemporaryDirectory() as tmp:
            broken = Path(tmp)/"invalido.xlsx"
            broken.write_bytes(b"archivo incompleto")
            previous = app.run
            with patch("bicentenario.gui.filedialog.askopenfilename", return_value=str(broken)), patch("bicentenario.gui.messagebox.showerror") as error:
                app.open_data(False)
                error.assert_called_once()
                assert app.run is previous
        assert len(app.view.lines) == 59
        check_diagram(app.view)
        app.select("P43")
        assert (app.origin.get(), app.destination.get()) == ("6", "31")
        button("BFS · amplitud").invoke()
        assert app.view.route_nodes == set("6 Q O 5 26 24 G 30 29 31".split())
        assert "6 → Q → O → 5" in app.route_text.get() and "6, Q, R" in app.route_text.get()
        capture("01_red_inicial")
        button("DFS · profundidad").invoke()
        assert app.view.route_nodes == set("6 R P 7 M 23 J 24 G 30 29 31".split())
        assert "6 → R → P → 7" in app.route_text.get()
        marker = app.view.node_symbols["R"]
        assert app.view.canvas.itemcget(marker, "outline") != "white"
        app.origin.set("31")
        app.destination.set("6")
        app.traverse(False)
        assert "Sin camino" in app.route_text.get() and app.view.route_nodes == {"31"}
        app.origin.set("6")
        app.destination.set("31")
        button("Limpiar recorrido").invoke()
        assert not app.view.route_nodes and not app.route_text.get()
        assert app.view.canvas.itemcget(marker, "outline") == "white"
        for key in ("2","5"):
            app.scenarios.current(int(key)-1)
            for var, value in zip(app.times, ("14400","60","3600")):
                var.set(value)
            app.start()
            assert app.timer is not None
            app.pause()
            assert app.timer is None
            app.resume()
            app.pause()
            for _ in range(14):
                app.tick()
                app.pause()
            app.slider.set(12)
            app.seek("12")
            assert "Vista 720 s" in app.clock.get() and "Simulado 840 s" in app.clock.get()
            assert "Capacidad excedida" in app.details.get()
            if key == "2":
                capture("02_inspeccion_historica")
                canvas = app.view.canvas
                canvas.event_generate("<Control-MouseWheel>", x=220, y=210, delta=120)
                before_pan = canvas.canvasx(0), canvas.canvasy(0)
                canvas.event_generate("<ButtonPress-3>", x=220, y=210)
                canvas.event_generate("<B3-Motion>", x=235, y=218)
                canvas.event_generate("<ButtonRelease-3>", x=235, y=218)
                assert before_pan != (canvas.canvasx(0), canvas.canvasy(0))
                app.traverse(True)
                root.update()
                origin = (canvas.canvasx(0), canvas.canvasy(0))
                app.back.invoke()
                assert app.view.frame.time == 660
                app.forward.invoke()
                assert app.view.frame.time == 720
                button("Pico O %").invoke()
                assert app.view.frame.time == 60 and app.timer is None
                assert app.view.zoom > 1 and origin == (canvas.canvasx(0), canvas.canvasy(0))
                assert "R" in app.view.route_nodes
                button("100 %").invoke()
                assert app.view.zoom == 1
                app.clear_route()
            app.resume()
            app.pause()
            while app.run.current.time < app.run.options.duration:
                app.run.step()
            app.show_latest()
        notebook.select(2)
        root.update()
        app.compare()
        assert len(app.results.get_children()) == 2
        check_comparison()
        for run in (*app.archived, app.run):
            for f in run.history:
                assert f.supplied == f.discharged + f.transit + f.retained
        capture("03_comparacion")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"resultado.csv"
            with patch("bicentenario.gui.filedialog.asksaveasfilename", return_value=str(path)):
                app.save()
            assert path.stat().st_size > 0
        assert not errors, errors
        print("Correctos: CSV/XLSX, recorridos, controles, zoom, historial, balance, comparación y exportación.")
    finally:
        root.destroy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--capturas", type=Path)
    exercise(parser.parse_args().capturas)
