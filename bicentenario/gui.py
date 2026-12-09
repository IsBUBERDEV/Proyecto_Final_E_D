# creado por:
# Uber Banquez Martinez 6902510040
# Luifer De Aguas 6902510032


"""Interfaz de escritorio para inspección, simulación, comparación e historial."""
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError
import csv
from openpyxl.utils.exceptions import InvalidFileException
from .data import DEFAULT_DATA, load
from .simulation import Options, Simulation, SCALE, category
from .report import RunSummary, export, fmt, summary
from .view import NetworkView


def table(parent, labels, widths, height=10):
    box = ttk.Frame(parent)
    box.pack(fill="both", expand=True)
    tree = ttk.Treeview(box, columns=list(range(len(labels))), show="headings", height=height)
    for i, (label, width) in enumerate(zip(labels, widths)):
        tree.heading(i, text=label)
        tree.column(i, width=width, minwidth=50, anchor="center")
    bar = ttk.Scrollbar(box, command=tree.yview)
    tree.configure(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    tree.pack(fill="both", expand=True)
    return tree


class App(ttk.Frame):
    def __init__(self, root):
        super().__init__(root, padding=8)
        root.title("Ciudad Bicentenario · Simulación de alcantarillado")
        root.geometry("1230x830")
        self.pack(fill="both", expand=True)
        self.timer = None
        self.run = None
        self.archived = []
        self.summaries = {}
        self.editors = {}
        self.selected = tk.StringVar()
        self.scenario = tk.StringVar()
        self.times = [tk.StringVar(value=s) for s in ("14400", "60", "3600")]
        self.factor = tk.StringVar(value="1")
        self.clock = tk.StringVar()
        self.status = tk.StringVar()
        self.properties = tk.StringVar()
        self.details = tk.StringVar()
        self.displayed_frame = None
        self.query = tk.StringVar()
        top = ttk.Frame(self)
        top.pack(fill="x")
        for label, action in (("Abrir XLSX", lambda: self.open_data(False)),
                              ("Abrir carpeta CSV", lambda: self.open_data(True)),
                              ("Exportar reporte", self.save)):
            ttk.Button(top, text=label, command=action).pack(side="left", padx=2)
        ttk.Label(top, textvariable=self.clock).pack(side="right")
        controls = ttk.Frame(self, padding=(0, 6))
        controls.pack(fill="x")
        self.scenarios = ttk.Combobox(controls, textvariable=self.scenario, state="readonly", width=28)
        self.scenarios.pack(side="left")
        for label, var in zip(("Duración (s)", "Paso (s)", "Lluvia (s)"), self.times):
            ttk.Label(controls, text=label).pack(side="left", padx=(8, 2))
            ttk.Entry(controls, textvariable=var, width=7).pack(side="left")
        for label, action in (("Iniciar", self.start), ("Pausar", self.pause), ("Reanudar", self.resume)):
            ttk.Button(controls, text=label, command=action).pack(side="left", padx=2)
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True)
        network, settings, compare = (ttk.Frame(tabs, padding=6) for _ in range(3))
        for page, label in ((network, "Red e inspección"), (settings, "Supuestos configurables"),
                            (compare, "Resultados y comparación")):
            tabs.add(page, text=label)
        legend = ttk.Frame(network)
        legend.pack(fill="x")
        for _, color, state, limits in SCALE:
            tk.Label(legend, text="●", fg=color).pack(side="left")
            ttk.Label(legend, text=f"{limits} {state}").pack(side="left", padx=(0, 5))
        timeline = ttk.Frame(network)
        timeline.pack(fill="x")
        ttk.Label(timeline, text="Consultar instante").pack(side="left")
        self.slider = tk.Scale(timeline, from_=0, to=0, orient="horizontal", showvalue=False,
                               command=self.seek, resolution=1)
        self.slider.pack(side="left", fill="x", expand=True)
        self.back = ttk.Button(timeline, text="-1 paso", command=lambda: self.navigate(-1))
        self.forward = ttk.Button(timeline, text="+1 paso", command=lambda: self.navigate(1))
        for button in (self.back, self.forward):
            button.pack(side="left", padx=2)
        ttk.Button(timeline, text="Pico O %", command=self.show_peak).pack(side="left", padx=2)
        traversal = ttk.Frame(network)
        traversal.pack(fill="x", pady=(2, 0))
        self.origin = tk.StringVar()
        self.destination = tk.StringVar()
        self.node_selectors = []
        for title, variable in (("Desde", self.origin), ("Hasta", self.destination)):
            ttk.Label(traversal, text=title).pack(side="left", padx=(4, 2))
            selector = ttk.Combobox(traversal, textvariable=variable, width=6, state="readonly")
            selector.pack(side="left")
            selector.bind("<<ComboboxSelected>>", lambda _: self.clear_route())
            self.node_selectors.append(selector)
        for title, depth in (("BFS · amplitud", False), ("DFS · profundidad", True)):
            ttk.Button(traversal, text=title, command=lambda d=depth: self.traverse(d)).pack(side="left", padx=3)
        ttk.Button(traversal, text="Limpiar recorrido", command=self.clear_route).pack(side="left")
        self.route_text = tk.StringVar()
        ttk.Label(network, textvariable=self.route_text, wraplength=1050).pack(fill="x")
        panes = ttk.Panedwindow(network, orient="horizontal")
        panes.pack(fill="both", expand=True)
        self.view = NetworkView(panes, self.select)
        ttk.Button(timeline, text="100 %", width=6, command=self.view.reset_view).pack(side="left", padx=2)
        side = ttk.Frame(panes, padding=(8, 0))
        panes.add(self.view, weight=3)
        panes.add(side, weight=1)
        search = ttk.Frame(side)
        search.pack(fill="x")
        ttk.Entry(search, textvariable=self.query, width=10).pack(side="left")
        ttk.Button(search, text="Consultar ID", command=self.lookup).pack(side="left")
        self.pipebox = ttk.Combobox(side, textvariable=self.selected, state="readonly")
        self.pipebox.pack(fill="x", pady=4)
        self.pipebox.bind("<<ComboboxSelected>>", lambda _: self.select(self.selected.get()))
        for title, variable in (("Propiedades de la tubería", self.properties),
                                ("Estado en el instante visible", self.details)):
            group = ttk.LabelFrame(side, text=title, padding=(8, 3))
            group.pack(fill="x", pady=(0, 4))
            ttk.Label(group, textvariable=variable, justify="left").pack(anchor="w")
        ttk.Label(side, text="Tuberías por utilización de entrada").pack(anchor="w")
        self.ranking = table(side, ("ID", "Entrada m³/s", "O (%)", "Estado"), (54, 85, 66, 158))
        self.ranking.configure(selectmode="browse")
        self.ranking.bind("<<TreeviewSelect>>", self.from_table)
        ttk.Label(network, textvariable=self.status, wraplength=1100).pack(anchor="w", pady=4)
        for title, key in (
            ("S1 · Recomendación oficial del docente: 388 ha / 8 = 48,5 ha por fuente (12,5 %). Pesos por ID. Ejemplo de valor: 0.125.", "source_weights"),
            ("S3 · V = Qmáx / área circular (m/s). Velocidades alternativas por ID de tubería. Ejemplo: {\"P1\": 1.2}.", "speeds"),
            ("S5 · Salidas proporcionales a Qmáx. Para cambiar un nodo, indicar todas sus tuberías y pesos, cuya suma sea 1.", "outlet_weights")):
            ttk.Label(settings, text=title, wraplength=980).pack(anchor="w", pady=(8, 2))
            editor = tk.Text(settings, height=3, width=76)
            editor.insert("1.0", "{}")
            editor.pack(fill="x")
            self.editors[key] = editor
        ttk.Label(settings, text="S6 · Tras el tránsito se almacena todo excedente en la tubería. Factor de descarga × Qmáx (0 < factor ≤ 1). El volumen se conserva.").pack(anchor="w", pady=7)
        ttk.Entry(settings, textvariable=self.factor, width=10).pack(anchor="w")
        ttk.Label(settings, text='Los campos aceptan objetos JSON. {} usa los valores del modelo académico. Ejemplo S5 para esta red: {"7": {"P10": 0.4, "P15": 0.6}}. Los ajustes se aplican al iniciar una corrida.', wraplength=900).pack(anchor="w", pady=8)
        self.catalog = tk.StringVar()
        ttk.Label(compare, textvariable=self.catalog, wraplength=1090).pack(anchor="w", pady=4)
        ttk.Button(compare, text="Actualizar comparación", command=self.compare).pack(anchor="w")
        self.results = table(compare, ("Corrida / escenario", "Simulado (s)", "Q lluvia (m³/s)",
                             "Aportado (m³)", "Pico O (%)", "Tubería / t (s)", "IDs >100 %",
                             "Descarga (m³)", "Caudal (m³/s)"),
                             (185, 90, 100, 112, 95, 105, 90, 150, 145))
        self.comparison_info = tk.StringVar()
        ttk.Label(compare, textvariable=self.comparison_info, wraplength=1080).pack(anchor="w")
        self.results.bind("<<TreeviewSelect>>", self.compare_info)
        tabs.bind("<<NotebookTabChanged>>", lambda _: self.compare() if tabs.select() == str(compare) else None)
        self.install(load(DEFAULT_DATA))
        root.protocol("WM_DELETE_WINDOW", lambda: (self.pause(), root.destroy()))

    def install(self, data):
        self.pause()
        self.data = data
        self.run = None
        self.displayed_frame = None
        self.ranking.delete(*self.ranking.get_children())
        self.archived.clear()
        self.summaries.clear()
        self.results.delete(*self.results.get_children())
        self.comparison_info.set("")
        for editor in self.editors.values():
            editor.delete("1.0", "end")
            editor.insert("1.0", "{}")
        self.factor.set("1")
        self.names = {f"{k} · {cond} · {fmt(i)} mm/h": k for k, (i, cond) in data.scenarios.items()}
        self.catalog.set("Escenarios cargados   " + "   |   ".join(self.names))
        for selector in self.node_selectors:
            selector["values"] = sorted(data.graph.nodes)
        self.origin.set("6" if "6" in data.sources else data.sources[0])
        sink = "31" if "31" in data.sinks else data.sinks[0]
        self.destination.set(sink)
        self.results.heading(7, text=f"Vol. acum. en {sink} (m³)")
        self.results.heading(8, text=f"Q en {sink} al cierre (m³/s)")
        self.route_text.set("")
        self.scenarios["values"] = tuple(self.names)
        self.scenarios.current(0)
        keys = sorted(data.graph.pipes)
        self.pipebox["values"] = keys
        self.selected.set(keys[0])
        self.view.load(data)
        self.run = Simulation(data, self.names[self.scenario.get()])
        self.show_latest()

    def open_data(self, directory):
        path = filedialog.askdirectory() if directory else filedialog.askopenfilename(filetypes=[("Excel", "*.xlsx")])
        if path:
            try:
                data = load(path)
            except (ValueError, OSError, BadZipFile, InvalidFileException, KeyError, csv.Error, ParseError) as exc:
                messagebox.showerror("Error de carga", str(exc))
                return
            self.install(data)

    def start(self):
        try:
            values = {k: json.loads(e.get("1.0", "end"), parse_float=str) for k, e in self.editors.items()}
            if any(not isinstance(v, dict) for v in values.values()) or any(
                    not isinstance(v, dict) for v in values["outlet_weights"].values()):
                raise ValueError("Indica objetos JSON con pesos o velocidades por ID")
            options = Options(*(int(v.get()) for v in self.times), **values, discharge_factor=self.factor.get())
            new_run = Simulation(self.data, self.names[self.scenario.get()], options)
        except (ValueError, KeyError, TypeError) as exc:
            messagebox.showerror("Configuración inválida", str(exc))
            return
        self.pause()
        if self.run.current.time:
            self.archived.append(self.run)
        else:
            self.summaries.pop(self.run, None)
        self.run = new_run
        self.show_latest()
        self.resume()

    def pause(self):
        if self.timer is not None:
            self.after_cancel(self.timer)
            self.timer = None

    def resume(self):
        if self.timer is None and self.run.current.time < self.run.options.duration:
            self.show_latest()
            self.timer = self.after(100, self.tick)

    def tick(self):
        self.timer = None
        self.run.step()
        self.show_latest()
        if self.run.current.time < self.run.options.duration:
            self.timer = self.after(100, self.tick)

    def show_latest(self):
        index = len(self.run.history) - 1
        self.slider.configure(to=index)
        self.slider.set(index)
        self.refresh()
        if self.results.winfo_ismapped():
            self.compare()

    def seek(self, index):
        if self.run and int(float(index)) != len(self.run.history)-1:
            self.pause()
        self.refresh()

    def navigate(self, offset):
        self.pause()
        self.slider.set(int(self.slider.get()) + offset)
        self.refresh()

    def show_peak(self):
        self.pause()
        peak, key, time, _ = summary(self.run)
        index = next(i for i, frame in enumerate(self.run.history) if frame.time == time)
        self.slider.set(index)
        self.select(key if peak else self.selected.get())

    def refresh(self):
        if self.run is None:
            return
        index = int(self.slider.get())
        f = self.run.current
        if index != len(self.run.history)-1:
            f = next((value for i, value in enumerate(self.run.history) if i == index), f)
        key = self.selected.get()
        p = self.data.graph.pipes[key]
        s = f.states[key]
        self.clock.set(f"Escenario {self.run.scenario}   ·   Vista {f.time} s   ·   Simulado {self.run.current.time} s")
        self.properties.set(f"{p.id}   {p.start} → {p.end}\n"
                         f"L {fmt(p.length)} m    Ø {fmt(p.diameter)} m ({fmt(p.inches)} in)\n"
                         f"S {fmt(p.slope)} m/m    n {fmt(p.roughness)}    Qmáx {fmt(p.capacity,8)} m³/s\n"
                         f"V {fmt(self.run.speeds[key])} m/s    Tránsito {fmt(self.run.channels[key].travel,2)} s")
        self.details.set(f"t = {f.time} s   ·   {category(s.utilization)[2]}\n"
                         f"Entrada   {fmt(s.incoming)} m³/s    O = {fmt(s.utilization,3)} %\n"
                         f"Salida tras tránsito   {fmt(s.outgoing)} m³/s\n"
                         f"Volumen de salida del intervalo   {fmt(s.released)} m³\n"
                         f"Volumen retenido   {fmt(s.retained)} m³\nVolumen en tránsito   {fmt(s.transit)} m³")
        self.view.paint(f, key)
        if self.displayed_frame is not f:
            keep_visible = self.ranking.exists(key) and self.ranking.bbox(key)
            for i, k in enumerate(f.ranked()):
                state = f.states[k]
                row = (k, fmt(state.incoming), fmt(state.utilization, 2), category(state.utilization)[2])
                if self.ranking.exists(k):
                    self.ranking.item(k, values=row)
                    self.ranking.move(k, "", i)
                else:
                    self.ranking.insert("", "end", iid=k, values=row)
            self.displayed_frame = f
            if keep_visible:
                self.ranking.see(key)
        if self.ranking.selection() != (key,):
            self.ranking.selection_set(key)
            self.ranking.focus(key)
        self.back.state(["disabled" if index == 0 else "!disabled"])
        self.forward.state(["disabled" if index >= len(self.run.history)-1 else "!disabled"])
        self.status.set(f"Balance en t = {f.time} s (m³)    Aportado {fmt(f.supplied)}   ·   Descargado {fmt(f.discharged)}   ·   En tránsito {fmt(f.transit)}   ·   Retenido {fmt(f.retained)}   |   Descarga en sumidero {fmt(f.sink_flow)} m³/s")

    def select(self, key):
        self.selected.set(key)
        self.refresh()
        self.ranking.see(key)

    def from_table(self, event):
        rows = self.ranking.selection()
        if rows and rows[0] != self.selected.get():
            self.select(rows[0])

    def lookup(self):
        key = self.query.get().strip()
        graph = self.data.graph
        if key in graph.pipes:
            self.select(key)
        elif key in graph.nodes:
            outputs = ", ".join(p.id for p in graph.nodes[key]) or "ninguna"
            route = next((graph.path(key, sink) for sink in self.data.sinks if sink in graph.bfs(key)), [])
            messagebox.showinfo(f"Nodo {key}", f"Salidas: {outputs}\nCamino a descarga: {' → '.join(route)}\n"
                                f"BFS: {', '.join(graph.bfs(key))}\nDFS: {', '.join(graph.dfs(key))}")
        else:
            messagebox.showinfo("Consulta por ID", f"ID desconocido: {key}")

    def traverse(self, depth):
        start, end = self.origin.get(), self.destination.get()
        graph = self.data.graph
        order, parents = graph.walk(start, depth=depth, end=end)
        path = graph.reconstruct(parents, end)
        self.view.highlight_nodes(path or order)
        name = "DFS" if depth else "BFS"
        result = ("Camino resaltado   " + " → ".join(path) if path else
                  f"Sin camino dirigido de {start} a {end}. Se resaltan los nodos visitados.")
        self.route_text.set(f"{name} · Orden de visita   {', '.join(order)}\n{result}")

    def clear_route(self):
        self.view.highlight_nodes(())
        self.route_text.set("")

    def compare(self):
        if self.run is None:
            return
        for index, r in enumerate([*self.archived, self.run]):
            if r not in self.summaries:
                self.summaries[r] = RunSummary(r)
            stats = self.summaries[r]
            stats.update()
            f = r.current
            row = (f"{index+1} · {r.scenario} · {r.data.scenarios[r.scenario][1]}", f.time,
                   fmt(r.rain_flow), fmt(f.supplied), fmt(stats.peak, 2), f"{stats.pipe} / {stats.time}",
                   len(stats.exceeded), fmt(stats.volume), fmt(stats.flow))
            iid = str(index)
            if self.results.exists(iid):
                self.results.item(iid, values=row)
            else:
                self.results.insert("", "end", iid=iid, values=row)
        if not self.results.selection():
            self.results.selection_set(str(len(self.archived)))
        self.compare_info()

    def compare_info(self, _=None):
        ids = self.results.selection()
        if ids:
            r = [*self.archived, self.run][int(ids[0])]
            f = r.current
            stats = self.summaries[r]
            self.comparison_info.set(f"Corrida {int(ids[0])+1} · Tiempo {f.time}/{r.options.duration} s · "
                f"Paso {r.options.interval} s · Lluvia {r.options.rainfall} s\n"
                f"Tuberías que superaron el 100 %   {', '.join(sorted(stats.exceeded)) or 'Ninguna'}\n"
                f"Balance de red en m³   Aportado {fmt(f.supplied)} = descargado {fmt(f.discharged)} "
                f"+ en tránsito {fmt(f.transit)} + retenido {fmt(f.retained)}\nFactor S6 {r.factor}. "
                f"Pesos S1 {r.options.source_weights or 'equitativos'}. Velocidades S3 {r.options.speeds or 'Qmáx/área'}. "
                f"Salidas S5 {r.options.outlet_weights or 'proporcionales a Qmáx'}.")

    def save(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("Reporte CSV", "*.csv")])
        if path:
            try:
                export(self.run, path)
            except OSError as exc:
                messagebox.showerror("Exportación", str(exc))


def launch():
    root = tk.Tk()
    App(root)
    root.mainloop()
