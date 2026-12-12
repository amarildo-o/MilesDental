"""Pruebas de punta a punta de MilesDental.  Ejecutar:  python -m pytest -q"""
import re
from datetime import date

import pytest

from dentalocal import create_app

HOY = date.today().isoformat()


@pytest.fixture
def app(tmp_path):
    return create_app({"TESTING": True, "DATA_DIR": str(tmp_path)})


@pytest.fixture
def client(app):
    return app.test_client()


def csrf(client, url="/login"):
    html = client.get(url).get_data(as_text=True)
    m = re.search(r'name="_csrf" value="([^"]+)"', html) or re.search(r'name="csrf-token" content="([^"]+)"', html)
    return m.group(1)


def post(client, url, data=None, desde=None, **kw):
    data = dict(data or {})
    data["_csrf"] = csrf(client, desde or "/login")
    return client.post(url, data=data, **kw)


def setup_admin(client):
    r = client.get("/")
    assert r.status_code == 302 and "/setup" in r.headers["Location"]
    tok = csrf(client, "/setup")
    r = client.post("/setup", data={"_csrf": tok, "nombre": "Dra. Ana", "usuario": "ana",
                                    "clave": "secreta1", "clave2": "secreta1", "clinica": "Sonrisas"})
    assert r.status_code == 302
    login(client, "ana", "secreta1")


def login(client, u, p):
    tok = csrf(client, "/login")
    r = client.post("/login", data={"_csrf": tok, "usuario": u, "clave": p})
    assert r.status_code == 302, r.get_data(as_text=True)


def crear_paciente(client, **extra):
    datos = {"nombres": "Juan", "apellidos": "Pérez López", "telefono": "5555-1234", "alergias": "Penicilina"}
    datos.update(extra)
    r = post(client, "/pacientes/nuevo", datos, desde="/pacientes/nuevo")
    assert r.status_code == 302
    return int(r.headers["Location"].rstrip("/").split("/")[-1])


def test_csrf_obligatorio(client):
    setup_admin(client)
    r = client.post("/pacientes/nuevo", data={"nombres": "X", "apellidos": "Y"})
    assert r.status_code == 400


def test_login_incorrecto(client):
    setup_admin(client)
    client.post("/logout", data={"_csrf": csrf(client, "/")})
    tok = csrf(client, "/login")
    r = client.post("/login", data={"_csrf": tok, "usuario": "ana", "clave": "mala"})
    assert "incorrectos" in r.get_data(as_text=True)


def test_flujo_completo(client):
    setup_admin(client)
    assert "Sonrisas" in client.get("/").get_data(as_text=True)

    # doctor
    r = post(client, "/admin/usuarios/nuevo", {"nombre": "Dr. Carlos", "usuario": "carlos", "rol": "doctor",
                                               "clave": "doctor1", "color": "#3366cc"}, desde="/admin/usuarios/nuevo")
    assert r.status_code == 302

    pid = crear_paciente(client)
    html = client.get(f"/pacientes/{pid}").get_data(as_text=True)
    assert "Juan Pérez López" in html and "Penicilina" in html
    assert client.get("/pacientes/buscar.json?q=pere").get_json()[0]["id"] == pid

    # cita y detección de choque
    r = post(client, "/agenda/cita/nueva", {"paciente_id": pid, "doctor_id": 1, "fecha": HOY, "hora": "10:00",
                                            "duracion": 60, "motivo": "Limpieza"}, desde="/agenda/cita/nueva")
    assert r.status_code == 302
    r = post(client, "/agenda/cita/nueva", {"paciente_id": pid, "doctor_id": 1, "fecha": HOY, "hora": "10:30",
                                            "duracion": 30}, desde="/agenda/cita/nueva")
    assert r.status_code == 200 and "se cruza" in r.get_data(as_text=True)
    for vista in ("semana", "dia"):
        html = client.get(f"/agenda/?vista={vista}&fecha={HOY}").get_data(as_text=True)
        assert "Limpieza" in html
    assert "Limpieza" in client.get("/").get_data(as_text=True)
    r = post(client, "/agenda/cita/1/estado", {"estado": "atendida"}, desde="/")
    assert r.status_code == 302

    # odontograma
    tok = csrf(client, f"/pacientes/{pid}?tab=odontograma")
    r = client.post(f"/clinica/{pid}/odontograma", json={"diente": 16, "cara": "O", "estado": "caries"},
                    headers={"X-CSRF-Token": tok})
    assert r.get_json()["odonto"] == [{"diente": 16, "cara": "O", "estado": "caries", "notas": None}]
    r = client.post(f"/clinica/{pid}/odontograma", json={"diente": 16, "cara": "O", "estado": "obturado"},
                    headers={"X-CSRF-Token": tok})
    assert r.get_json()["odonto"][0]["estado"] == "obturado"
    r = client.post(f"/clinica/{pid}/odontograma", json={"diente": 16, "cara": "", "estado": "ausente"},
                    headers={"X-CSRF-Token": tok})
    assert r.get_json()["odonto"] == [{"diente": 16, "cara": "", "estado": "ausente", "notas": None}]
    r = client.post(f"/clinica/{pid}/odontograma", json={"diente": 19, "cara": "O", "estado": "caries"},
                    headers={"X-CSRF-Token": tok})
    assert r.status_code == 400  # el diente 19 no existe
    r = client.post(f"/clinica/{pid}/odontograma", json={"diente": 55, "cara": "", "estado": "extraccion"},
                    headers={"X-CSRF-Token": tok})
    assert r.status_code == 200  # temporal

    # evolución
    r = post(client, f"/clinica/{pid}/evolucion", {"fecha": HOY, "diagnostico": "Caries en 26",
                                                    "tratamiento": "Resina 26 O"}, desde="/")
    assert r.status_code == 302
    assert "Caries en 26" in client.get(f"/pacientes/{pid}?tab=evolucion").get_data(as_text=True)
    html = client.get(f"/clinica/{pid}/imprimir").get_data(as_text=True)
    assert "Resina 26 O" in html and "FICHA CLÍNICA" in html

    # presupuesto: 2 resinas a Q500 con Q100 de descuento + limpieza Q300 = 1200
    r = post(client, f"/finanzas/paciente/{pid}/presupuesto/nuevo", desde="/")
    prid = int(r.headers["Location"].split("/")[-1])
    post(client, f"/finanzas/presupuesto/{prid}", {"accion": "agregar", "descripcion": "Resina", "diente": "26",
                                                   "cantidad": 2, "precio_unitario": 500, "descuento": 100}, desde="/")
    post(client, f"/finanzas/presupuesto/{prid}", {"accion": "agregar", "tratamiento_id": 2}, desde="/")  # limpieza 300
    html = client.get(f"/finanzas/presupuesto/{prid}").get_data(as_text=True)
    assert "Q 1,200.00" in html
    # borrador no cuenta como deuda
    assert "Q 0.00" in client.get(f"/pacientes/{pid}").get_data(as_text=True)
    post(client, f"/finanzas/presupuesto/{prid}", {"accion": "estado", "estado": "aprobado"}, desde="/")
    assert "Q 1,200.00" in client.get(f"/pacientes/{pid}").get_data(as_text=True)

    # pago parcial -> saldo 700
    r = post(client, f"/finanzas/paciente/{pid}/pago", {"monto": "500", "metodo": "efectivo", "fecha": HOY,
                                                         "presupuesto_id": prid}, desde="/")
    assert r.status_code == 302
    assert "Q 700.00" in client.get(f"/pacientes/{pid}").get_data(as_text=True)
    html = client.get("/finanzas/pago/1/recibo").get_data(as_text=True)
    assert "R-00001" in html and "Q 500.00" in html and "Q 700.00" in html
    assert "Q 500.00" in client.get(f"/finanzas/caja?fecha={HOY}").get_data(as_text=True)

    # pago inválido
    r = post(client, f"/finanzas/paciente/{pid}/pago", {"monto": "0", "metodo": "efectivo"}, desde="/")
    assert "mayor que cero" in r.get_data(as_text=True)

    # marcar todos realizados -> completado
    for item_id in (1, 2):
        post(client, f"/finanzas/presupuesto/{prid}", {"accion": "realizado", "item_id": item_id}, desde="/")
    assert "Completado" in client.get(f"/finanzas/presupuesto/{prid}").get_data(as_text=True)

    # no se puede borrar presupuesto con pagos
    r = post(client, f"/finanzas/presupuesto/{prid}/eliminar", desde="/", follow_redirects=True)
    assert "tiene pagos" in r.get_data(as_text=True)

    # anular pago -> saldo 1200
    post(client, "/finanzas/pago/1/anular", {"motivo": "error"}, desde="/")
    assert "Q 1,200.00" in client.get(f"/pacientes/{pid}").get_data(as_text=True)

    # gasto
    post(client, "/finanzas/gasto", {"fecha": HOY, "categoria": "Materiales", "monto": "150"}, desde="/")

    # inventario
    r = post(client, "/inventario/nuevo", {"nombre": "Anestesia lidocaína", "unidad": "cartucho", "stock": "10",
                                           "stock_minimo": "5", "costo_unitario": "8"}, desde="/")
    assert r.status_code == 302
    post(client, "/inventario/1", {"tipo": "salida", "cantidad": "6"}, desde="/")
    r = post(client, "/inventario/1", {"tipo": "salida", "cantidad": "99"}, desde="/", follow_redirects=True)
    assert "No hay suficiente stock" in r.get_data(as_text=True)
    assert "Anestesia lidocaína" in client.get("/").get_data(as_text=True)  # alerta de bajo stock
    post(client, "/inventario/1", {"tipo": "ajuste", "cantidad": "20"}, desde="/")
    assert "20 cartucho" in client.get("/inventario/1").get_data(as_text=True)

    # reportes
    html = client.get(f"/reportes/?desde={HOY[:8]}01&hasta={HOY}").get_data(as_text=True)
    assert "Q 150.00" in html and "Resina" in html and "Juan" in html
    r = client.get(f"/reportes/exportar/saldos.csv")
    assert r.status_code == 200 and "Pérez" in r.get_data(as_text=True)

    # respaldos
    r = post(client, "/admin/respaldos", desde="/")
    assert r.status_code == 302
    html = client.get("/admin/respaldos").get_data(as_text=True)
    nombre = re.search(r"(dentalocal_\d+_\d+_manual\.db)", html).group(1)
    assert client.get(f"/admin/respaldos/{nombre}").status_code == 200
    assert client.get("/admin/respaldos/..%2Fclave_secreta.txt").status_code == 404

    # todas las páginas principales cargan
    for url in ["/", "/pacientes/", "/agenda/", "/finanzas/caja", "/inventario/", "/reportes/",
                "/admin/usuarios", "/admin/clinica", "/admin/tratamientos", "/admin/respaldos",
                f"/pacientes/{pid}?tab=resumen", f"/pacientes/{pid}?tab=odontograma",
                f"/pacientes/{pid}?tab=presupuestos", f"/pacientes/{pid}?tab=pagos", f"/pacientes/{pid}?tab=citas",
                f"/finanzas/presupuesto/{prid}/imprimir", "/agenda/cita/1", "/inventario/nuevo", "/mi-clave"]:
        assert client.get(url).status_code == 200, url


def test_permisos_recepcion(client):
    setup_admin(client)
    post(client, "/admin/usuarios/nuevo", {"nombre": "Marta", "usuario": "marta", "rol": "recepcion",
                                           "clave": "recep12"}, desde="/")
    pid = crear_paciente(client)
    client.post("/logout", data={"_csrf": csrf(client, "/")})
    login(client, "marta", "recep12")
    assert client.get("/reportes/").status_code == 403
    assert client.get("/admin/usuarios").status_code == 403
    assert client.get("/finanzas/caja").status_code == 200
    tok = csrf(client, "/")
    r = client.post(f"/clinica/{pid}/odontograma", json={"diente": 11, "cara": "O", "estado": "caries"},
                    headers={"X-CSRF-Token": tok})
    assert r.status_code == 403


def test_asistente_tiene_permisos_de_recepcion(client):
    setup_admin(client)
    post(client, "/admin/usuarios/nuevo", {"nombre": "Laura", "usuario": "laura", "rol": "asistente",
                                           "clave": "asist12"}, desde="/")
    client.post("/logout", data={"_csrf": csrf(client, "/")})
    login(client, "laura", "asist12")
    assert client.get("/finanzas/caja").status_code == 200
    assert client.get("/reportes/").status_code == 403
    assert client.get("/admin/usuarios").status_code == 403



def test_solo_admin_elimina_usuarios(client):
    setup_admin(client)
    post(client, "/admin/usuarios/nuevo", {"nombre": "Doc", "usuario": "doc", "rol": "doctor",
                                           "clave": "doctor1"}, desde="/")
    client.post("/logout", data={"_csrf": csrf(client, "/")})
    login(client, "doc", "doctor1")
    r = post(client, "/admin/usuarios/2/eliminar", {}, desde="/")
    assert r.status_code == 403


def test_eliminar_usuario_sin_registros_y_con_registros(app, client):
    setup_admin(client)
    post(client, "/admin/usuarios/nuevo", {"nombre": "Temp", "usuario": "temp", "rol": "asistente",
                                           "clave": "temp123"}, desde="/")
    # sin registros: se elimina
    r = post(client, "/admin/usuarios/2/eliminar", {}, desde="/admin/usuarios/2")
    assert r.status_code == 302 and r.headers["Location"].endswith("/admin/usuarios")
    assert client.get("/admin/usuarios/2").status_code == 404
    # el admin no puede eliminarse a sí mismo
    r = post(client, "/admin/usuarios/1/eliminar", {}, desde="/admin/usuarios/1")
    assert client.get("/admin/usuarios/1").status_code == 200
    # con registros (gasto registrado por el usuario): no se elimina
    post(client, "/admin/usuarios/nuevo", {"nombre": "Otra", "usuario": "otra", "rol": "doctor",
                                           "clave": "otra123"}, desde="/")
    with app.app_context():
        from dentalocal.db import get_db
        db = get_db()
        db.execute("INSERT INTO gastos (fecha, categoria, descripcion, monto, usuario_id) VALUES (?,?,?,?,?)",
                   (HOY, "otros", "prueba", 10, 3))
        db.commit()
    r = post(client, "/admin/usuarios/3/eliminar", {}, desde="/admin/usuarios/3")
    assert r.status_code == 302
    assert client.get("/admin/usuarios/3").status_code == 200


def test_exportar_agenda_ics(client):
    setup_admin(client)
    post(client, "/admin/usuarios/nuevo", {"nombre": "Dra. Lucía", "usuario": "lucia", "rol": "doctor",
                                           "clave": "doctor1"}, desde="/")
    pid = crear_paciente(client)
    post(client, "/agenda/cita/nueva", {"paciente_id": pid, "doctor_id": 2, "fecha": HOY, "hora": "10:00",
                                        "duracion": 45, "motivo": "Limpieza, revisión; urgente",
                                        "estado": "programada"}, desde="/agenda/cita/nueva")
    r = client.get("/agenda/exportar.ics?doctor=2")
    assert r.status_code == 200
    assert r.mimetype == "text/calendar"
    assert r.headers["Content-Disposition"] == 'attachment; filename="agenda_dra._lucia.ics"'
    # desplegar líneas plegadas (RFC 5545) antes de revisar el contenido
    texto = r.get_data(as_text=True).replace("\r\n ", "")
    assert "BEGIN:VCALENDAR" in texto and texto.count("BEGIN:VEVENT") == 1
    assert f"DTSTART:{HOY.replace('-', '')}T100000" in texto
    assert f"DTEND:{HOY.replace('-', '')}T104500" in texto
    assert "UID:cita-1@milesdental" in texto
    assert "Motivo: Limpieza\\, revisión\\; urgente" in texto  # escapes RFC 5545
    assert "\r\n" in texto


def test_doctor_exporta_solo_su_agenda(client):
    setup_admin(client)
    post(client, "/admin/usuarios/nuevo", {"nombre": "Doc", "usuario": "doc", "rol": "doctor",
                                           "clave": "doctor1"}, desde="/")
    pid = crear_paciente(client)
    post(client, "/agenda/cita/nueva", {"paciente_id": pid, "doctor_id": 1, "fecha": HOY, "hora": "09:00",
                                        "duracion": 30, "estado": "programada"}, desde="/agenda/cita/nueva")
    client.post("/logout", data={"_csrf": csrf(client, "/")})
    login(client, "doc", "doctor1")
    texto = client.get("/agenda/exportar.ics?doctor=1").get_data(as_text=True)
    assert "BEGIN:VEVENT" not in texto  # la cita es del admin, no del doctor


def test_control_de_acceso_por_ip(app, client):
    setup_admin(client)
    anonimo = app.test_client()  # sin sesión: así /login no redirige
    # sin lista: cualquier equipo puede llegar a la pantalla de login
    assert anonimo.get("/login", environ_base={"REMOTE_ADDR": "192.168.0.77"}).status_code == 200
    # el administrador (desde localhost) define la lista
    post(client, "/admin/acceso", {"ips": "192.168.0.20\n192.168.0.0/28"}, desde="/admin/acceso")
    # equipo fuera de la lista: bloqueado aunque tenga la URL
    r = anonimo.get("/login", environ_base={"REMOTE_ADDR": "192.168.0.77"})
    assert r.status_code == 403
    # equipo de la lista: entra
    assert anonimo.get("/login", environ_base={"REMOTE_ADDR": "192.168.0.20"}).status_code == 200
    # rango CIDR
    assert anonimo.get("/login", environ_base={"REMOTE_ADDR": "192.168.0.5"}).status_code == 200
    # localhost siempre puede entrar (el propio servidor)
    assert anonimo.get("/login").status_code == 200


def test_acceso_rechaza_lista_que_excluye_al_administrador(client):
    setup_admin(client)
    # el administrador entra desde 192.168.0.9 y excluye su propia IP: debe rechazarse
    r = post(client, "/admin/acceso", {"ips": "192.168.0.20"}, desde="/admin/acceso",
             environ_base={"REMOTE_ADDR": "192.168.0.9"})
    assert "no incluye tu IP actual" in r.get_data(as_text=True)
    # y la lista no se guardó
    html = client.get("/admin/acceso").get_data(as_text=True)
    contenido = re.search(r"<textarea[^>]*>(.*?)</textarea>", html, re.S).group(1)
    assert "192.168.0.20" not in contenido


def test_acceso_rechaza_entradas_invalidas(client):
    setup_admin(client)
    r = post(client, "/admin/acceso", {"ips": "esto-no-es-ip"}, desde="/admin/acceso")
    assert "no son una IP o rango válido" in r.get_data(as_text=True)
