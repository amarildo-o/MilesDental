"""Inventario de insumos con movimientos de entrada/salida."""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from ..db import get_db
from .util import form_int, form_num, form_str, obtener_o_404, requerido, roles

bp = Blueprint("inventario", __name__, url_prefix="/inventario")

CATEGORIAS = ["Anestesia", "Resinas y restauración", "Endodoncia", "Desechables", "Bioseguridad",
              "Instrumental", "Ortodoncia", "Medicamentos", "Limpieza", "Otros"]


@bp.route("/")
def lista():
    db = get_db()
    q = request.args.get("q", "").strip()
    cat = request.args.get("categoria", "")
    sql = "SELECT * FROM inventario WHERE activo = 1"
    params = []
    if q:
        sql += " AND (nombre LIKE ? OR proveedor LIKE ?)"
        params += [f"%{q}%", f"%{q}%"]
    if cat:
        sql += " AND categoria = ?"
        params.append(cat)
    if request.args.get("bajo"):
        sql += " AND stock <= stock_minimo"
    items = db.execute(sql + " ORDER BY nombre", params).fetchall()
    valor = sum(i["stock"] * i["costo_unitario"] for i in items)
    return render_template("inventario/lista.html", items=items, q=q, cat=cat, CATEGORIAS=CATEGORIAS,
                           valor=valor)


@bp.route("/nuevo", methods=["GET", "POST"])
@bp.route("/<int:iid>/editar", methods=["GET", "POST"])
def form(iid=None):
    db = get_db()
    item = obtener_o_404(db, "SELECT * FROM inventario WHERE id = ?", (iid,)) if iid else None
    if request.method == "POST":
        nombre = form_str("nombre")
        datos = (nombre, form_str("categoria") or None, form_str("unidad", "unidad"),
                 form_num("stock_minimo"), form_num("costo_unitario"), form_str("proveedor") or None)
        if requerido(nombre=nombre):
            if item:
                db.execute("""UPDATE inventario SET nombre=?, categoria=?, unidad=?, stock_minimo=?,
                              costo_unitario=?, proveedor=? WHERE id=?""", (*datos, iid))
            else:
                stock_ini = form_num("stock")
                cur = db.execute("""INSERT INTO inventario (nombre, categoria, unidad, stock_minimo,
                                    costo_unitario, proveedor, stock) VALUES (?,?,?,?,?,?,?)""",
                                 (*datos, stock_ini))
                if stock_ini:
                    db.execute("""INSERT INTO inventario_movimientos (item_id, tipo, cantidad, notas, usuario_id)
                                  VALUES (?, 'entrada', ?, 'Stock inicial', ?)""",
                               (cur.lastrowid, stock_ini, g.user["id"]))
            db.commit()
            flash("Insumo guardado.", "ok")
            return redirect(url_for("inventario.lista"))
    return render_template("inventario/form.html", i=item, CATEGORIAS=CATEGORIAS)


@bp.route("/<int:iid>", methods=["GET", "POST"])
def detalle(iid):
    db = get_db()
    item = obtener_o_404(db, "SELECT * FROM inventario WHERE id = ?", (iid,))
    if request.method == "POST":
        tipo = form_str("tipo")
        cantidad = form_num("cantidad")
        if tipo not in ("entrada", "salida", "ajuste") or (cantidad <= 0 and tipo != "ajuste") or cantidad < 0:
            flash("Cantidad no válida.", "error")
        else:
            if tipo == "entrada":
                nuevo = item["stock"] + cantidad
            elif tipo == "salida":
                nuevo = item["stock"] - cantidad
            else:  # ajuste: la cantidad es el conteo físico real
                nuevo = cantidad
            if nuevo < 0:
                flash(f"No hay suficiente stock (disponible: {item['stock']:g}).", "error")
            else:
                mov = cantidad if tipo != "ajuste" else nuevo - item["stock"]
                db.execute("UPDATE inventario SET stock = ? WHERE id = ?", (nuevo, iid))
                db.execute("""INSERT INTO inventario_movimientos (item_id, tipo, cantidad, notas, usuario_id)
                              VALUES (?,?,?,?,?)""", (iid, tipo, mov, form_str("notas") or None, g.user["id"]))
                db.commit()
                flash("Movimiento registrado.", "ok")
        return redirect(url_for("inventario.detalle", iid=iid))
    movs = db.execute("""SELECT m.*, u.nombre AS usuario FROM inventario_movimientos m
                         LEFT JOIN usuarios u ON u.id = m.usuario_id
                         WHERE m.item_id = ? ORDER BY m.fecha DESC, m.id DESC LIMIT 200""", (iid,)).fetchall()
    return render_template("inventario/detalle.html", i=item, movs=movs)


@bp.route("/<int:iid>/archivar", methods=["POST"])
@roles()
def archivar(iid):
    db = get_db()
    db.execute("UPDATE inventario SET activo = 0 WHERE id = ?", (iid,))
    db.commit()
    flash("Insumo archivado.", "ok")
    return redirect(url_for("inventario.lista"))
