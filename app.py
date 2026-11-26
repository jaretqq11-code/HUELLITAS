
from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from functools import wraps

app = Flask(__name__)
app.secret_key = "huellitas_clave_2026"

ADMIN_PASSWORD = "huellitas123"
DATABASE = "database.db"


# CONEXION A LA BASE DE DATOS
def conectar():
    conexion = sqlite3.connect(DATABASE)
    conexion.row_factory = sqlite3.Row
    return conexion


# CREAR TABLAS Y MASCOTAS DE EJEMPLO
def crear_base_datos():
    conexion = conectar()

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS mascotas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            especie TEXT NOT NULL,
            edad TEXT NOT NULL,
            raza TEXT NOT NULL,
            descripcion TEXT NOT NULL,
            imagen TEXT NOT NULL,
            disponible INTEGER DEFAULT 1
        )
    """)

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS solicitudes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mascota_id INTEGER NOT NULL,
            nombre TEXT NOT NULL,
            correo TEXT NOT NULL,
            telefono TEXT NOT NULL,
            motivo TEXT NOT NULL
        )
    """)

    conexion.execute("""
        CREATE TABLE IF NOT EXISTS donaciones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            correo TEXT NOT NULL,
            animal TEXT NOT NULL,
            alimento TEXT NOT NULL,
            cantidad INTEGER NOT NULL,
            unidad TEXT NOT NULL
        )
    """)

    total = conexion.execute(
        "SELECT COUNT(*) FROM mascotas"
    ).fetchone()[0]

    if total == 0:
        ejemplos = [
            ("Max", "Perro", "4 meses", "Mestizo",
             "Es juguetón y cariñoso.",
             "https://placehold.co/400x300?text=Max", 1),

            ("Luna", "Gato", "3 meses", "Doméstica",
             "Es tranquila y muy cariñosa.",
             "https://placehold.co/400x300?text=Luna", 1),

            ("Rocky", "Perro", "1 año", "Labrador",
             "Es amigable y le encanta jugar.",
             "https://placehold.co/400x300?text=Rocky", 1),

            ("Mia", "Gato", "6 meses", "Doméstica",
             "Es dulce y juguetona.",
             "https://placehold.co/400x300?text=Mia", 1)
        ]

        conexion.executemany("""
            INSERT INTO mascotas
            (nombre, especie, edad, raza, descripcion, imagen, disponible)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, ejemplos)

    conexion.commit()
    conexion.close()


# PROTEGER ADMINISTRACION
def administrador_requerido(funcion):
    @wraps(funcion)
    def verificar(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("inicio"))
        return funcion(*args, **kwargs)
    return verificar


# PAGINA PRINCIPAL
@app.route("/")
def inicio():
    conexion = conectar()

    mascotas = conexion.execute("""
        SELECT * FROM mascotas WHERE disponible = 1
    """).fetchall()

    solicitudes = []
    donaciones = []

    if session.get("admin"):
        solicitudes = conexion.execute("""
            SELECT solicitudes.*, mascotas.nombre AS mascota
            FROM solicitudes
            JOIN mascotas ON solicitudes.mascota_id = mascotas.id
            ORDER BY solicitudes.id DESC
        """).fetchall()

        donaciones = conexion.execute("""
            SELECT * FROM donaciones ORDER BY id DESC
        """).fetchall()

    conexion.close()

    return render_template(
        "index.html",
        mascotas=mascotas,
        solicitudes=solicitudes,
        donaciones=donaciones,
        admin=session.get("admin", False)
    )


# SOLICITUD DE ADOPCION
@app.route("/solicitud/<int:mascota_id>", methods=["POST"])
def solicitud(mascota_id):
    nombre = request.form.get("nombre", "").strip()
    correo = request.form.get("correo", "").strip()
    telefono = request.form.get("telefono", "").strip()
    motivo = request.form.get("motivo", "").strip()

    if not all ([nombre, correo, telefono, motivo]):
        flash("Completa todos los campos.")
        return redirect(url_for("inicio"))

    conexion = conectar()

    mascota = conexion.execute("""
        SELECT id FROM mascotas
        WHERE id = ? AND disponible = 1
    """, (mascota_id,)).fetchone()

    if mascota is None:
        conexion.close()
        flash("Esta mascota ya no está disponible.")
        return redirect(url_for("inicio"))

    conexion.execute("""
        INSERT INTO solicitudes
        (mascota_id, nombre, correo, telefono, motivo)
        VALUES (?, ?, ?, ?, ?)
    """, (mascota_id, nombre, correo, telefono, motivo))

    conexion.commit()
    conexion.close()

    flash("¡Tu solicitud de adopción fue registrada!")
    return redirect(url_for("inicio"))


# REGISTRAR DONACIONES
@app.route("/donar", methods=["POST"])
def donar():
    nombre = request.form.get("nombre", "").strip()
    correo = request.form.get("correo", "").strip()
    animal = request.form.get("animal", "")
    alimento = request.form.get("alimento", "")
    cantidad = request.form.get("cantidad", type=int)
    unidad = request.form.get("unidad", "")

    if (not all([nombre, correo, animal, alimento, unidad])
            or cantidad is None or cantidad <= 0):
        flash("Verifica los datos de tu donación.")
        return redirect(url_for("inicio"))

    if animal not in ["Perros", "Gatos", "Ambos"]:
        flash("Selecciona una opción válida.")
        return redirect(url_for("inicio"))

    if alimento not in ["Croquetas", "Alimento húmedo", "Alimento especial"]:
        flash("Selecciona un alimento válido.")
        return redirect(url_for("inicio"))

    if unidad not in ["kg", "bolsas", "latas"]:
        flash("Selecciona una unidad válida.")
        return redirect(url_for("inicio"))

    conexion = conectar()

    conexion.execute("""
        INSERT INTO donaciones
        (nombre, correo, animal, alimento, cantidad, unidad)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (nombre, correo, animal, alimento, cantidad, unidad))

    conexion.commit()
    conexion.close()

    flash("¡Gracias por ayudar a nuestros animales!")
    return redirect(url_for("inicio"))


# INICIAR SESION
@app.route("/login", methods=["POST"])
def login():
    password = request.form.get("password", "")

    if password == ADMIN_PASSWORD:
        session["admin"] = True
        flash("Bienvenido al panel de administración.")
    else:
        flash("Contraseña incorrecta.")

    return redirect(url_for("inicio"))


# CERRAR SESION
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("inicio"))


# AGREGAR MASCOTAS
@app.route("/agregar", methods=["POST"])
@administrador_requerido
def agregar():
    campos = [
        request.form.get("nombre", "").strip(),
        request.form.get("especie", ""),
        request.form.get("edad", "").strip(),
        request.form.get("raza", "").strip(),
        request.form.get("descripcion", "").strip(),
        request.form.get("imagen", "").strip()
    ]

    if not all(campos):
        flash("Completa todos los datos de la mascota.")
        return redirect(url_for("inicio"))

    if campos[1] not in ["Perro", "Gato"]:
        flash("Selecciona una especie válida.")
        return redirect(url_for("inicio"))

    conexion = conectar()

    conexion.execute("""
        INSERT INTO mascotas
        (nombre, especie, edad, raza, descripcion, imagen)
        VALUES (?, ?, ?, ?, ?, ?)
    """, tuple(campos))

    conexion.commit()
    conexion.close()

    flash("Mascota agregada correctamente.")
    return redirect(url_for("inicio"))


# CAMBIAR DISPONIBILIDAD
@app.route("/disponibilidad/<int:id>", methods=["POST"])
@administrador_requerido
def disponibilidad(id):
    conexion = conectar()

    conexion.execute("""
        UPDATE mascotas
        SET disponible = 1 - disponible
        WHERE id = ?
    """, (id,))

    conexion.commit()
    conexion.close()

    return redirect(url_for("inicio"))


# ELIMINAR MASCOTA
@app.route("/eliminar/<int:id>", methods=["POST"])
@administrador_requerido
def eliminar(id):
    conexion = conectar()

    conexion.execute(
        "DELETE FROM solicitudes WHERE mascota_id = ?", (id,)
    )
    conexion.execute(
        "DELETE FROM mascotas WHERE id = ?", (id,)
    )

    conexion.commit()
    conexion.close()

    flash("Mascota eliminada.")
    return redirect(url_for("inicio"))


# EJECUTAR PROGRAMA
if __name__ == "__main__":
    crear_base_datos()
    app.run(debug=True)
