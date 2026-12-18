# proyectoappgym
# ("Backend Django para Gimnasio Miembros Hub – gestión miembros, planes, IA chat")

Para preparar pruebas locales sin usar la base configurada en `.env`, existe `gymhub.settings_piloto_local`: utiliza SQLite local, almacenamiento local, caché y correo en memoria, y no debe desplegarse. Consultar `docs/OPERACION.md` antes de usarlo; no certifica capacidad ni reproduce la infraestructura de producción.

En el código local, una membresía personalizada mensual puede configurarse con vencimiento fijo el día 10. Los pagos tardíos del período conservan esa fecha; la opción no modifica los ciclos existentes.

Las contraseñas temporales generadas al registrar o restablecer un cliente son aleatorias y exigen su cambio antes de usar la aplicación. Se muestran una sola vez en la respuesta administrativa; las claves antiguas deben restablecerse individualmente.

El rol `trainer` está en preparación: en el código local el administrador puede crear cuentas desde Ajustes y asignarlas desde el perfil de un cliente; el registro general sigue sin permitir su creación. El acceso por JWT permite consultar planes, editar borradores, registrar progreso de clientes asignados, registrar asistencia por QR sin excepciones y gestionar cobros individuales. Las demás funciones siguen bloqueadas. Antes del piloto se requieren pruebas integrales.

La vista local de entrenador permite crear borradores semanales, agregar días y ejercicios del catálogo con referencia visual, publicar, iniciar revisiones, compartir plantillas y consultar sesiones de clientes asignados. Las observaciones técnicas se agregan con autor y fecha sin modificar el resultado original de la sesión. Antes del piloto se requieren pruebas integrales.

La biblioteca local comparte las plantillas de entrenadores para que otros puedan aplicarlas a sus clientes asignados; solo su autor o el administrador puede editar la plantilla original.

## Documentación
- Guía de contribución: [`AGENTS.md`](/mnt/c/dev/proyectos/proyectoappgym/AGENTS.md)
- Runbook operativo principal: [`RUNBOOK.md`](/mnt/c/dev/proyectos/proyectoappgym/RUNBOOK.md)
- Índice de documentación técnica: [`docs/README.md`](/mnt/c/dev/proyectos/proyectoappgym/docs/README.md)
- Backend y uso operativo: [`gymhub/README.md`](/mnt/c/dev/proyectos/proyectoappgym/gymhub/README.md)
- Checklist de release: [`docs/RELEASE_CHECKLIST.md`](/mnt/c/dev/proyectos/proyectoappgym/docs/RELEASE_CHECKLIST.md)
- Supabase y Vercel: [`docs/SUPABASE_VERCEL.md`](/mnt/c/dev/proyectos/proyectoappgym/docs/SUPABASE_VERCEL.md)
- Avance deploy: [`docs/AVANCE_DEPLOY.md`](/mnt/c/dev/proyectos/proyectoappgym/docs/AVANCE_DEPLOY.md)
- Proyecto escrito ExpoTÉCNICA en LaTeX y APA 7: [`docs/gymhub_expotecnica/README.md`](/mnt/c/dev/proyectos/proyectoappgym/docs/gymhub_expotecnica/README.md)
- Roles, perfiles compartidos y selector de contexto: [`docs/ROLES_Y_CONTEXTOS.md`](/mnt/c/dev/proyectos/proyectoappgym/docs/ROLES_Y_CONTEXTOS.md)

## Deploy Actual
El retorno a Vercel se documenta en
[Retorno a Vercel y Supabase](docs/RETORNO_VERCEL_SUPABASE.md).
El frontend y la API públicos usan Vercel; los datos y las fotos privadas usan
Supabase. El QR se comparte mediante PostgreSQL y no requiere Redis.

- Frontend: `https://proyectoappgym-frontend.vercel.app`
- Backend API: `https://proyectoappgym-backend.vercel.app`
- API Docs: `https://www.pulsocr.me/api/docs/`
- Base de datos: Supabase PostgreSQL.

## Arranque rápido
### Instalar PULSO en el teléfono

El frontend incluye un manifiesto PWA y los íconos de PULSO. Tras publicar esta
versión, abre el dominio HTTPS habitual desde el teléfono. El nombre de instalación
es **Pulso**. En el acceso y las pantallas de la aplicación aparece **Instalar Pulso**
al abrir desde el navegador; ofrece instalación o instrucciones según el dispositivo.
En Android también puedes usar el menú de Chrome → **Instalar aplicación**;
en iPhone, Safari → **Compartir → Agregar a inicio**.

La aplicación instalada requiere internet. El service worker solo conserva una
página pública que explica cómo volver a conectarse; no almacena rutinas,
asistencias, pagos ni respuestas de autenticación. La instalación no requiere
cambios en Django. Consulta [la verificación PWA](docs/OPERACION.md#instalación-pwa)
para probar la compilación de producción y las actualizaciones.

### Iniciar el entorno

El carnet usa un QR fijo por cliente, almacenado en `credenciales_acceso_qr`.
Cada lectura valida la membresía y reutiliza la asistencia del día si ya existe.
Administración puede invalidar sus copias con **Regenerar QR** en la ficha del cliente.
Antes de usar esta versión, aplica la migración `attendance.0007` y actualiza el frontend.

1. Crea `.env` a partir de [`.env.example`](/mnt/c/dev/proyectos/proyectoappgym/.env.example).
   Para producción local puedes partir de [`.env.prod.example`](/mnt/c/dev/proyectos/proyectoappgym/.env.prod.example).
   Para staging real con HTTPS usa como base [`.env.staging.example`](/mnt/c/dev/proyectos/proyectoappgym/.env.staging.example).
2. Si trabajas en WSL con Docker Desktop, habilita la integración de la distro en `Settings > Resources > WSL Integration` y confirma que Docker Desktop esté iniciado con contenedores Linux.
3. Configura PostgreSQL en Supabase en `.env`. El proyecto ya no levanta PostgreSQL local.
   Para crear demos, define también `DEMO_TRAINER_PASSWORD` y `DEMO_MEMBER_PASSWORD` con valores privados.
4. Ejecuta `./gym-start` para levantar `frontend`, `backend`, `redis`, `celery` y `celerybeat`.

El panel administrativo prioriza clientes al día, cartera de pagos, clientes sin rutina y rutinas que vencen en 14 días. La asignación rápida publica plantillas para clientes elegibles y programa la siguiente rutina sin interrumpir la vigente.
   Para un arranque de producción local usa `./gym-start --prod`.
5. Usa `./gym-log` para seguir logs en tiempo real.
6. Ejecuta `./gym-connection-check` para verificar el despliegue público sin modificar datos.
   `./gym-smoke` conserva la validación del simulacro histórico solo para desarrollo local;
   no demuestra el flujo actual del piloto. `--write` crea datos de prueba.
7. Usa `./gym-stop` para detener los contenedores sin borrar volúmenes.
8. Usa `./gym-frontend-test` para correr Vitest del frontend dentro del contenedor dedicado `frontend-test`, sin depender de `frontend/node_modules` del host.
9. Usa `./gym-connection-check` para validar conexión pública de frontend, backend, base de datos, cache y rewrites de Vercel.

Para publicar todo el entorno con un único comando, primero revisa la simulación y
después ejecuta el despliegue real:

```bash
./deploy-supabase-vercel.sh --dry-run
./deploy-supabase-vercel.sh
```

El script aplica y audita las migraciones de Supabase, despliega el backend Vercel
y el frontend, y termina validando el dominio público contra la API de Vercel.
Usa `--help` para omitir etapas. Render no forma parte de esta publicación.

Solo en desarrollo local con `DEBUG=True` y `DEMO_HABILITADO=True`, para reconstruir
las demos numeradas sin tocar cuentas reales, ejecuta primero
`python manage.py restablecer_demo` y confirma después con
`python manage.py restablecer_demo --yes`. La limpieza y el reinicio del simulacro
se rechazan fuera de ese entorno; no forman parte del piloto público.

## Desarrollo local con recarga automatica en Windows

Si Docker Desktop no permite montar la carpeta WSL, ejecuta desde PowerShell en la
raiz del repositorio:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\gym-watch.ps1
```

El script levanta `backend` y `frontend` con Docker Compose y observa los archivos
cada segundo. Sincroniza los cambios de codigo con los contenedores para que Vite
actualice la vista en `http://localhost:3000/routines`; reinicia Django cuando
cambia el backend y reconstruye la imagen si cambian dependencias o Dockerfiles.
Manten la terminal abierta mientras trabajas y usa `Ctrl+C` para detener la
observacion. Los contenedores siguen encendidos.

## Entorno de feria

La demo usa Vercel para frontend y API, Supabase para PostgreSQL y Storage
privado, caché compartida en PostgreSQL e IA determinista. Los rewrites de
[`frontend/vercel.json`](frontend/vercel.json) apuntan a la API Vercel. Las fotos
admiten hasta 2 MB y se descargan mediante URLs firmadas S3 v4.

El mantenimiento diario usa Vercel Cron; no se necesitan Redis, Celery Worker,
Beat ni el keep-alive de Windows. [`render.yaml`](render.yaml) se conserva como
referencia del despliegue anterior. Ver [operación actual](docs/RETORNO_VERCEL_SUPABASE.md).

### Arranque local sin Docker

Si Docker Desktop no está iniciado o no está integrado con WSL, puedes levantar ambos proyectos directamente:

Backend:

```bash
cd gymhub
set -a; source ../.env; set +a
REDIS_URL=locmem:// CELERY_BROKER_URL=locmem:// CELERY_RESULT_BACKEND=locmem:// ../.venv/bin/python manage.py runserver 127.0.0.1:8000 --noreload
```

Frontend:

```bash
cd frontend
VITE_API_BASE_URL= VITE_PROXY_TARGET=http://127.0.0.1:8000 npm run dev
```

Valida conexión local con:

```bash
curl http://127.0.0.1:8000/health/live/
curl http://localhost:3000/api/members/
```

El segundo comando debe responder `401` si no hay sesión; eso confirma que el proxy del frontend llega al backend.

## Base De Datos
- Para el piloto con datos reales, configura `DEMO_HABILITADO=False` en el servidor y verifica que el reinicio demo sea rechazado. La plantilla local no cambia el entorno publicado.
- PostgreSQL vive en Supabase. Usa `DATABASE_URL` con `sslmode=require` o las variables `DB_*` de [`.env.example`](/mnt/c/dev/proyectos/proyectoappgym/.env.example).
- La contraseña local de Supabase para el despliegue de feria se guarda en `.secrets/supabase-password.txt`; esa carpeta está ignorada por Git y nunca debe subirse ni copiarse al chat.
- Para aplicaciones Django persistentes, usa el Session Pooler de Supabase y configura `DB_CONN_MAX_AGE`.
- Las migraciones siguen siendo las migraciones Django versionadas del repositorio: `docker compose exec backend python manage.py migrate`.
- El backup/restore operativo debe hacerse desde Supabase Dashboard, `pg_dump` contra la URL de Supabase o la CLI de Supabase; ya no existe servicio local `db`.

## Entrega Y Release
- La fuente principal para operación, soporte y recuperación es [`RUNBOOK.md`](/mnt/c/dev/proyectos/proyectoappgym/RUNBOOK.md).
- El estado exacto para continuar el desarrollo y los pendientes priorizados están en [`docs/TODO.md`](/mnt/c/dev/proyectoappgym/docs/TODO.md).
- El alcance funcional a validar manualmente está congelado en [`docs/MVP_FUNCIONAL.md`](/mnt/c/dev/proyectos/proyectoappgym/docs/MVP_FUNCIONAL.md).
- El orden ejecutable de validación antes de entregar está en [`docs/RELEASE_CHECKLIST.md`](/mnt/c/dev/proyectos/proyectoappgym/docs/RELEASE_CHECKLIST.md).
- [`render.yaml`](render.yaml) conserva la API de feria anterior; no declara Worker, Beat ni Redis y no participa en la publicación actual.
- Vercel y Supabase son los proveedores activos; comprobar sus cuotas gratuitas antes de ampliar la demo.

## Integración Frontend/Backend
- En desarrollo Docker, deja `VITE_API_BASE_URL=` vacío para que Vite use proxy interno hacia `backend`.
- En producción local Docker, deja `VITE_API_BASE_URL=` vacío para que Nginx enrute `/auth/`, `/api/` y `/media/` al backend.
- En Vercel actual, deja `VITE_API_BASE_URL=` vacío y usa los rewrites de `frontend/vercel.json` para enrutar `/auth/`, `/api/`, `/health/` y `/media/` al backend desde el mismo origen del frontend.
- Usa `VITE_API_TIMEOUT_MS=60000`; el login calienta `/health/live/` y reintenta una vez antes de enviar credenciales.
- Las membresías admiten periodos diarios, semanales, quincenales, mensuales, trimestrales y anuales. El primer pago activa la vigencia y cada pago confirmado genera el siguiente cobro pendiente.
- Define `CRON_SECRET` en el backend de Vercel para proteger el mantenimiento diario de vigencias, mora y recordatorios.
- Si frontend y backend viven en dominios distintos, define `VITE_API_BASE_URL`, `CORS_ALLOWED_ORIGINS` y `CSRF_TRUSTED_ORIGINS` de forma explícita.
- Mantén `VITE_API_BASE_URL=` vacío y el destino de los rewrites alineado con `ACTIVE_BACKEND_PUBLIC_URL`.
- Las cookies JWT del backend ahora se controlan por entorno con `AUTH_COOKIE_SECURE`, `AUTH_COOKIE_SAMESITE`, `AUTH_COOKIE_DOMAIN` y `AUTH_COOKIE_PATH`.
- El frontend obtiene CSRF desde `/auth/csrf/`; toda mutación autenticada por cookie requiere `X-CSRFToken`.
- El chat IA funciona gratis con un motor contextual por reglas y puede mejorar su redacción con Ollama local o Gemini API opcional (nivel gratuito sujeto a límites de Google); la configuración operativa vive en [docs/OPERACION.md](./docs/OPERACION.md) y [gymhub/README.md](./gymhub/README.md).

### Rendimiento de la lista de clientes

El listado pagina y ordena por riesgo en PostgreSQL, sin consultar planes o
membresias individualmente para cada cliente. Los resultados conservan las
reglas de riesgo, permisos y estados comerciales.

El backend utiliza `psycopg[binary,pool]` para reutilizar conexiones entre
peticiones, incluidas las conexiones del servidor de desarrollo. El pool tiene
una conexion minima y hasta cuatro por proceso; no almacena respuestas ni
retrasa la actualizacion de pagos. `DB_POOL_ENABLED` vale `True` por defecto.
`DB_POOL_MAX_SIZE` permite ajustar el maximo por proceso; considerar tambien
los procesos web y Celery al calcular el limite de conexiones. Con el pool
activo, `CONN_MAX_AGE` es `0`. Para deshabilitarlo, configurar
`DB_POOL_ENABLED=False`; entonces vuelve a aplicarse `DB_CONN_MAX_AGE`.
Reconstruir las imagenes backend y workers tras actualizar dependencias.

En Vercel el pool comienza con cero conexiones y admite hasta cuatro por
proceso (`DB_POOL_MIN_SIZE=0`, `DB_POOL_MAX_SIZE=4`). Una sola conexión
puede bloquear autenticación y otras peticiones durante un reinicio del demo.
El reinicio conserva su transacción completa y reconstruye el mismo escenario;
usa inserciones por lotes y rechaza con HTTP 409 otro reinicio simultáneo.

## Demo de IA con OpenRouter

Configura `OPENROUTER_API_KEY` (también se acepta `OPEN_ROUTER`),
`AI_PROVIDER=openrouter_hybrid` y `OPENROUTER_MODEL=openrouter/free` en `.env`.
Recrea el backend con `docker compose up -d --no-deps --force-recreate backend`
para cargar las variables nuevas. El agente de administración consulta herramientas
permitidas de solo lectura y conserva el respaldo por reglas ante cuotas o errores.
Solo se admiten el router gratuito y modelos cuyo identificador termine en `:free`.
Cada análisis puede necesitar hasta tres solicitudes al proveedor. No hay reintentos
automáticos por errores del proveedor, para conservar la cuota de la demo.

En Vercel, guarda la clave como variable sensible de Production del proyecto backend
(nunca como variable `VITE_`), configura el proveedor y modelo, y despliega de nuevo.
El frontend debe desplegarse también para mostrar la etiqueta OpenRouter.
Los chats de miembros e instructores comparten su contexto con OpenRouter; usa
usuarios y datos ficticios en la feria. El agente administrativo envía métricas
agregadas y la pregunta del administrador; evita datos personales en la pregunta.

## Copilot con respaldo OpenRouter

El agente administrativo usa una vía rápida: en `copilot_hybrid` consulta primero
la API gratuita de OpenRouter y reserva Copilot como respaldo, para evitar iniciar
su runtime en cada pregunta. Sus indicadores se consultan por separado y permiten
abrir todos los casos sin esperar a la generación. Consulta los criterios, plazos
y caché en [Operación](docs/OPERACION.md#agente-administrativo-e-indicadores).
El orden descrito a continuación se mantiene para los demás asistentes.

`AI_PROVIDER=copilot_hybrid` activa GitHub Copilot (modelo `auto` compatible
con Copilot Student), después OpenRouter gratuito y finalmente reglas.
`COPILOT_GITHUB_TOKEN` es un token privado fine-grained con permiso de cuenta
Copilot Requests; guárdalo en `.env` y como secreto Production del backend Vercel.
`COPILOT_TIMEOUT_SECONDS=45` limita la espera antes del respaldo.

El SDK está fijado a `github-copilot-sdk==1.0.35`. Descarga su runtime compatible
en una caché temporal del servidor; el primer arranque puede tardar más.
Cada consulta usa un directorio temporal y un entorno sin secretos de la base de
datos. Se deshabilitan herramientas incorporadas, archivos, shell, Git y skills;
el agente administrativo solo recibe herramientas con métricas agregadas.
El token tiene vencimiento: renueva la variable privada antes de que caduque.
Los créditos de la suscripción Copilot se consumen con las consultas; no se
habilita gasto adicional. Los fallos usan OpenRouter y luego reglas.
Después de cambiar estas variables, recrea el backend local y redespliega Vercel.
## Ejecución de rutinas del cliente

Con una entrada de hoy sin salida registrada, «Mi entrenamiento» permite seguir
el siguiente bloque del plan o elegir una rutina libre. El administrador habilita
esta última opción con «Disponible como rutina libre para clientes» al editar la
rutina; las existentes permanecen privadas hasta habilitarlas explícitamente.
La ejecución libre se guarda en el historial sin adelantar el plan asignado. Con
una membresía vigente se exige asistencia de hoy sin salida. Si un pago con
aplicación «activar» regulariza un acceso bloqueado, se debe escanear de nuevo el
QR para registrar la asistencia antes de habilitar los ejercicios. Pagar deuda o anticipar un cobro
con acceso ya vigente no sustituye la asistencia. La migración `attendance.0008`
crea `permisos_entrenamiento_pago`, sin alterar pagos ni asistencias existentes.

El administrador configura series, repeticiones o segundos de trabajo, descanso
entre series y descanso opcional entre ejercicios. El cliente ve la demostración
antes de comenzar cada ejercicio. En fuerza confirma «Serie completada»; en tiempo
el reloj avanza por preparación, trabajo y descanso. Puede pausar, saltar descansos,
omitir series o ejercicios y finalizar con confirmación sin perder lo realizado.
El historial distingue trabajo completo, parcial y omitido. Las repeticiones
prescritas no se presentan como una medición real del cliente.

Cada transición se guarda en el servidor con revisión e identificador de petición.
Al ocultar la página se solicita pausa; al recuperar un reloj activo se pausa antes
de mostrarlo. Una interrupción brusca conserva la última transición confirmada;
la aplicación no da por hechas varias series mientras estuvo suspendida.
Se requiere conexión para confirmar y avanzar; un fallo permite reintentar el mismo
registro sin duplicarlo. Las sesiones conservan su prescripción al iniciarse.

Antes de desplegar el frontend, aplicar las migraciones de `plans` y `progress`
con `manage.py migrate`. Los endpoints nuevos son `GET/POST /api/entrenamiento-cliente/`
y `POST /api/entrenamiento-cliente/{id}/accion/`. La consulta y las acciones se
limitan al cliente autenticado. La salida del gimnasio se registra por separado.

Vercel instala `requirements.txt`, que contiene las mismas dependencias que `requirements-prod.txt`.
Para desarrollar y ejecutar pytest, instala `pip install -r requirements-test.txt`.
Esto reduce el paquete y evita que las herramientas de prueba compitan con la
caché temporal del runtime Copilot. No se requiere cambiar el plan de Vercel.
El build de Vercel ejecuta preparar_vercel.py para retirar exclusivamente los
 directorios de pruebas de NumPy y Matplotlib instalados. Conserva el código y
 los recursos de producción y deja espacio temporal para el runtime de Copilot.


El paso de empaquetado también retira mpl-data/sample_data (datos de ejemplo
de Matplotlib). La validación final debe incluir una consulta autenticada cuya
fuente sea copilot; el respaldo puede responder aunque Copilot no arranque.


### Seguimiento y recuperación desde Pagos

En **Pagos → Historial**, el panel **Correos de pagos** muestra configuración,
modo demo, pendientes, aceptados por Resend y mensajes que requieren revisión.
**Procesar correos pendientes** procesa hasta diez mensajes respetando la espera
entre reintentos y las cuotas. Esta opción permite recuperar el demo de Vercel
sin contratar otro servicio ni agregar un cron frecuente. La API administrativa
`GET/POST /api/admin/correos/` requiere una cuenta staff y no expone destinatarios,
contenidos ni claves. Un HTTP 503 al procesar indica configuración incompleta.

El primer intento y una reserva de dos minutos se confirman antes de usar HTTP.
Si el worker se interrumpe, otro proceso recupera esa reserva una vez vencida,
con el mismo contenido y clave de idempotencia. La red no mantiene abierta una
transacción de base de datos. Los correos nunca intentados pueden esperar en
cola más de un día; la ventana de 23 horas solo comienza al intentar enviarlos.
Los mensajes `revisar` no se reenvían desde el panel: consultar el proveedor antes
de resolver manualmente un resultado ambiguo. La vista Django Admin muestra el
identificador y el error técnico sin exponer el contenido financiero.
### Demo de correos publicado — 2026-11-19

Cuenta de Resend creada mediante GitHub; plan transaccional de $0/mes y sin
método de pago. Se generó una clave de solo envío, guardada en archivos privados
y como variable cifrada del backend de Vercel. El modo demo está activo y dirige
todos los correos a `imasisc@ctpplatanares.ed.cr`; no se envían a clientes reales.

Se publicaron la API y el frontend a partir de sus versiones activas, incorporando
solo la integración de correos y el panel de seguimiento. La tabla
`correos_pendientes` ya existía en Supabase; el plan de migración no tenía acciones
pendientes. Se probó el comprobante del pago demo 79 sin alterar cobros: Resend
confirmó `delivered` con PDF adjunto. Una segunda solicitud mantuvo un solo
intento y el mismo identificador de proveedor, sin duplicar el correo.

La validación pública confirmó HTTP 200 para el estado administrativo y el PDF.
**Pagos → Historial → Correos de pagos** muestra el modo demo, los contadores y
la acción para procesar pendientes. El paquete publicado pasó 19 pruebas de
correo, TypeScript y build; el frontend local pasó 15 pruebas de pagos y correos.
Los fallos anteriores de pruebas de roles y gracia se ajustaron a las reglas
vigentes; se corrigió además el reloj de las fixtures de autenticación.

El envío a destinatarios distintos del buzón demo requiere verificar un dominio
y desactivar expresamente `RESEND_MODO_DEMO`. La aplicación registra aceptación
por el proveedor; la entrega de esta prueba se verificó en el panel de Resend.

## Demo de presentación

Para las cuentas existentes `imasisc@ctpplatanares.ed.cr` (cliente) y
`dacunar@ctpplatanares.ed.cr` (administración), configurar `DEMO_HABILITADO=True`,
`DEMO_CORREOS_CLIENTES=imasisc@ctpplatanares.ed.cr` y
`DEMO_CORREO_ADMINISTRADOR=dacunar@ctpplatanares.ed.cr` en el entorno del backend.
Para las pruebas de correo, `DEMO_CORREOS_DESTINATARIOS` contiene ambas direcciones;
se conserva el remitente actual.
Reiniciar el backend después de cambiar la configuración.
Desde `gymhub`, `python manage.py poblar_demo` muestra la selección;
`python manage.py poblar_demo --yes` completa los ejemplos.
El menú **Más → Ajustes** permite instalar Pulso y, para administradores, **Reiniciar simulacro** con un modal de confirmación, sin escribir frases.
La base tiene 100 clientes: 10 atrasados, 5 inactivos y 85 al día. El principal
comienza atrasado y tiene 12 sesiones del último mes. Para repetir la presentación:
`python manage.py reiniciar_simulacro --yes` desde `gymhub`.
Conserva cuentas, contraseñas y credenciales QR; restaura la actividad del cliente
principal y las 99 cuentas ficticias. Ver alcance y recorrido en [Demo](docs/DEMO.md).

El estado inicial del cliente principal conserva el ejemplo recurrente: seis meses
de antigüedad, 27 mediciones (peso, estatura de 168 cm y composición corporal),
tres programas de gimnasio finalizados, 84 sesiones, 79 asistencias y 466 registros
técnicos de series, repeticiones, carga y RPE. Los datos son ficticios y se
reconstruyen al reiniciar, junto con la rutina activa base y el escenario de cobro.
La confirmación web es un modal; no solicita escribir frases.

### Contacto por atraso con Resend

La cartera de cobros ofrece **Contactar por atraso** para clientes con cargos
vencidos. `POST /api/admin/clientes/{id}/contactar-atraso/` exige administración,
comprueba la deuda y registra un aviso por cliente y día junto con su seguimiento.
La cola se confirma antes del envío y conserva los reintentos. El estado
`aceptado` indica aceptación de Resend, sin confirmar entrega en el buzón.
Las cuentas inactivas, los correos ficticios y los cargos pagados o futuros
no pueden recibir este aviso. Se conservan las notas anteriores del seguimiento.

Para envíos reales, verificar `avisos.pulsocr.me` en Resend mediante los registros
DNS que muestra su panel, agregados en Namecheap → Advanced DNS de `pulsocr.me`.
Después configurar `DEFAULT_FROM_EMAIL=PULSO <avisos@pulsocr.me>`
y `RESEND_MODO_DEMO=False` en el backend y redesplegar. Hasta entonces el contacto
solo admite el buzón configurado en `RESEND_DESTINATARIO_DEMO`; nunca redirige
el aviso de deuda de un cliente hacia otra persona. No transferir el dominio
principal desde otro equipo de Resend para completar esta configuración.

### Comprobantes al pagador y contactos para regresar

El pago confirmado encola el PDF para el correo registrado del cliente que pagó.
Los comprobantes conservan ese destinatario incluso en modo demo; si el proveedor
no permite enviarlo, quedan para revisión y no se redirigen a otra persona.
La respuesta de registrar el pago incluye `comprobante_correo` con estado y
destinatario. En el historial, **Enviar correo** permite reenviar el PDF de un
pago confirmado, una vez al día, sin crear otro pago ni modificar su membresía.

`avisos.pulsocr.me` está verificado en Resend. Para el envío real se utiliza
`DEFAULT_FROM_EMAIL=PULSO <avisos@pulsocr.me>` y
`RESEND_MODO_DEMO=False`, junto con `RESEND_HABILITADO=True` y la clave existente.

Todos los correos de PULSO (pruebas, comprobantes, recordatorios y avisos de mora)
usan el remitente central `PULSO <avisos@pulsocr.me>`. El backend
de Resend aplica `DEFAULT_FROM_EMAIL` aunque un mensaje indique otro remitente;
los avisos del servidor usan el mismo valor mediante `SERVER_EMAIL`.

El asistente administrativo incluye **Contactar clientes para regresar**:
consulta clientes activos con más de 30 días sin asistencia (o con ingreso hace
más de 30 días y sin entradas), mostrando teléfono, correo y accesos para llamar,
abrir WhatsApp, redactar un correo o revisar su ficha. No incluye cuentas dadas
de baja. Los contactos ficticios se identifican y no permiten llamar o escribir.
`GET /api/ai-chat/contactos-seguimiento/` exige administración; estos datos de
contacto no se envían al proveedor de IA.

Validación publicada (23/11/2026): backend y frontend de correos/seguimiento
publicados desde `/tmp/pulso-correos-seguimiento-20261123`, conservando los
cambios vigentes del Agente IA, rutinas y modal de reinicio. Se reenvió el
comprobante del pago confirmado 89 a imasisc; Resend confirmó entrega con el
PDF `comprobante-89.pdf`, sin registrar otro pago. Evidencia en el panel:
https://resend.com/emails/01a20a29-da5a-742e-ba46-825d9536ae55.

Los correos transaccionales usan diseño HTML con la identidad de PULSO y una
alternativa de texto. Los comprobantes destacan el monto en colones con formato
costarricense (por ejemplo, ₡20 000,00), estado, fecha, medio de pago y número de
recibo; el PDF continúa adjunto. Todos los envíos salen de
`PULSO <avisos@pulsocr.me>`, con el dominio principal verificado en Resend.
Los mensajes de cola que nunca se intentaron adoptan el remitente actual; si ya
se intentaron con un remitente distinto, requieren revisión para conservar la
idempotencia del proveedor. No se modifican los correos ya aceptados.

Se verificó la entrega del nuevo comprobante HTML a imasisc, con remitente
`PULSO <avisos@pulsocr.me>`, monto `₡20 000,00` y PDF adjunto, utilizando un pago
ya registrado. Resend confirmó entrega:
https://resend.com/emails/01a20a44-688c-748a-84ef-4abe2798ad0f.
La plantilla se comprobó a 390 y 760 píxeles sin desbordamiento horizontal.
