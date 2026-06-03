

import tkinter as tk
from tkinter import ttk, messagebox, font
import mysql.connector
from mysql.connector import Error
import datetime

# ═══════════════════════════════════════════════════════════════
#  CAPA DE PERSISTENCIA - Base de Datos MySQL
# ═══════════════════════════════════════════════════════════════

class BaseDatos:
    """Gestiona la conexión y operaciones con MySQL."""

    HOST     = "localhost"
    PUERTO   = 3307
    USUARIO  = "root"
    PASSWORD = "mysql123"
    BASE     = "tienda_mascotas"

    def __init__(self):
        self.conexion = None
        self._conectar()
        self._crear_tablas()

    def _conectar(self):
        try:
            self.conexion = mysql.connector.connect(
                host=self.HOST,
                port=self.PUERTO,
                user=self.USUARIO,
                password=self.PASSWORD,
                database=self.BASE,
                auth_plugin="mysql_native_password",
            )
        except Error as e:
            raise ConnectionError(
                f"No se pudo conectar a MySQL.\n"
                f"Verifica usuario/contraseña en la clase BaseDatos y que la base '{self.BASE}' exista.\n"
                f"Si tu servidor usa auth_gssapi_client, crea un usuario MySQL con "
                f"mysql_native_password o cambia `USUARIO`/`PASSWORD` por uno compatible.\n\n"
                f"Error: {e}"
            )

    def _crear_tablas(self):
        cursor = self.conexion.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS mascotas (
                id          INT           AUTO_INCREMENT PRIMARY KEY,
                nombre      VARCHAR(100)  NOT NULL,
                especie     VARCHAR(60)   NOT NULL,
                raza        VARCHAR(80)   NOT NULL,
                edad        DECIMAL(4,1)  NOT NULL,
                precio      DECIMAL(10,2) NOT NULL,
                stock       INT           NOT NULL DEFAULT 1,
                disponible  TINYINT(1)    NOT NULL DEFAULT 1,
                CONSTRAINT chk_edad   CHECK (edad >= 0),
                CONSTRAINT chk_precio CHECK (precio > 0),
                CONSTRAINT chk_stock  CHECK (stock >= 0)
            ) ENGINE=InnoDB
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ventas (
                id          INT           AUTO_INCREMENT PRIMARY KEY,
                mascota_id  INT           NOT NULL,
                nombre      VARCHAR(100)  NOT NULL,
                especie     VARCHAR(60)   NOT NULL,
                precio      DECIMAL(10,2) NOT NULL,
                cantidad    INT           NOT NULL DEFAULT 1,
                fecha       DATETIME      NOT NULL,
                FOREIGN KEY (mascota_id) REFERENCES mascotas(id)
            ) ENGINE=InnoDB
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS banos (
                id              INT           AUTO_INCREMENT PRIMARY KEY,
                mascota_nombre  VARCHAR(100)  NOT NULL,
                especie         VARCHAR(60)   NOT NULL,
                precio_bano     DECIMAL(10,2) NOT NULL,
                observacion     VARCHAR(255),
                fecha           DATETIME      NOT NULL,
                CONSTRAINT chk_precio_bano CHECK (precio_bano > 0)
            ) ENGINE=InnoDB
        """)

        self.conexion.commit()
        cursor.close()

    def cursor(self):
        if not self.conexion.is_connected():
            self.conexion.reconnect(attempts=3, delay=1)
        return self.conexion.cursor(dictionary=True)

    def commit(self):
        self.conexion.commit()

    def cerrar(self):
        if self.conexion and self.conexion.is_connected():
            self.conexion.close()


# ═══════════════════════════════════════════════════════════════
#  MODELOS - Programación Orientada a Objetos
# ═══════════════════════════════════════════════════════════════

class TipoMascota:
    """Representa las características de un tipo/registro de mascota."""

    def __init__(self, id, nombre, especie, raza, edad, precio, stock, disponible=1):
        self.id        = id
        self.nombre    = nombre
        self.especie   = especie
        self.raza      = raza
        self.edad      = float(edad)
        self.precio    = float(precio)
        self.stock     = int(stock)
        self.disponible = int(disponible)

    def mostrar(self) -> str:
        estado = "✅ Disponible" if self.disponible else "❌ No disponible"
        return (
            f"ID: {self.id} | {self.nombre} ({self.especie} - {self.raza}) "
            f"| Edad: {self.edad} años | Precio: ${self.precio:.2f} "
            f"| Stock: {self.stock} | {estado}"
        )

    def __repr__(self):
        return f"<TipoMascota id={self.id} nombre='{self.nombre}'>"


class RegistroVenta:
    """Representa una transacción de venta."""

    def __init__(self, id, mascota_id, nombre, especie, precio, cantidad, fecha):
        self.id         = id
        self.mascota_id = mascota_id
        self.nombre     = nombre
        self.especie    = especie
        self.precio     = float(precio)
        self.cantidad   = int(cantidad)
        self.fecha      = str(fecha)

    def mostrar(self) -> str:
        return (
            f"Venta #{self.id} | {self.nombre} ({self.especie}) "
            f"| Cant: {self.cantidad} | Total: ${self.precio * self.cantidad:.2f} | {self.fecha}"
        )


class RegistroBano:
    """Representa un servicio de baño registrado."""

    def __init__(self, id, mascota_nombre, especie, precio_bano, observacion, fecha):
        self.id             = id
        self.mascota_nombre = mascota_nombre
        self.especie        = especie
        self.precio_bano    = float(precio_bano)
        self.observacion    = observacion
        self.fecha          = str(fecha)

    def mostrar(self) -> str:
        obs = self.observacion if self.observacion else "Sin observaciones"
        return (
            f"Baño #{self.id} | {self.mascota_nombre} ({self.especie}) "
            f"| Precio: ${self.precio_bano:.2f} | {obs} | {self.fecha}"
        )


# ═══════════════════════════════════════════════════════════════
#  LÓGICA DE NEGOCIO - Clase Mascota (Gestión del sistema)
# ═══════════════════════════════════════════════════════════════

class Mascota:
    """
    Clase de gestión principal del inventario de mascotas.
    Implementa CRUD completo + servicio de baño con persistencia MySQL.
    """

    def __init__(self, db: BaseDatos):
        self.db = db

    # ── CREATE ─────────────────────────────────────────────────

    def agregar_mascota(self, nombre: str, especie: str, raza: str,
                        edad: float, precio: float, stock: int) -> TipoMascota:
        """Agrega una mascota al inventario. Valida datos antes de insertar."""
        nombre  = nombre.strip()
        especie = especie.strip()
        raza    = raza.strip()

        if not nombre or not especie or not raza:
            raise ValueError("Nombre, especie y raza no pueden estar vacíos.")
        if edad < 0:
            raise ValueError("La edad no puede ser negativa.")
        if precio <= 0:
            raise ValueError("El precio debe ser mayor a 0.")
        if stock < 0:
            raise ValueError("El stock no puede ser negativo.")

        cursor = self.db.cursor()
        cursor.execute(
            "INSERT INTO mascotas (nombre, especie, raza, edad, precio, stock) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (nombre, especie, raza, edad, precio, stock)
        )
        self.db.commit()
        nuevo_id = cursor.lastrowid
        cursor.close()
        return TipoMascota(nuevo_id, nombre, especie, raza, edad, precio, stock)

    # ── READ ───────────────────────────────────────────────────

    def mostrar_mascotas(self) -> list[TipoMascota]:
        """Devuelve todas las mascotas registradas."""
        cursor = self.db.cursor()
        cursor.execute("SELECT * FROM mascotas ORDER BY id")
        filas = cursor.fetchall()
        cursor.close()
        return [TipoMascota(**f) for f in filas]

    def buscar_mascota(self, id: int) -> TipoMascota | None:
        """Busca una mascota por ID. Retorna None si no existe."""
        cursor = self.db.cursor()
        cursor.execute("SELECT * FROM mascotas WHERE id = %s", (id,))
        fila = cursor.fetchone()
        cursor.close()
        return TipoMascota(**fila) if fila else None

    def buscar_por_nombre(self, nombre: str) -> list[TipoMascota]:
        """Busca mascotas cuyo nombre contenga el texto dado."""
        cursor = self.db.cursor()
        cursor.execute(
            "SELECT * FROM mascotas WHERE nombre LIKE %s ORDER BY id",
            (f"%{nombre}%",)
        )
        filas = cursor.fetchall()
        cursor.close()
        return [TipoMascota(**f) for f in filas]

    # ── UPDATE ─────────────────────────────────────────────────

    def actualizar_mascota(self, id: int, nuevo_precio: float = None,
                           nuevo_stock: int = None) -> TipoMascota:
        """Modifica precio y/o stock de una mascota por ID."""
        mascota = self.buscar_mascota(id)
        if not mascota:
            raise ValueError(f"No existe mascota con ID {id}.")
        if nuevo_precio is not None and nuevo_precio <= 0:
            raise ValueError("El nuevo precio debe ser mayor a 0.")
        if nuevo_stock is not None and nuevo_stock < 0:
            raise ValueError("El stock no puede ser negativo.")

        precio = nuevo_precio if nuevo_precio is not None else mascota.precio
        stock  = nuevo_stock  if nuevo_stock  is not None else mascota.stock

        cursor = self.db.cursor()
        cursor.execute(
            "UPDATE mascotas SET precio = %s, stock = %s WHERE id = %s",
            (precio, stock, id)
        )
        self.db.commit()
        cursor.close()
        mascota.precio = precio
        mascota.stock  = stock
        return mascota

    # ── DELETE ─────────────────────────────────────────────────

    def eliminar_mascota(self, id: int) -> str:
        """Elimina una mascota del sistema por ID."""
        mascota = self.buscar_mascota(id)
        if not mascota:
            raise ValueError(f"No existe mascota con ID {id}.")
        cursor = self.db.cursor()
        cursor.execute("DELETE FROM mascotas WHERE id = %s", (id,))
        self.db.commit()
        cursor.close()
        return f"Mascota '{mascota.nombre}' (ID {id}) eliminada correctamente."

    # ── VENTA ──────────────────────────────────────────────────

    def vender_mascota(self, id: int, cantidad: int = 1) -> RegistroVenta:
        """Registra la venta de una mascota y descuenta del stock."""
        mascota = self.buscar_mascota(id)
        if not mascota:
            raise ValueError(f"No existe mascota con ID {id}.")
        if mascota.stock < cantidad:
            raise ValueError(
                f"Stock insuficiente. Disponible: {mascota.stock}, solicitado: {cantidad}."
            )
        if cantidad <= 0:
            raise ValueError("La cantidad debe ser mayor a 0.")

        nuevo_stock = mascota.stock - cantidad
        cursor = self.db.cursor()
        cursor.execute("UPDATE mascotas SET stock = %s WHERE id = %s", (nuevo_stock, id))

        fecha = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute(
            "INSERT INTO ventas (mascota_id, nombre, especie, precio, cantidad, fecha) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (id, mascota.nombre, mascota.especie, mascota.precio, cantidad, fecha)
        )
        self.db.commit()
        venta_id = cursor.lastrowid
        cursor.close()
        return RegistroVenta(venta_id, id, mascota.nombre, mascota.especie,
                             mascota.precio, cantidad, fecha)

    def historial_ventas(self) -> list[RegistroVenta]:
        cursor = self.db.cursor()
        cursor.execute("SELECT * FROM ventas ORDER BY fecha DESC")
        filas = cursor.fetchall()
        cursor.close()
        return [RegistroVenta(**f) for f in filas]

    # ── BAÑO ───────────────────────────────────────────────────

    def banar_mascota(self, mascota_nombre: str, especie: str,
                      precio: float, observacion: str = "") -> RegistroBano:
        """Registra el servicio de baño de una mascota."""
        mascota_nombre = mascota_nombre.strip()
        especie        = especie.strip()

        if not mascota_nombre or not especie:
            raise ValueError("Nombre y especie de la mascota son obligatorios.")
        if precio <= 0:
            raise ValueError("El precio del baño debe ser mayor a 0.")

        fecha = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor = self.db.cursor()
        cursor.execute(
            "INSERT INTO banos (mascota_nombre, especie, precio_bano, observacion, fecha) "
            "VALUES (%s, %s, %s, %s, %s)",
            (mascota_nombre, especie, precio, observacion, fecha)
        )
        self.db.commit()
        bano_id = cursor.lastrowid
        cursor.close()
        return RegistroBano(bano_id, mascota_nombre, especie, precio, observacion, fecha)

    def historial_banos(self) -> list[RegistroBano]:
        cursor = self.db.cursor()
        cursor.execute("SELECT * FROM banos ORDER BY fecha DESC")
        filas = cursor.fetchall()
        cursor.close()
        return [RegistroBano(**f) for f in filas]


# ═══════════════════════════════════════════════════════════════
#  INTERFAZ GRÁFICA - Tkinter
# ═══════════════════════════════════════════════════════════════

# Paleta de colores
C = {
    "bg":        "#0F1923",
    "panel":     "#16232E",
    "card":      "#1E3040",
    "accent":    "#00C896",
    "accent2":   "#FF6B6B",
    "accent3":   "#FFD166",
    "text":      "#E8F4F8",
    "muted":     "#6B8FA3",
    "border":    "#2A4560",
    "white":     "#FFFFFF",
    "hover":     "#00A87E",
    "danger":    "#E05454",
    "info":      "#3B9ECC",
}

FONT_TITLE  = ("Segoe UI", 20, "bold")
FONT_SUB    = ("Segoe UI", 13, "bold")
FONT_BODY   = ("Segoe UI", 10)
FONT_MONO   = ("Consolas", 10)
FONT_BTN    = ("Segoe UI", 10, "bold")
FONT_SMALL  = ("Segoe UI", 9)


def styled_btn(parent, text, command, color=None, width=18):
    color = color or C["accent"]
    btn = tk.Button(
        parent, text=text, command=command,
        bg=color, fg=C["white"], relief="flat",
        font=FONT_BTN, cursor="hand2",
        padx=10, pady=6, width=width,
        activebackground=C["hover"], activeforeground=C["white"],
        bd=0
    )
    return btn


def label_entry(parent, label_text, row, col=0, width=22, default=""):
    tk.Label(parent, text=label_text, bg=C["card"], fg=C["muted"],
             font=FONT_SMALL).grid(row=row, column=col, sticky="w", padx=6, pady=2)
    var = tk.StringVar(value=default)
    entry = tk.Entry(parent, textvariable=var, width=width,
                     bg=C["panel"], fg=C["text"], insertbackground=C["accent"],
                     relief="flat", font=FONT_BODY, bd=4)
    entry.grid(row=row, column=col+1, padx=6, pady=2, sticky="ew")
    return var


def make_treeview(parent, columns, heights=10):
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Custom.Treeview",
        background=C["panel"], foreground=C["text"],
        rowheight=26, fieldbackground=C["panel"],
        borderwidth=0, font=FONT_BODY
    )
    style.configure("Custom.Treeview.Heading",
        background=C["card"], foreground=C["accent"],
        font=FONT_BTN, borderwidth=0, relief="flat"
    )
    style.map("Custom.Treeview",
        background=[("selected", C["accent"])],
        foreground=[("selected", C["bg"])]
    )
    tree = ttk.Treeview(parent, columns=columns, show="headings",
                        height=heights, style="Custom.Treeview")
    scrollbar = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
    tree.configure(yscroll=scrollbar.set)
    return tree, scrollbar


# ───────────────────────────────────────────────────────────────

class AppTienda(tk.Tk):
    """Ventana principal de la aplicación."""

    def __init__(self):
        super().__init__()
        self.title("🐾 PetShop Manager — Sistema de Tienda de Mascotas")
        self.configure(bg=C["bg"])
        self.geometry("1200x760")
        self.minsize(900, 600)
        self.resizable(True, True)

        # Inicializar capa de datos
        self.db      = BaseDatos()
        self.gestor  = Mascota(self.db)

        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── Construcción UI ────────────────────────────────────────

    def _build_ui(self):
        # Cabecera
        header = tk.Frame(self, bg=C["panel"], height=64)
        header.pack(fill="x", padx=0, pady=0)
        tk.Label(header, text="🐾  PetShop Manager",
                 bg=C["panel"], fg=C["accent"],
                 font=("Segoe UI", 18, "bold")).pack(side="left", padx=20, pady=14)
        tk.Label(header, text="Sistema de Gestión de Tienda de Mascotas",
                 bg=C["panel"], fg=C["muted"], font=FONT_BODY).pack(side="left", padx=4, pady=14)

        # Notebook (pestañas)
        nb_frame = tk.Frame(self, bg=C["bg"])
        nb_frame.pack(fill="both", expand=True, padx=16, pady=(8, 16))

        style = ttk.Style()
        style.configure("TNotebook", background=C["bg"], borderwidth=0)
        style.configure("TNotebook.Tab",
            background=C["panel"], foreground=C["muted"],
            padding=[14, 6], font=FONT_BTN
        )
        style.map("TNotebook.Tab",
            background=[("selected", C["card"])],
            foreground=[("selected", C["accent"])]
        )

        self.nb = ttk.Notebook(nb_frame)
        self.nb.pack(fill="both", expand=True)

        self._tab_inventario()
        self._tab_ventas()
        self._tab_banos()
        self._tab_historial()

    # ══════════════════════════════════════════════════════════
    #  TAB 1: INVENTARIO (CRUD)
    # ══════════════════════════════════════════════════════════

    def _tab_inventario(self):
        tab = tk.Frame(self.nb, bg=C["bg"])
        self.nb.add(tab, text="📦  Inventario")

        # Panel izquierdo: formulario
        left = tk.Frame(tab, bg=C["card"], width=320)
        left.pack(side="left", fill="y", padx=(0, 8), pady=0)
        left.pack_propagate(False)

        tk.Label(left, text="Gestión de Mascotas", bg=C["card"],
                 fg=C["text"], font=FONT_SUB).pack(pady=(16,6), padx=16, anchor="w")
        tk.Frame(left, bg=C["accent"], height=2).pack(fill="x", padx=16, pady=(0,10))

        form = tk.Frame(left, bg=C["card"])
        form.pack(fill="x", padx=14, pady=4)

        self.inv_nombre   = label_entry(form, "Nombre *",   0)
        self.inv_especie  = label_entry(form, "Especie *",  1)
        self.inv_raza     = label_entry(form, "Raza *",     2)
        self.inv_edad     = label_entry(form, "Edad (años)",3, default="0")
        self.inv_precio   = label_entry(form, "Precio ($) *",4, default="0")
        self.inv_stock    = label_entry(form, "Stock *",    5, default="1")

        btn_frame = tk.Frame(left, bg=C["card"])
        btn_frame.pack(padx=14, pady=8, fill="x")

        styled_btn(btn_frame, "➕ Agregar",    self._agregar_mascota,  C["accent"]).pack(fill="x", pady=2)
        styled_btn(btn_frame, "✏️ Actualizar", self._actualizar_mascota, C["info"]).pack(fill="x", pady=2)
        styled_btn(btn_frame, "🗑️ Eliminar",  self._eliminar_mascota,  C["danger"]).pack(fill="x", pady=2)
        styled_btn(btn_frame, "🛒 Vender",    self._vender_rapido,     C["accent3"]).pack(fill="x", pady=2)
        styled_btn(btn_frame, "🔄 Limpiar",   self._limpiar_inv,       C["muted"]).pack(fill="x", pady=2)

        # Búsqueda
        busq = tk.Frame(left, bg=C["card"])
        busq.pack(padx=14, pady=(4,0), fill="x")
        tk.Label(busq, text="Buscar por nombre:", bg=C["card"],
                 fg=C["muted"], font=FONT_SMALL).pack(anchor="w")
        self.inv_buscar = tk.StringVar()
        tk.Entry(busq, textvariable=self.inv_buscar, width=24,
                 bg=C["panel"], fg=C["text"], insertbackground=C["accent"],
                 relief="flat", font=FONT_BODY, bd=4).pack(fill="x", pady=2)
        styled_btn(busq, "🔍 Buscar", self._buscar_mascota, C["panel"], width=14).pack(fill="x", pady=2)
        styled_btn(busq, "📋 Ver todo", self._cargar_inventario, C["panel"], width=14).pack(fill="x", pady=2)

        tk.Label(left, text="💡 Selecciona una fila para editar o eliminar",
                 bg=C["card"], fg=C["muted"], font=("Segoe UI", 8),
                 wraplength=270).pack(pady=8, padx=14, anchor="w")

        # Panel derecho: tabla
        right = tk.Frame(tab, bg=C["bg"])
        right.pack(side="left", fill="both", expand=True, pady=0)

        tk.Label(right, text="Inventario Actual", bg=C["bg"],
                 fg=C["text"], font=FONT_SUB).pack(anchor="w", padx=4, pady=(12,4))

        cols = ("ID", "Nombre", "Especie", "Raza", "Edad", "Precio", "Stock", "Estado")
        tree_frame = tk.Frame(right, bg=C["bg"])
        tree_frame.pack(fill="both", expand=True, padx=4)

        self.inv_tree, sb = make_treeview(tree_frame, cols, heights=18)
        widths = [40, 130, 100, 110, 55, 80, 60, 90]
        for col, w in zip(cols, widths):
            self.inv_tree.heading(col, text=col)
            self.inv_tree.column(col, width=w, anchor="center")

        self.inv_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.inv_tree.bind("<<TreeviewSelect>>", self._seleccionar_inv)

        self._cargar_inventario()

    def _cargar_inventario(self, mascotas=None):
        self.inv_tree.delete(*self.inv_tree.get_children())
        lista = mascotas if mascotas is not None else self.gestor.mostrar_mascotas()
        for m in lista:
            estado = "✅ Disp." if m.disponible else "❌ N/Disp."
            self.inv_tree.insert("", "end", values=(
                m.id, m.nombre, m.especie, m.raza,
                f"{m.edad:.1f}", f"${m.precio:.2f}", m.stock, estado
            ))

    def _seleccionar_inv(self, event):
        sel = self.inv_tree.selection()
        if not sel:
            return
        vals = self.inv_tree.item(sel[0], "values")
        self.inv_nombre.set(vals[1])
        self.inv_especie.set(vals[2])
        self.inv_raza.set(vals[3])
        self.inv_edad.set(vals[4])
        self.inv_precio.set(vals[5].replace("$", ""))
        self.inv_stock.set(vals[6])
        self._inv_sel_id = int(vals[0])

    def _limpiar_inv(self):
        self.inv_nombre.set("")
        self.inv_especie.set("")
        self.inv_raza.set("")
        self.inv_edad.set("0")
        self.inv_precio.set("0")
        self.inv_stock.set("1")
        self._inv_sel_id = None
        self.inv_tree.selection_remove(self.inv_tree.selection())

    def _agregar_mascota(self):
        try:
            m = self.gestor.agregar_mascota(
                nombre   = self.inv_nombre.get(),
                especie  = self.inv_especie.get(),
                raza     = self.inv_raza.get(),
                edad     = float(self.inv_edad.get() or 0),
                precio   = float(self.inv_precio.get() or 0),
                stock    = int(self.inv_stock.get() or 0),
            )
            self._cargar_inventario()
            self._limpiar_inv()
            messagebox.showinfo("✅ Mascota agregada",
                f"'{m.nombre}' registrada con ID {m.id}.")
        except ValueError as e:
            messagebox.showerror("Error de validación", str(e))

    def _actualizar_mascota(self):
        if not hasattr(self, "_inv_sel_id") or not self._inv_sel_id:
            messagebox.showwarning("Sin selección", "Selecciona una mascota de la tabla.")
            return
        try:
            precio = float(self.inv_precio.get() or 0)
            stock  = int(self.inv_stock.get() or 0)
            m = self.gestor.actualizar_mascota(self._inv_sel_id, precio, stock)
            self._cargar_inventario()
            messagebox.showinfo("✅ Actualizado",
                f"'{m.nombre}' — Precio: ${m.precio:.2f} | Stock: {m.stock}")
        except ValueError as e:
            messagebox.showerror("Error", str(e))

    def _eliminar_mascota(self):
        if not hasattr(self, "_inv_sel_id") or not self._inv_sel_id:
            messagebox.showwarning("Sin selección", "Selecciona una mascota de la tabla.")
            return
        m = self.gestor.buscar_mascota(self._inv_sel_id)
        if not m:
            messagebox.showerror("Error", "Mascota no encontrada.")
            return
        if messagebox.askyesno("Confirmar eliminación",
                               f"¿Eliminar '{m.nombre}' (ID {m.id})?"):
            try:
                msg = self.gestor.eliminar_mascota(self._inv_sel_id)
                self._cargar_inventario()
                self._limpiar_inv()
                messagebox.showinfo("✅ Eliminado", msg)
            except ValueError as e:
                messagebox.showerror("Error", str(e))

    def _vender_rapido(self):
        if not hasattr(self, "_inv_sel_id") or not self._inv_sel_id:
            messagebox.showwarning("Sin selección", "Selecciona una mascota para vender.")
            return
        ventana = tk.Toplevel(self)
        ventana.title("🛒 Registrar Venta")
        ventana.configure(bg=C["card"])
        ventana.geometry("320x200")
        ventana.grab_set()

        m = self.gestor.buscar_mascota(self._inv_sel_id)
        tk.Label(ventana, text=f"Vender: {m.nombre}", bg=C["card"],
                 fg=C["text"], font=FONT_SUB).pack(pady=(16,4), padx=16)
        tk.Label(ventana, text=f"Precio unitario: ${m.precio:.2f} | Stock: {m.stock}",
                 bg=C["card"], fg=C["muted"], font=FONT_BODY).pack(padx=16)

        frame = tk.Frame(ventana, bg=C["card"])
        frame.pack(pady=12, padx=20, fill="x")
        tk.Label(frame, text="Cantidad:", bg=C["card"], fg=C["muted"],
                 font=FONT_SMALL).grid(row=0, column=0, sticky="w")
        cant_var = tk.StringVar(value="1")
        tk.Entry(frame, textvariable=cant_var, width=8,
                 bg=C["panel"], fg=C["text"], relief="flat",
                 font=FONT_BODY, bd=4).grid(row=0, column=1, padx=8)

        def confirmar():
            try:
                venta = self.gestor.vender_mascota(self._inv_sel_id, int(cant_var.get()))
                ventana.destroy()
                self._cargar_inventario()
                self._cargar_historial()
                messagebox.showinfo("✅ Venta registrada",
                    f"Venta #{venta.id}: {venta.nombre} x{venta.cantidad}\n"
                    f"Total: ${venta.precio * venta.cantidad:.2f}")
            except ValueError as e:
                messagebox.showerror("Error", str(e), parent=ventana)

        styled_btn(ventana, "✅ Confirmar venta", confirmar, C["accent"]).pack(pady=4)

    def _buscar_mascota(self):
        texto = self.inv_buscar.get().strip()
        if not texto:
            self._cargar_inventario()
            return
        resultados = self.gestor.buscar_por_nombre(texto)
        self._cargar_inventario(resultados)
        if not resultados:
            messagebox.showinfo("Búsqueda", f"No se encontraron mascotas con '{texto}'.")

    # ══════════════════════════════════════════════════════════
    #  TAB 2: VENTAS
    # ══════════════════════════════════════════════════════════

    def _tab_ventas(self):
        tab = tk.Frame(self.nb, bg=C["bg"])
        self.nb.add(tab, text="🛒  Ventas")

        left = tk.Frame(tab, bg=C["card"], width=300)
        left.pack(side="left", fill="y", padx=(0,8))
        left.pack_propagate(False)

        tk.Label(left, text="Registrar Venta", bg=C["card"],
                 fg=C["text"], font=FONT_SUB).pack(pady=(16,6), padx=16, anchor="w")
        tk.Frame(left, bg=C["accent3"], height=2).pack(fill="x", padx=16, pady=(0,10))

        form = tk.Frame(left, bg=C["card"])
        form.pack(fill="x", padx=14)

        self.vta_id      = label_entry(form, "ID Mascota *", 0, default="")
        self.vta_cant    = label_entry(form, "Cantidad *",   1, default="1")

        btn_frame = tk.Frame(left, bg=C["card"])
        btn_frame.pack(padx=14, pady=10, fill="x")
        styled_btn(btn_frame, "🛒 Registrar Venta", self._registrar_venta, C["accent3"]).pack(fill="x", pady=2)
        styled_btn(btn_frame, "🔄 Actualizar lista", self._cargar_historial, C["panel"]).pack(fill="x", pady=2)

        # Info de mascota seleccionada
        self.vta_info = tk.Label(left, text="", bg=C["card"], fg=C["accent"],
                                  font=FONT_SMALL, wraplength=260, justify="left")
        self.vta_info.pack(padx=14, pady=4)
        self.vta_id.trace_add("write", self._preview_mascota)

        # Resumen
        self.vta_resumen = tk.Label(left, text="", bg=C["card"], fg=C["muted"],
                                     font=FONT_SMALL, wraplength=260, justify="left")
        self.vta_resumen.pack(padx=14, pady=4)

        right = tk.Frame(tab, bg=C["bg"])
        right.pack(side="left", fill="both", expand=True)

        tk.Label(right, text="Historial de Ventas", bg=C["bg"],
                 fg=C["text"], font=FONT_SUB).pack(anchor="w", padx=4, pady=(12,4))

        cols = ("ID", "ID Mascota", "Nombre", "Especie", "Cantidad", "Precio Unit.", "Total", "Fecha")
        tree_frame = tk.Frame(right, bg=C["bg"])
        tree_frame.pack(fill="both", expand=True, padx=4)

        self.vta_tree, sb = make_treeview(tree_frame, cols, heights=18)
        widths = [40, 80, 120, 90, 70, 90, 80, 150]
        for col, w in zip(cols, widths):
            self.vta_tree.heading(col, text=col)
            self.vta_tree.column(col, width=w, anchor="center")
        self.vta_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        self._cargar_historial()

    def _preview_mascota(self, *args):
        try:
            mid = int(self.vta_id.get())
            m = self.gestor.buscar_mascota(mid)
            if m:
                self.vta_info.config(
                    text=f"✅ {m.nombre} ({m.especie})\nPrecio: ${m.precio:.2f} | Stock: {m.stock}"
                )
            else:
                self.vta_info.config(text="❌ ID no encontrado")
        except:
            self.vta_info.config(text="")

    def _registrar_venta(self):
        try:
            mid  = int(self.vta_id.get())
            cant = int(self.vta_cant.get() or 1)
            venta = self.gestor.vender_mascota(mid, cant)
            self._cargar_historial()
            self._cargar_inventario()
            self.vta_resumen.config(
                text=f"✅ Venta #{venta.id} registrada\n"
                     f"{venta.nombre} x{venta.cantidad}\nTotal: ${venta.precio*venta.cantidad:.2f}"
            )
            messagebox.showinfo("✅ Venta exitosa",
                f"Venta registrada:\n{venta.nombre} x{venta.cantidad}\n"
                f"Total: ${venta.precio * venta.cantidad:.2f}")
        except ValueError as e:
            messagebox.showerror("Error", str(e))

    def _cargar_historial(self):
        self.vta_tree.delete(*self.vta_tree.get_children())
        for v in self.gestor.historial_ventas():
            self.vta_tree.insert("", "end", values=(
                v.id, v.mascota_id, v.nombre, v.especie,
                v.cantidad, f"${v.precio:.2f}",
                f"${v.precio * v.cantidad:.2f}", v.fecha
            ))

    # ══════════════════════════════════════════════════════════
    #  TAB 3: BAÑOS
    # ══════════════════════════════════════════════════════════

    def _tab_banos(self):
        tab = tk.Frame(self.nb, bg=C["bg"])
        self.nb.add(tab, text="🛁  Servicio de Baño")

        left = tk.Frame(tab, bg=C["card"], width=320)
        left.pack(side="left", fill="y", padx=(0,8))
        left.pack_propagate(False)

        tk.Label(left, text="Registrar Baño", bg=C["card"],
                 fg=C["text"], font=FONT_SUB).pack(pady=(16,6), padx=16, anchor="w")
        tk.Frame(left, bg=C["info"], height=2).pack(fill="x", padx=16, pady=(0,10))

        form = tk.Frame(left, bg=C["card"])
        form.pack(fill="x", padx=14)

        self.bano_nombre  = label_entry(form, "Nombre mascota *", 0)
        self.bano_especie = label_entry(form, "Especie *",         1)
        self.bano_precio  = label_entry(form, "Precio baño ($) *", 2, default="15")

        tk.Label(form, text="Observaciones:", bg=C["card"], fg=C["muted"],
                 font=FONT_SMALL).grid(row=3, column=0, sticky="nw", padx=6, pady=4)
        self.bano_obs = tk.Text(form, width=20, height=4,
                                bg=C["panel"], fg=C["text"], relief="flat",
                                font=FONT_BODY, bd=4, insertbackground=C["accent"])
        self.bano_obs.grid(row=3, column=1, padx=6, pady=4, sticky="ew")

        btn_frame = tk.Frame(left, bg=C["card"])
        btn_frame.pack(padx=14, pady=10, fill="x")
        styled_btn(btn_frame, "🛁 Registrar Baño", self._registrar_bano, C["info"]).pack(fill="x", pady=2)
        styled_btn(btn_frame, "🔄 Actualizar lista", self._cargar_banos, C["panel"]).pack(fill="x", pady=2)
        styled_btn(btn_frame, "🧹 Limpiar", self._limpiar_bano, C["muted"]).pack(fill="x", pady=2)

        # Precios rápidos
        tk.Label(left, text="Precios sugeridos:", bg=C["card"],
                 fg=C["muted"], font=FONT_SMALL).pack(padx=14, anchor="w", pady=(8,2))
        precios_frame = tk.Frame(left, bg=C["card"])
        precios_frame.pack(padx=14, fill="x")
        for label, precio in [("Perro pequeño $10", 10), ("Perro grande $20", 20),
                               ("Gato $15", 15), ("Conejo $12", 12)]:
            tk.Button(precios_frame, text=label,
                      command=lambda p=precio: self.bano_precio.set(str(p)),
                      bg=C["border"], fg=C["text"], relief="flat",
                      font=("Segoe UI", 8), cursor="hand2",
                      padx=4, pady=2).pack(side="left", padx=2, pady=2)

        right = tk.Frame(tab, bg=C["bg"])
        right.pack(side="left", fill="both", expand=True)

        tk.Label(right, text="Historial de Baños", bg=C["bg"],
                 fg=C["text"], font=FONT_SUB).pack(anchor="w", padx=4, pady=(12,4))

        cols = ("ID", "Mascota", "Especie", "Precio", "Observación", "Fecha")
        tree_frame = tk.Frame(right, bg=C["bg"])
        tree_frame.pack(fill="both", expand=True, padx=4)

        self.bano_tree, sb = make_treeview(tree_frame, cols, heights=18)
        widths = [40, 130, 100, 80, 200, 160]
        for col, w in zip(cols, widths):
            self.bano_tree.heading(col, text=col)
            self.bano_tree.column(col, width=w, anchor="center")
        self.bano_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        self._cargar_banos()

    def _registrar_bano(self):
        obs = self.bano_obs.get("1.0", "end").strip()
        try:
            b = self.gestor.banar_mascota(
                mascota_nombre = self.bano_nombre.get(),
                especie        = self.bano_especie.get(),
                precio         = float(self.bano_precio.get() or 0),
                observacion    = obs
            )
            self._cargar_banos()
            self._limpiar_bano()
            messagebox.showinfo("✅ Baño registrado",
                f"Servicio de baño para '{b.mascota_nombre}' registrado.\n"
                f"Precio: ${b.precio_bano:.2f}")
        except ValueError as e:
            messagebox.showerror("Error de validación", str(e))

    def _limpiar_bano(self):
        self.bano_nombre.set("")
        self.bano_especie.set("")
        self.bano_precio.set("15")
        self.bano_obs.delete("1.0", "end")

    def _cargar_banos(self):
        self.bano_tree.delete(*self.bano_tree.get_children())
        for b in self.gestor.historial_banos():
            self.bano_tree.insert("", "end", values=(
                b.id, b.mascota_nombre, b.especie,
                f"${b.precio_bano:.2f}",
                b.observacion or "—", b.fecha
            ))

    # ══════════════════════════════════════════════════════════
    #  TAB 4: HISTORIAL / RESUMEN
    # ══════════════════════════════════════════════════════════

    def _tab_historial(self):
        tab = tk.Frame(self.nb, bg=C["bg"])
        self.nb.add(tab, text="📊  Resumen")

        # Tarjetas de resumen en la parte superior
        cards_frame = tk.Frame(tab, bg=C["bg"])
        cards_frame.pack(fill="x", padx=16, pady=16)

        self.card_mascotas  = self._stat_card(cards_frame, "🐾 Mascotas", "0", C["accent"])
        self.card_ventas    = self._stat_card(cards_frame, "🛒 Ventas",   "0", C["accent3"])
        self.card_banos     = self._stat_card(cards_frame, "🛁 Baños",    "0", C["info"])
        self.card_ingresos  = self._stat_card(cards_frame, "💰 Ingresos", "$0.00", C["accent2"])

        styled_btn(cards_frame, "🔄 Actualizar", self._actualizar_resumen,
                   C["panel"], width=12).pack(side="right", padx=8)

        # Tabla combinada reciente
        bottom = tk.Frame(tab, bg=C["bg"])
        bottom.pack(fill="both", expand=True, padx=16)

        left2 = tk.Frame(bottom, bg=C["bg"])
        left2.pack(side="left", fill="both", expand=True, padx=(0,8))
        tk.Label(left2, text="Últimas Ventas", bg=C["bg"], fg=C["text"], font=FONT_SUB).pack(anchor="w", pady=(0,4))
        cols_v = ("Mascota", "Cant.", "Total", "Fecha")
        self.res_vta_tree, sb1 = make_treeview(left2, cols_v, heights=10)
        for col, w in zip(cols_v, [140, 60, 80, 160]):
            self.res_vta_tree.heading(col, text=col)
            self.res_vta_tree.column(col, width=w, anchor="center")
        self.res_vta_tree.pack(side="left", fill="both", expand=True)
        sb1.pack(side="right", fill="y")

        right2 = tk.Frame(bottom, bg=C["bg"])
        right2.pack(side="left", fill="both", expand=True)
        tk.Label(right2, text="Últimos Baños", bg=C["bg"], fg=C["text"], font=FONT_SUB).pack(anchor="w", pady=(0,4))
        cols_b = ("Mascota", "Especie", "Precio", "Fecha")
        self.res_bano_tree, sb2 = make_treeview(right2, cols_b, heights=10)
        for col, w in zip(cols_b, [130, 90, 70, 160]):
            self.res_bano_tree.heading(col, text=col)
            self.res_bano_tree.column(col, width=w, anchor="center")
        self.res_bano_tree.pack(side="left", fill="both", expand=True)
        sb2.pack(side="right", fill="y")

        self._actualizar_resumen()

    def _stat_card(self, parent, titulo, valor, color):
        card = tk.Frame(parent, bg=C["card"], bd=0, relief="flat")
        card.pack(side="left", padx=6, pady=4, fill="y")
        tk.Frame(card, bg=color, height=4).pack(fill="x")
        tk.Label(card, text=titulo, bg=C["card"], fg=C["muted"],
                 font=FONT_SMALL).pack(padx=16, pady=(8,0))
        lbl = tk.Label(card, text=valor, bg=C["card"], fg=color,
                       font=("Segoe UI", 22, "bold"))
        lbl.pack(padx=16, pady=(2,12))
        return lbl

    def _actualizar_resumen(self):
        mascotas = self.gestor.mostrar_mascotas()
        ventas   = self.gestor.historial_ventas()
        banos    = self.gestor.historial_banos()

        total_ingresos = sum(v.precio * v.cantidad for v in ventas) + \
                         sum(b.precio_bano for b in banos)

        self.card_mascotas.config(text=str(len(mascotas)))
        self.card_ventas.config(text=str(len(ventas)))
        self.card_banos.config(text=str(len(banos)))
        self.card_ingresos.config(text=f"${total_ingresos:.2f}")

        self.res_vta_tree.delete(*self.res_vta_tree.get_children())
        for v in ventas[:15]:
            self.res_vta_tree.insert("", "end", values=(
                v.nombre, v.cantidad,
                f"${v.precio * v.cantidad:.2f}", v.fecha
            ))

        self.res_bano_tree.delete(*self.res_bano_tree.get_children())
        for b in banos[:15]:
            self.res_bano_tree.insert("", "end", values=(
                b.mascota_nombre, b.especie,
                f"${b.precio_bano:.2f}", b.fecha
            ))

    # ── Cierre ─────────────────────────────────────────────────

    def _on_close(self):
        self.db.cerrar()
        self.destroy()


# ═══════════════════════════════════════════════════════════════
#  PUNTO DE ENTRADA
# ═══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app = AppTienda()
    app.mainloop()