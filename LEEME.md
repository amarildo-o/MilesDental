# MilesDental

Software de gestión para clínicas dentales pequeñas que funciona **sin internet**: los datos quedan en una computadora de la clínica y las demás entran desde el navegador por la red local.

**Módulos:** pacientes · agenda semanal y diaria por doctor · ficha clínica con odontograma interactivo · notas de evolución · presupuestos (planes de tratamiento) · pagos y recibos · caja diaria y gastos · inventario de insumos · reportes y exportación a Excel (CSV) · usuarios con roles · respaldos automáticos.

---

## 1. Instalación (en la computadora que hará de servidor)

Elige la computadora que pase más tiempo encendida (por ejemplo, la de recepción).

1. Instala **Python 3.10 o más reciente** desde <https://www.python.org/downloads/>.
   En el instalador marca la casilla **"Add python.exe to PATH"**.
2. Descomprime la carpeta `milesdental` en un lugar fijo, por ejemplo `C:\MilesDental`.
3. Haz doble clic en **`instalar.bat`**. Necesita internet **solo esta vez**, para descargar dos librerías.
   También intenta abrir el puerto 5000 en el Firewall de Windows (ver sección 6 si no puede).
4. Haz doble clic en **`iniciar.bat`**. Se abre una ventana negra y el navegador.
   La primera vez te pedirá crear la cuenta de **administrador**.

> La ventana negra **es el servidor**: mientras esté abierta, el programa funciona. Puedes minimizarla, pero no cerrarla.

### Que arranque solo al encender la computadora
Presiona `Win + R`, escribe `shell:startup` y Enter. En la carpeta que se abre, crea un **acceso directo** a `iniciar.bat`.

## 2. Usarlo desde las otras computadoras

Al arrancar, la ventana negra muestra algo como:

```
Desde otras computadoras: http://192.168.1.50:5000
```

En las demás computadoras de la clínica, abre Chrome o Edge y entra a esa dirección. Guárdala en favoritos.
No hay que instalar nada en ellas.

**Recomendado:** pide a quien administra tu red (o configura en el router) una **IP fija** para el servidor, para que la dirección no cambie.

## 3. Primeros pasos

1. **Configuración → Clínica y agenda:** nombre, dirección, teléfono, NIT y horario. Esto sale en recibos y presupuestos.
2. **Configuración → Usuarios:** crea a cada doctor (con su color para la agenda) y al personal de recepción.
3. **Configuración → Tratamientos y precios:** ajusta los precios de ejemplo a los de tu clínica.
4. Registra pacientes y empieza a agendar.

### Roles
| Rol | Puede |
|---|---|
| Administrador | Todo: reportes financieros, usuarios, respaldos, anular pagos |
| Doctor(a) | Agenda, pacientes, ficha clínica, odontograma, presupuestos, catálogo de tratamientos |
| Recepción | Agenda, datos de pacientes, presupuestos, pagos, caja, inventario (no edita la ficha clínica) |

### Cómo fluye el dinero
1. En la ficha del paciente → **Presupuestos → Nuevo**. Agrega los tratamientos.
2. Cuando el paciente acepta → **Aprobar**. A partir de ahí el monto cuenta como **saldo pendiente**.
3. Cada abono se registra en **Registrar pago** (puedes imprimir el recibo).
4. Al realizar cada tratamiento, márcalo con ✓. Cuando todos están hechos, el presupuesto pasa a **Completado**.

### Odontograma
Elige un estado arriba (caries, obturado, sellante, fractura) y haz clic en la cara del diente. Para estados del diente completo (ausente, corona, endodoncia, implante, extracción indicada), elige el estado y haz clic en el diente o en su número. Si haces clic de nuevo con el mismo estado, se quita. Se guarda solo.
Las caras siguen la notación FDI: O = oclusal, V = vestibular, L = lingual/palatino, M = mesial, D = distal.

## 4. Respaldos (¡importante!)

- Cada día, al arrancar, el programa copia la base de datos a `datos\respaldos\` y conserva las últimas 30 copias.
- En **Configuración → Respaldos** puedes crear uno al momento y descargarlo.
- **Una vez por semana, copia un respaldo a una USB o disco externo.** Si el disco de la computadora falla, es la única copia que tendrás.

### Restaurar un respaldo
1. Cierra la ventana negra (detiene el servidor).
2. En la carpeta `datos\`, renombra `dentalocal.db` a `dentalocal_viejo.db` y borra `dentalocal.db-wal` y `dentalocal.db-shm` si existen.
3. Copia el respaldo que quieras a `datos\` y renómbralo como `dentalocal.db`.
4. Vuelve a abrir `iniciar.bat`.

### Mover el programa a otra computadora
Copia toda la carpeta `milesdental` (incluida `datos\`) con el servidor detenido. En la computadora nueva, ejecuta `instalar.bat` y luego `iniciar.bat`.

## 5. Probar con datos de ejemplo

Para ver el programa con pacientes, citas y pagos ficticios **sin tocar tus datos reales**, abre `demo.bat` (Windows) o `./demo.sh` (Linux). Usa su propia carpeta (`datos_demo`) y el puerto 5001, en `http://localhost:5001`.
Para borrar la demo y empezar de nuevo: `demo.bat --reiniciar` o `./demo.sh --reiniciar`.

Usuarios de ejemplo: `admin / admin123`, `carlos / carlos123`, `marta / marta123`.

## 5b. Usarlo en Linux

Funciona igual que en Windows. En Ubuntu/Debian, la primera vez:

```
sudo apt install python3 python3-venv
cd milesdental
./instalar.sh
./demo.sh          # para explorar con datos de ejemplo
./iniciar.sh       # para usarlo con datos reales
```

Para que otras computadoras entren y tengas firewall activo (ufw): `sudo ufw allow 5000/tcp`.
Los datos son portables: la carpeta `datos/` creada en Linux sirve tal cual en Windows y viceversa.

## 6. Problemas comunes

**Las otras computadoras no entran.**
- Comprueba que estén en la misma red (mismo Wi-Fi o mismo router).
- El Firewall de Windows puede estar bloqueando el puerto. Abre PowerShell **como administrador** y ejecuta:
  `netsh advfirewall firewall add rule name="MilesDental" dir=in action=allow protocol=TCP localport=5000 profile=private,domain`
- Marca la red de la clínica como **Privada** (Configuración de Windows → Red e Internet → propiedades de la red).

**"El puerto ya está en uso".** Ya hay otra ventana de MilesDental abierta, o usa otro puerto: `iniciar.bat --puerto 5050`.

**Olvidé la contraseña.** Otro administrador puede cambiarla en Configuración → Usuarios. Si eres el único administrador, en una terminal dentro de la carpeta:
```
.venv\Scripts\python.exe -c "import sqlite3; from werkzeug.security import generate_password_hash as h; c=sqlite3.connect('datos/dentalocal.db'); c.execute('UPDATE usuarios SET password_hash=? WHERE usuario=?', (h('nueva123'), 'TU_USUARIO')); c.commit()"
```

**Solo lo quiero usar en una computadora.** Ejecuta `iniciar.bat --solo-este-equipo`.

---

## Limitar quién puede abrir el programa (lista de IP)

En **Configuración → Acceso** (solo administradores) escribe las IP de los equipos autorizados, una por línea, o un rango como `192.168.0.0/28`.

- Si la lista está **vacía**, cualquier equipo de la red puede intentar entrar.
- Si tiene entradas, los demás equipos ven «acceso denegado» aunque conozcan la dirección.
- El propio servidor siempre puede entrar con `localhost`.
- El programa no permite guardar una lista que excluya tu IP actual, para evitar bloquearte.

Usa IP fijas (reserva DHCP en el router) para que la lista siga funcionando.

**Si te bloqueaste** (por ejemplo, cambió la IP de tu equipo), entra desde el servidor y ejecuta, dentro de la carpeta `milesdental`:

```bash
.venv/bin/python -c "import sqlite3; c=sqlite3.connect('datos/dentalocal.db'); c.execute(\"UPDATE config SET valor='' WHERE clave='ips_permitidas'\"); c.commit()"
```

## Para desarrolladores

**Tecnología:** Python, Flask, SQLite (modo WAL) y Waitress como servidor. HTML con Jinja, CSS y JavaScript sin frameworks ni CDNs, para que funcione sin internet.

```
milesdental/
├── iniciar.py            # arranca el servidor en la red local
├── instalar.sh, iniciar.sh, demo.sh   # Linux (los .bat son para Windows)
├── cargar_demo.py        # datos de ejemplo
├── dentalocal/
│   ├── __init__.py       # create_app, CSRF, login obligatorio, filtros de plantilla
│   ├── db.py             # conexión, esquema, respaldos
│   ├── schema.sql        # tablas
│   ├── servicios.py      # cálculo de saldos y totales
│   ├── views/            # un blueprint por módulo
│   ├── templates/
│   └── static/           # css/app.css, js/app.js, js/odontograma.js
└── tests/test_app.py     # pruebas de punta a punta
```

Desarrollo en tu máquina:

```
python -m venv .venv
.venv\Scripts\activate          (en Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt pytest
python -m pytest -q
flask --app dentalocal run --debug
```

Variables: `DENTALOCAL_DATOS` cambia la carpeta de datos (por defecto `./datos`).

**Ideas para seguir:** subir radiografías y fotos por paciente, recordatorios por WhatsApp (requiere internet), consentimientos informados con firma, facturación electrónica FEL, empaquetar como .exe con PyInstaller, o HTTPS en la red local.

**Privacidad:** son datos de salud. Usa contraseñas propias para cada persona, no compartas usuarios, y protege la computadora servidor con contraseña de Windows y cifrado de disco (BitLocker) si es posible.

## Exportar la agenda al calendario del doctor

En **Agenda**, pulsa **Exportar a calendario (.ics)**. Se descarga un archivo `agenda_<doctor>.ics` con las citas desde 30 días atrás hasta 365 días adelante (los doctores solo pueden exportar su propia agenda).

Para importarlo:

- **Google Calendar:** en la computadora, Configuración → Importar y exportar → selecciona el archivo y el calendario destino.
- **Outlook:** Archivo → Abrir y exportar → Importar/Exportar → Importar un archivo iCalendar (.ics).
- **Apple Calendar:** Archivo → Importar → elige el archivo.

Las citas se importan con hora local y el nombre del paciente en el título. Si vuelves a importar el archivo después de cambiar citas, el calendario actualiza las existentes en lugar de duplicarlas. Las citas canceladas aparecen marcadas como «CANCELADA».

> Privacidad: el archivo incluye nombres de pacientes y motivos de consulta. Si lo subes a un calendario en la nube, esos datos quedan en el servicio del calendario; comparte solo con el doctor correspondiente.
