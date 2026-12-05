"""Diagrama del Anexo 2 y disposición automática para otras redes."""
from math import hypot
import tkinter as tk
from tkinter import ttk
import networkx as nx
from .simulation import category
from .report import fmt


# Coordenadas del esquema docente, con origen en la esquina superior izquierda.
ANEXO2_POS = {
    "Q": (.31, .06), "6": (.41, .06), "R": (.51, .06),
    "O": (.31, .14), "P": (.51, .14),
    "5": (.31, .22), "N": (.41, .22), "7": (.51, .22), "8": (.70, .22), "9": (.85, .22),
    "26": (.31, .31), "25": (.41, .31), "M": (.51, .31),
    "24": (.31, .40), "J": (.41, .40), "23": (.51, .40), "K": (.70, .40), "L": (.85, .40),
    "G": (.26, .48), "H": (.41, .48), "I": (.51, .48),
    "3": (.34, .56), "F": (.41, .56), "12": (.51, .56), "11": (.70, .56), "10": (.85, .56),
    "31": (.06, .65), "29": (.16, .65), "30": (.26, .65), "D": (.34, .65), "E": (.51, .65),
    "C": (.16, .72), "22": (.51, .72), "15": (.85, .72),
    "1": (.16, .80), "27": (.26, .80), "13": (.42, .80), "21": (.51, .80), "14": (.70, .80),
    "A": (.42, .87), "B": (.51, .87), "16": (.85, .87),
    "19": (.42, .94), "20": (.51, .94), "18": (.70, .94), "17": (.85, .94),
}
MARGIN = 45


class NetworkView(ttk.Frame):
    def __init__(self, parent, select):
        super().__init__(parent)
        self.select = select
        self.canvas = tk.Canvas(self, background="#f5f8fa", highlightthickness=0)
        x = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        y = ttk.Scrollbar(self, command=self.canvas.yview)
        self.canvas.configure(xscrollcommand=x.set, yscrollcommand=y.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        y.grid(row=0, column=1, sticky="ns")
        x.grid(row=1, column=0, sticky="ew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.canvas.bind("<Configure>", lambda _: self.draw())
        self.canvas.bind("<Motion>", self.on_hover)
        self.canvas.bind("<Leave>", lambda _: self.set_hover(None))
        self.hovered = None
        self.hint = tk.StringVar(value=self.node_legend)
        ttk.Label(self, textvariable=self.hint, justify="left", anchor="w",
                  padding=(4, 2)).grid(row=2, column=0, columnspan=2, sticky="ew")
        self.data = None
        self.frame = None
        self.lines = {}

    node_legend = "Hexágono (S) · Fuente      Círculo · Intermedio      Cuadrado (T) · Sumidero\nSeñala un nodo o una tubería para consultar el instante visible."

    def on_hover(self, event):
        current = self.canvas.find_withtag("current")
        target = self.targets.get(current[0]) if current else None
        if target != self.hovered:
            self.set_hover(target)

    def set_hover(self, target):
        self.hovered = target
        self.canvas.configure(cursor="hand2" if target and target[0] == "pipe" else "")
        self.update_hint()

    def update_hint(self):
        if not self.hovered or self.frame is None:
            self.hint.set(self.node_legend)
            return
        kind, key = self.hovered
        frame = self.frame
        if kind == "node":
            node = key
            role = "Fuente" if node in self.data.sources else "Intermedio"
            if node in self.data.sinks:
                role = "Sumidero"
            connected = self.incident[node]
            received = sum(frame.states[p.id].outgoing for p in connected if p.end == node)
            key = max(connected, key=lambda p: frame.states[p.id].utilization).id
            heading = f"{role} {node} · Recibido por tuberías {fmt(received)} m³/s · t = {frame.time} s"
            prefix = "Tramo de mayor O"
        else:
            heading = f"Tubería {key} · t = {frame.time} s"
            prefix = "Tramo"
        pipe = self.data.graph.pipes[key]
        state = frame.states[key]
        self.hint.set(f"{heading}\n{prefix} {key} ({pipe.start} → {pipe.end}) · Entrada {fmt(state.incoming)} m³/s"
                      f" · O {fmt(state.utilization, 2)} % · {category(state.utilization)[2]}")

    def load(self, data):
        self.data = data
        self.frame = None
        self.incident = {node: [] for node in data.graph.nodes}
        for _, pipe in data.graph.pipes.items():
            self.incident[pipe.start].append(pipe)
            if pipe.end != pipe.start:
                self.incident[pipe.end].append(pipe)
        self.uses_annex = set(data.graph.nodes) == ANEXO2_POS.keys()
        if self.uses_annex:
            self.draw()
            return
        visual = nx.DiGraph()
        visual.add_edges_from((p.start, p.end) for _, p in data.graph.pipes.items())
        if nx.is_directed_acyclic_graph(visual):
            self.levels = [sorted(layer) for layer in nx.topological_generations(visual)]
            positions = {}
            for layer in self.levels:
                def center(node):
                    parents = list(visual.predecessors(node))
                    return sum(positions[p] for p in parents) / len(parents) if parents else 0
                layer.sort(key=center)
                positions.update({n: (i + .5) / len(layer) for i, n in enumerate(layer)})
        else:
            levels = [sorted(layer) for layer in nx.bfs_layers(visual.reverse(), data.sinks)]
            missing = sorted(set(data.graph.nodes) - set().union(*levels))
            self.levels = ([missing] if missing else []) + levels[::-1]
        self.draw()

    def draw(self):
        if self.data is None:
            return
        c = self.canvas
        c.delete("all")
        self.targets = {}
        self.set_hover(None)
        if self.uses_annex:
            # El área desplazable conserva la legibilidad en ventanas pequeñas.
            w, h = max(c.winfo_width(), 740), max(c.winfo_height(), 630)
            pos = {node: (MARGIN + x * (w - 2*MARGIN), MARGIN + y * (h - 2*MARGIN))
                   for node, (x, y) in ANEXO2_POS.items()}
        else:
            w = max(c.winfo_width(), 90 * max(map(len, self.levels)) + 2*MARGIN)
            h = max(c.winfo_height(), 60 * len(self.levels) + 2*MARGIN)
            pos = {}
            for row, layer in enumerate(self.levels):
                for column, node in enumerate(layer):
                    pos[node] = (MARGIN + (column + .5) * (w - 2*MARGIN) / len(layer),
                                 MARGIN + (row + .5) * (h - 2*MARGIN) / len(self.levels))
        c.configure(scrollregion=(0, 0, w, h))
        markers = {node: "(S)" for node in self.data.sources}
        markers.update({node: "(T)" for node in self.data.sinks})
        radii = {node: 15 if node in markers else 11 for node in pos}
        self.lines = {}
        self.halo = c.create_line(0, 0, 0, 0, width=8, fill="#1f3249", state="hidden")
        for key, pipe in self.data.graph.pipes.items():
            x, y = pos[pipe.start]
            u, v = pos[pipe.end]
            length = max(1, hypot(u-x, v-y))
            dx, dy = (u-x)/length, (v-y)/length
            tail, tip = radii[pipe.start] + 1, radii[pipe.end] + 1
            line = c.create_line(x+tail*dx, y+tail*dy, u-tip*dx, v-tip*dy,
                                 arrow="last", width=3, fill="#39834d")
            self.lines[key] = line
            self.targets[line] = ("pipe", key)
            c.tag_bind(line, "<Button-1>", lambda _, k=key: self.select(k))
        for node, (x, y) in pos.items():
            fill = "#164e63" if node in self.data.sources else "#263850"
            if node in self.data.sinks:
                fill = "#6c356f"
            radius = radii[node]
            label = f"{node}\n{markers[node]}" if node in markers else node
            bounds = (x-radius, y-radius, x+radius, y+radius)
            if node in self.data.sinks:
                symbol = c.create_rectangle(*bounds, fill=fill, outline="white")
            elif node in self.data.sources:
                symbol = c.create_polygon(x-radius, y, x-10, y-radius, x+10, y-radius,
                                          x+radius, y, x+10, y+radius, x-10, y+radius,
                                          fill=fill, outline="white")
            else:
                symbol = c.create_oval(*bounds, fill=fill, outline="white")
            caption = c.create_text(x, y, text=label, font=("TkDefaultFont", -10), justify="center",
                                    fill="white", tags=("node_id",))
            self.targets[symbol] = self.targets[caption] = ("node", node)
        # Reservar primero el espacio de los tramos cortos, con menos sitios libres.
        def span(entry):
            _, pipe = entry
            x, y = pos[pipe.start]
            u, v = pos[pipe.end]
            return hypot(u-x, v-y)

        occupied = [c.bbox(item) for item in c.find_withtag("node_id")]
        self.pipe_ids = {}
        for key, pipe in sorted(self.data.graph.pipes.items(), key=span):
            label = self.pipe_label(key, pos[pipe.start], pos[pipe.end], w, h, occupied)
            occupied.append(c.bbox(label))
            self.targets[label] = ("pipe", key)
            self.pipe_ids[key] = label
            c.tag_bind(label, "<Button-1>", lambda _, k=key: self.select(k))
        if self.frame:
            self.paint(self.frame, self.selected)

    def pipe_label(self, key, start, end, width, height, occupied):
        """Sitúa el ID junto al tramo usando los límites reales de los textos de Tk."""
        c = self.canvas
        x, y = start
        dx, dy = end[0] - x, end[1] - y
        length = max(1, hypot(dx, dy))
        # Preferir encima de una horizontal y a la izquierda de una vertical.
        normal_x, normal_y = -dy / length, dx / length
        if normal_y > 0 or (normal_y == 0 and normal_x > 0):
            normal_x, normal_y = -normal_x, -normal_y
        if self.uses_annex and normal_y == 0 and key in {
                "P7", "P9", "P15", "P20", "P39", "P40", "P41", "P42", "P49", "P55", "P56"}:
            normal_x = -normal_x
        label = c.create_text(0, 0, text=key, fill="#273b46", font=("TkDefaultFont", -10),
                              tags=("pipe_id",))
        left, top, right, bottom = c.bbox(label)
        best = None
        for gap in (12, 14, 16, 18, 21, 24, 28, 34, 42, 50, 60, 72, 86):
            for fraction in (.5, .4, .6, .3, .7, .2, .8):
                for side in (1, -1):
                    px = round(x + fraction*dx + side*gap*normal_x)
                    py = round(y + fraction*dy + side*gap*normal_y)
                    l, t, r, b = px + left, py + top, px + right, py + bottom
                    if l < 0 or t < 0 or r > width or b > height:
                        continue
                    texts = sum(l-2 < x2 and r+2 > x1 and t-2 < y2 and b+2 > y1
                                for x1, y1, x2, y2 in occupied)
                    hits = (texts, len(c.find_overlapping(l-1, t-1, r+1, b+1)))
                    if hits == (0, 0):
                        c.coords(label, px, py)
                        return label
                    if best is None or hits < best[0]:
                        best = (hits, px, py)
        if best:
            c.coords(label, *best[1:])
        return label

    def paint(self, frame, selected):
        if self.frame and self.selected != selected:
            self.canvas.itemconfigure(self.pipe_ids[self.selected], font=("TkDefaultFont", -10))
        self.frame, self.selected = frame, selected
        self.canvas.itemconfigure(self.pipe_ids[selected], font=("TkDefaultFont", -10, "underline"))
        self.canvas.coords(self.halo, *self.canvas.coords(self.lines[selected]))
        self.canvas.itemconfigure(self.halo, state="disabled")
        for key, line in self.lines.items():
            self.canvas.itemconfigure(line, fill=category(frame.states[key].utilization)[1],
                                      width=5 if key == selected else 3)
        self.update_hint()
