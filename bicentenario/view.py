# creado por:
# Uber Banquez Martinez 6902510040
# Luifer De Aguas 6902510032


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
        self.zoom = 1.0
        self.base_size = None
        self.scroll_remainder = (0.0, 0.0)
        self.dragging = False
        self.canvas.bind("<Control-MouseWheel>", self.zoom_at_pointer)
        if self.tk.call("tk", "windowingsystem") == "x11":
            self.canvas.bind("<Control-Button-4>", self.zoom_at_pointer)
            self.canvas.bind("<Control-Button-5>", self.zoom_at_pointer)
        for button in (2, 3):
            self.canvas.bind(f"<ButtonPress-{button}>", self.start_pan)
            self.canvas.bind(f"<B{button}-Motion>", self.pan)
            self.canvas.bind(f"<ButtonRelease-{button}>", self.end_pan)
        self.hovered = None
        self.hint = tk.StringVar(value=self.node_legend)
        ttk.Label(self, textvariable=self.hint, justify="left", anchor="w",
                  padding=(4, 2)).grid(row=2, column=0, columnspan=2, sticky="ew")
        self.data = None
        self.frame = None
        self.lines = {}

    node_legend = ("Hexágono (S) · Fuente      Círculo · Intermedio      Cuadrado (T) · Sumidero\n"
                   "Ctrl + rueda para zoom · Arrastra con el botón central o derecho para mover la vista.")

    def on_hover(self, event):
        current = self.canvas.find_withtag("current")
        target = self.targets.get(current[0]) if current else None
        if target != self.hovered:
            self.set_hover(target)

    def start_pan(self, event):
        self.dragging = True
        self.set_hover(None)
        self.canvas.configure(cursor="fleur")
        self.canvas.scan_mark(event.x, event.y)
        return "break"

    def pan(self, event):
        if self.dragging:
            self.canvas.scan_dragto(event.x, event.y, gain=1)
        return "break"

    def end_pan(self, event):
        self.dragging = False
        self.canvas.configure(cursor="")
        self.on_hover(event)
        return "break"

    def zoom_at_pointer(self, event):
        c = self.canvas
        steps = {4: 1, 5: -1}.get(event.num)
        if steps is None:
            delta = event.delta
            if not delta:
                return "break"
            steps = (1 if delta > 0 else -1) * min(8, max(1, abs(delta) // 120))
        new_zoom = max(0.5, min(3.0, self.zoom * 1.2**steps))
        if self.base_size and new_zoom != self.zoom:
            factor = new_zoom / self.zoom
            # Mantener bajo el cursor el mismo punto del esquema tras cambiar de escala.
            rx, ry = self.scroll_remainder
            left = (c.canvasx(event.x) + rx) * factor - event.x
            top = (c.canvasy(event.y) + ry) * factor - event.y
            self.zoom = new_zoom
            self.scale_items(factor)
            self.position_view(left, top)
        return "break"

    def position_view(self, left, top):
        c = self.canvas
        w, h = self.base_size
        # Incluir la ventana visible permite conservar el ancla incluso al alejar.
        width, height = c.winfo_width(), c.winfo_height()
        # Tk desplaza el visor por píxeles enteros. Conservar la fracción evita
        # que el punto bajo el puntero derive durante una secuencia de giros.
        x, y = round(left), round(top)
        self.scroll_remainder = (left - x, top - y)
        x0, y0 = min(-width // 2, x), min(-height // 2, y)
        x1 = max(round(w * self.zoom + width / 2), x + width)
        y1 = max(round(h * self.zoom + height / 2), y + height)
        c.configure(scrollregion=(x0, y0, x1, y1))
        c.xview_moveto((x - x0) / (x1 - x0))
        c.yview_moveto((y - y0) / (y1 - y0))

    @property
    def label_font(self):
        return ("TkDefaultFont", -max(7, round(10 * self.zoom)))

    def scale_items(self, factor):
        c = self.canvas
        c.scale("all", 0, 0, factor, factor)
        for tag in ("node_id", "pipe_id"):
            c.itemconfigure(tag, font=self.label_font)
        c.itemconfigure("pipe_line", width=3 * self.zoom,
                        arrowshape=tuple(n * self.zoom for n in (8, 10, 3)))
        c.itemconfigure(self.halo, width=8 * self.zoom)
        self.highlight_nodes(self.route_nodes)
        if self.frame:
            self.paint(self.frame, self.selected)

    def reset_view(self):
        if self.base_size:
            factor = 1 / self.zoom
            self.zoom = 1.0
            self.scale_items(factor)
            w, h = self.base_size
            self.position_view((w - self.canvas.winfo_width()) / 2,
                               (h - self.canvas.winfo_height()) / 2)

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
        self.route_nodes = set()
        self.frame = None
        self.zoom = 1.0
        self.base_size = None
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
        left, top = (c.canvasx(0), c.canvasy(0)) if self.base_size else (0, 0)
        self.base_size = w, h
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
                                 arrow="last", width=3, fill="#39834d", tags=("pipe_line",))
            self.lines[key] = line
            self.targets[line] = ("pipe", key)
            c.tag_bind(line, "<Button-1>", lambda _, k=key: self.select(k))
        self.node_symbols = {}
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
            self.node_symbols[node] = symbol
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
        self.scale_items(self.zoom)
        self.position_view(left, top)

    def highlight_nodes(self, nodes):
        self.route_nodes = set(nodes)
        for node, item in self.node_symbols.items():
            marked = node in self.route_nodes
            self.canvas.itemconfigure(item, outline="#3978f6" if marked else "white",
                                      width=max(1, (4 if marked else 1) * self.zoom))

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
            self.canvas.itemconfigure(self.pipe_ids[self.selected], font=self.label_font)
        self.frame, self.selected = frame, selected
        self.canvas.itemconfigure(self.pipe_ids[selected], font=(*self.label_font, "underline"))
        self.canvas.coords(self.halo, *self.canvas.coords(self.lines[selected]))
        self.canvas.itemconfigure(self.halo, state="disabled")
        for key, line in self.lines.items():
            self.canvas.itemconfigure(line, fill=category(frame.states[key].utilization)[1],
                                      width=(5 if key == selected else 3) * self.zoom)
        self.update_hint()
