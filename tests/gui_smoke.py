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
    try:
        app = App(root)
        root.update()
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
        with patch("bicentenario.gui.filedialog.askopenfilename", return_value=str(DEFAULT_DATA.parent/"original"/"DataSetBicentenario.xlsx")):
            app.open_data(False)
        assert len(app.view.lines) == 59
        check_diagram(app.view)
        app.select("P43")
        capture("01_red_inicial")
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
            app.resume()
            app.pause()
            while app.run.current.time < app.run.options.duration:
                app.run.step()
            app.show_latest()
        notebook = next(item for item in app.winfo_children() if isinstance(item, ttk.Notebook))
        notebook.select(2)
        root.update()
        app.compare()
        assert len(app.results.get_children()) == 2
        capture("03_comparacion")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"resultado.csv"
            with patch("bicentenario.gui.filedialog.asksaveasfilename", return_value=str(path)):
                app.save()
            assert path.stat().st_size > 0
        print("Correctos: XLSX, red, controles, historial, inspector, comparación y exportación.")
    finally:
        root.destroy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--capturas", type=Path)
    exercise(parser.parse_args().capturas)
