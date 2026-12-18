# Operación Y Desarrollo

## Pago después de un QR bloqueado

Un entrenador asignado o la administración puede dejar publicada una rutina
de un perfil activo aunque su membresía siga pendiente. Publicar no crea pagos
ni asistencias: el cliente continúa sujeto a membresía vigente y entrada abierta
para consultar y ejecutar ejercicios. Los perfiles desactivados no admiten esta
publicación.

Si un cliente escanea y su acceso se bloquea por la membresía, se conserva el
intento durante 15 minutos y únicamente para ese día en Costa Rica. Si un
entrenador o administrador registra dentro de ese plazo un pago que activa la
membresía, se registra la asistencia y se habilita el entrenamiento sin otro
escaneo. Se reutiliza una asistencia abierta y no se reabre una ya cerrada.
Si no existe un intento válido, el pago no registra asistencia: el cliente debe
escanear de nuevo. Un pago aplicado solo a deuda no activa este mecanismo.
El cambio requiere la migración de asistencia 0009 antes de publicar el backend.

## Preparación local aislada

`gymhub.settings_piloto_local` fija la base a `gymhub/.piloto_privado/piloto.sqlite3` y los archivos a `gymhub/.piloto_privado/media`, usa correo y caché en memoria y desactiva demostración, Resend y las claves de IA. El broker de Celery es local en memoria. Esta configuración usa una clave de desarrollo conocida: **no desplegarla ni exponerla públicamente**. El directorio privado persiste en el equipo, está excluido de Git y debe tener permisos restringidos; no sustituye respaldos ni es representativo de PostgreSQL o de una prueba de carga.

Antes de ejecutar un proceso de este perfil, quitar el entorno heredado con `env -i` y proporcionar solo las variables locales indicadas. El perfil rechaza un archivo `gymhub/.env` para evitar que la configuración base lo cargue. Para migrar únicamente esta base desde la raíz: `docker compose exec -T backend env -i PATH=/usr/local/bin:/usr/bin:/bin PYTHONPATH=/app DJANGO_SECRET_KEY=clave-local-no-desplegar DATABASE_URL=postgresql://invalid:invalid@127.0.0.1:1/aislado DB_POOL_ENABLED=False DJANGO_SETTINGS_MODULE=gymhub.settings_piloto_local django-admin migrate --noinput`. La URL de PostgreSQL es un marcador requerido durante la importación: el perfil la reemplaza por SQLite antes de ejecutar Django. No reiniciar el backend normal con este ajuste; cada proceso debe seleccionar la configuración de forma explícita. Aún se debe comprobar que cualquier integración adicional no se conecte a servicios reales antes de utilizarla.

El ciclo fijo del día 10 es opcional y se configura al crear una membresía mensual personalizada cuyo primer período comienza un día 10. Pagar tarde dentro de ese período no cambia el próximo vencimiento. Si el cobro pertenece a un período ya terminado, el sistema impide activarlo y solicita revisar la deuda o crear el cobro del período actual; no anula deudas automáticamente. Cambiar el ciclo requiere una nueva membresía. El despliegue requiere aplicar previamente la migración de cobros 0015.

El comando `preparar_piloto_local` se limita al perfil y archivo SQLite local aislado y rechaza cuentas o un archivo de accesos ya existentes. Crea únicamente cuentas iniciales, una membresía pendiente y un cobro pendiente; no confirma ningún pago ni envía correos. Guarda las contraseñas temporales en un archivo privado con permisos 600 y exige cambiarlas. El entorno local no está publicado y la recuperación y entrega de claves debe hacerse de forma privada.

En el código local, las contraseñas temporales son aleatorias y obligan a cambiarlas al ingresar, independientemente de la configuración antigua del simulacro. La persona administradora debe entregar la clave de forma segura; las contraseñas anteriores requieren reposición individual.

El rol `trainer` está en preparación; el administrador puede crear cuentas desde Ajustes y asignarlas en el perfil del cliente. Cada alta genera una contraseña temporal visible una sola vez, que debe entregarse de forma privada y cambiarse al entrar. Puede consultar planes, editar borradores, consultar o registrar progreso de clientes asignados, registrar asistencia por QR sin excepciones y gestionar cobros individuales. Antes del piloto se requieren pruebas integrales de permisos y flujos. La migración local no cambia cuentas existentes.

Las plantillas creadas por entrenadores se comparten en la biblioteca para reutilizarse con clientes asignados; editar la original corresponde a su autor o al administrador. No se expone por esa ruta el historial de clientes de otros entrenadores.

La consulta de sesiones para entrenadores está limitada a los clientes asignados y, en el listado, requiere `member_id`. Desde el historial se pueden agregar observaciones técnicas con autor y fecha a ejercicios realizados; estas no modifican el resultado original y su historial no permite editar ni eliminar entradas mediante la API. El acceso a esos registros se pierde al cambiar la asignación. La funcionalidad requiere la migración de progreso 0008 antes de habilitarse.

> La fuente principal de operación y soporte es [`RUNBOOK.md`](/mnt/c/dev/proyectos/proyectoappgym/RUNBOOK.md). Este documento conserva detalle técnico complementario.

## Agente administrativo e indicadores

Al abrir **Agente IA**, se consulta `GET /api/ai-chat/agente-administracion/`
sin generar texto de IA ni consumir su cupo. Los seis indicadores despliegan
todos los clientes que componen su cifra, con enlaces a ficha, prescripción o
facturación. La vista inicial muestra hasta tres prioridades con pendientes;
**Ver otros indicadores** permite consultar el resto. Cada grupo abre una lista
con cliente, situación y una acción explícita. **Actualizar** consulta otra vez
los registros. Al cerrar para revisar un cliente, se conservan pregunta,
respuesta, grupo abierto, búsqueda y página; al reabrir se actualizan los datos.
Se excluyen perfiles desactivados y clientes clasificados como inactivos.
Los cobros consideran todas las cuotas abiertas de calendarios activos, incluso
cuando ya existe una cuota futura; cada cliente cuenta una vez por indicador.

**Consultar** solicita una recomendación de una o dos frases y envía al proveedor únicamente métricas agregadas, ya consultadas
por el servidor, en una sola generación sin rondas de herramientas. En modo
`openrouter_hybrid` o `copilot_hybrid`, OpenRouter gratuito tiene prioridad con
un plazo de 8 segundos. En modo `copilot_hybrid`, Copilot actúa como respaldo
con hasta 18 segundos incluyendo su proceso, dentro del presupuesto restante
de 24 segundos entre proveedores. Si ambos fallan,
se muestran reglas locales y los indicadores siguen disponibles. La duración
total también depende de la consulta a la base de datos y de la red.
Las respuestas exitosas se reutilizan hasta 60 segundos en la caché del servidor,
solo para el mismo usuario, pregunta, proveedor y contenido de los datos.
La reutilización depende de que la instancia conserve la caché; un cambio en
los datos impide reutilizar la respuesta. La interfaz identifica el respaldo
y las respuestas reutilizadas.

## Instalación PWA

El manifiesto y los íconos se sirven desde el frontend.
El nombre de instalación, el nombre corto y el título para iOS son **Pulso**.
La invitación **Instalar Pulso** aparece en el menú **Más → Ajustes**
al abrir la aplicación desde el navegador. Si no hay diálogo nativo disponible,
el botón muestra instrucciones según el dispositivo. Se oculta en modo app y
conserva la confirmación de instalación durante la navegación.

Publica la compilación de producción y abre su dominio HTTPS habitual; instalar
desde otro dominio crea una aplicación separada, con su propia sesión. En iPhone
usa Safari → **Compartir → Agregar a inicio**. Una instalación existente puede
conservar el nombre anterior; para comprobar el nuevo nombre, vuelve a instalarla.

Para verificar localmente, desde `frontend/`:

```bash
npm run build
npm run preview -- --host 0.0.0.0 --port 4173
# En otra terminal, también desde frontend/:
PLAYWRIGHT_BASE_URL=http://localhost:4173 npm run test:e2e -- e2e/instalacion-pwa.spec.ts
```

El service worker solo se registra en producción y en un contexto seguro
(HTTPS o localhost). La IP de tu computadora con HTTP no sirve para verificar
la instalación desde el teléfono. `npm run dev` no registra el service worker.

Comprobación manual después del despliegue:

1. En DevTools → Application, verifica el manifiesto, los íconos y el service
   worker; sus recursos deben responder con su contenido, sin redirigir al HTML
   de la aplicación. El manifiesto usa `display: standalone`.
2. Abre el dominio en Android e instala. Comprueba el ícono y la apertura en su
   ventana propia. Repite en Safari de iPhone con **Agregar a inicio**.
3. Después de una visita en línea y una recarga, activa modo avión y vuelve a
   abrir PULSO: debe aparecer **Necesitas conexión para continuar**. Recupera
   internet y pulsa **Volver a intentar**.
4. Comprueba el acceso, el perfil y el entrenamiento en línea. La instalación
   no habilita entrenamientos ni escrituras sin conexión.

El service worker solo guarda `sin-conexion.html`. No cachea la aplicación,
API, autenticación ni archivos privados. No fuerza recargas ni activa versiones
nuevas durante un entrenamiento; una actualización espera al cierre de las
pestañas o ventanas controladas. Al cambiar la página sin conexión, incrementa
la versión de su caché en `frontend/public/sw.js`. Vercel y Nginx sirven el worker
y el manifiesto con revalidación (`Cache-Control: no-cache`).

## Requisitos

Para la demo pública en Vercel, consultar
[Retorno a Vercel y Supabase](RETORNO_VERCEL_SUPABASE.md).
Usa PostgreSQL para QR y caché compartida (`USE_DB_CACHE=True`), un pool de
0–1 conexiones por instancia y el cron diario protegido por `CRON_SECRET`.
Las imágenes nuevas admiten hasta 2 MB y requieren Storage privado externo.
Redis y Beat siguen siendo opciones del entorno local, no requisitos de esa demo.

- Docker y Docker Compose
- Si usas WSL, habilita la integración de la distro en Docker Desktop y verifica que el engine Linux esté levantado
- Variables de entorno en `.env` de la raíz
- Proyecto PostgreSQL en Supabase
- Redis 7+

## Puesta En Marcha Local
El QR del cliente es fijo y no caduca por tiempo ni por lectura. Se crea al abrir
el carnet y permanece en `credenciales_acceso_qr`; el cron solo elimina los tokens
temporales anteriores vencidos. Cada lectura requiere administración autenticada
y valida el estado del cliente y la membresía antes de registrar o devolver la entrada del día.
Para invalidar copias, abre la ficha del cliente y pulsa **Regenerar QR**. El cliente
debe volver a abrir su carnet para obtener el código actual; el evento queda auditado.
Aplica `docker compose exec backend python manage.py migrate` antes de activar esta versión
del backend y actualiza el frontend junto con él.

Desde la raíz del repositorio:

```bash
cp .env.example .env
# Edita .env con DATABASE_URL o DB_* de Supabase.
./gym-start
docker compose exec backend python manage.py seed_data
docker compose exec backend python manage.py createsuperuser
```

Para un arranque de producción local:

```bash
cp .env.prod.example .env
./gym-start --prod
curl -fsS http://localhost:8000/health/ready/
```

Para un despliegue real con HTTPS, no reutilices sin cambios el `.env.prod.example` local:
- activa `AUTH_COOKIE_SECURE`, `SESSION_COOKIE_SECURE` y `CSRF_COOKIE_SECURE`
- activa `SECURE_SSL_REDIRECT`
- reemplaza `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS` y `CSRF_TRUSTED_ORIGINS` por dominios reales
- reemplaza `DATABASE_URL` o `DB_*` por credenciales reales de Supabase
- parte de [`.env.staging.example`](/mnt/c/dev/proyectos/proyectoappgym/.env.staging.example) para separar staging real del flujo local

## Scripts Operativos
- `python manage.py reparar_medios_demo --administrador CORREO_ADMIN --cliente CORREO_CLIENTE`: simula la reparación multimedia y revierte los cambios. Agrega `--aplicar --respaldo /ruta/privada/nueva.json` para completar referencias vacías del cliente demo, sus clientes sintéticos y las plantillas demo del administrador. Conserva medios personalizados, prescripciones, historial y progreso; en sesiones abiertas solo completa referencias multimedia vacías. No ejecuta un reinicio. Las miniaturas de YouTube son vistas previas estáticas, no animaciones. El respaldo se crea con permisos privados y no debe versionarse.
- `./gym-start`: levanta y reconstruye los contenedores principales.
- `./gym-start --prod`: levanta el stack con backend en Gunicorn y frontend estático servido por Nginx.
- `./gym-stop`: detiene los contenedores preservando volúmenes.
- `./gym-log [servicios...]`: sigue logs de todos los servicios o solo de los indicados.
- `./gym-connection-check`: verifica frontend, backend, autenticación same-origin, base de datos, caché y rewrites públicos sin cambiar datos.
- `./gym-smoke`: validación histórica del simulacro, solo contra backend local de desarrollo; no es criterio de release del piloto.
- `./gym-smoke --seed`: recrea datos demo solo en desarrollo (`DEBUG=True`); nunca en el stack `--prod`.
- `./gym-smoke --write`: muta datos locales de prueba; no usar contra producción.
- `python manage.py restablecer_demo`: muestra el inventario demo sin modificarlo.
- `python manage.py restablecer_demo --yes`: solo con `DEBUG=True` y `DEMO_HABILITADO=True` en desarrollo; recrea trainer1/member1 y elimina demos numeradas adicionales. En producción se rechaza antes de escribir.
- `python manage.py seed_data`: solo con `DEBUG=True` en desarrollo; incluso sin `--clear` se rechaza en producción antes de cambiar datos. `--clear` exige además `DEMO_HABILITADO=True`.
- `python manage.py reiniciar_simulacro --yes`: solo con `DEBUG=True` y `DEMO_HABILITADO=True` en desarrollo; la acción web de reinicio permanece deshabilitada.
- `python manage.py diversificar_rutinas_muestra --correo-dueno CORREO`: vista previa sin cambios. `--aplicar` solo opera sobre los tres clientes ficticios esperados sin actividad, activa variantes existentes y conserva los planes anteriores; si la muestra ya se diversificó, se rechaza sin sobrescribirla.
- `python manage.py reemplazar_rutinas_interval_timer --confirmar-borrado`: elimina rutinas y plantillas de entrenamiento, sesiones e historial de ejercicios; conserva el catálogo multimedia y planes vacíos archivados que sostienen datos nutricionales, y carga cuatro plantillas de ejemplo con 3×10–12 y descanso de 60 s.
- `./deploy-supabase-vercel.sh --dry-run`: muestra el flujo de publicación sin modificar Supabase ni Vercel.
- `./deploy-supabase-vercel.sh`: migra y audita Supabase, despliega backend y frontend en Vercel y valida sus rewrites desde el dominio público.

El despliegue automatizado se detiene ante el primer error. También acepta
`--sin-migraciones`, `--sin-backend`, `--sin-frontend` y `--sin-validacion` para
repetir solo una parte del proceso. Las credenciales permanecen en
`.env.supabase-vercel.local`; el script no ejecuta `seed_data` ni imprime secretos.

## Servicios
- `frontend`: ejecuta Vite en el puerto `3000`.
- `backend`: ejecuta Django en el puerto `8000`.
- `db`: no existe localmente; PostgreSQL vive en Supabase.
- `redis`: broker y caché.
- `celery`: worker de tareas.
- `celerybeat`: scheduler de tareas recurrentes.

La rutina `plans.tasks.activate_scheduled_plans` se ejecuta diariamente a las 05:55 (Costa Rica). Además, el mantenimiento diario protegido por `CRON_SECRET` invoca la misma operación de forma idempotente para instalaciones serverless sin Celery Beat.

## Pruebas
Comandos principales:

```bash
docker compose exec backend ./run_tests.sh
docker compose exec backend pytest tests/ -v --tb=short
./gym-frontend-test
Ejecuta Vitest dentro del servicio dedicado `frontend-test`, sin usar `node_modules` del host.
cd frontend && npm run build
cd frontend && npm run test:e2e
```

La configuración de pruebas usa [`gymhub/gymhub/settings_test.py`](/mnt/c/dev/proyectos/proyectoappgym/gymhub/gymhub/settings_test.py), base de datos separada, caché en memoria y Celery en modo eager.

Para E2E con Playwright:
- usa un entorno aislado de desarrollo con `DEBUG=True` y datos demo; no cargues el simulacro en producción
- ejecuta `cd frontend && npm run test:e2e`
- si necesitas navegador visible, usa `cd frontend && npm run test:e2e:headed`

## Variables Operativas Relevantes
- `ACTIVE_FRONTEND_PUBLIC_URL`: dominio de producción que valida el release; por defecto `https://www.pulsocr.me`.
- `ACTIVE_BACKEND_PUBLIC_URL`: destino real de los rewrites públicos; por defecto `https://proyectoappgym-backend.vercel.app`.
- `DJANGO_SECRET_KEY`
- `AUTH_COOKIE_SECURE`
- `AUTH_COOKIE_SAMESITE`
- `AUTH_COOKIE_DOMAIN`
- `AUTH_COOKIE_PATH`
- `DB_NAME`
- `DB_USER`
- `DB_PASSWORD`
- `DB_HOST`
- `DB_PORT`
- `DATABASE_URL`
- `DB_SSLMODE`
- `DB_CONN_MAX_AGE`
- `REDIS_URL`
- `CELERY_BROKER_URL`
- `CELERY_RESULT_BACKEND`
- `USE_S3_STORAGE`
- `S3_ACCESS_KEY_ID`
- `S3_SECRET_ACCESS_KEY`
- `S3_BUCKET_NAME`
- `S3_ENDPOINT_URL`
- `S3_REGION`
- `S3_URL_EXPIRATION`
- `OPENAI_API_KEY`
- `GEMINI_API_KEY`
- `GEMINI_MODEL`
- `OPENROUTER_API_KEY` (alias: `OPEN_ROUTER`)
- `OPENROUTER_MODEL` (default: `openrouter/free`; solo modelos gratuitos)
- `EMERGENT_LLM_KEY`
- `OPENAI_MODEL`
- `AI_PROVIDER`
- `AI_LOCAL_BACKEND`
- `AI_LOCAL_MODEL`
- `AI_LOCAL_BASE_URL`
- `AI_LOCAL_TIMEOUT_MS`
- `AI_DAILY_LIMIT_PER_USER`
- `AI_DAILY_LIMIT_MEMBER`
- `AI_DAILY_LIMIT_TRAINER`
- `AI_CHAT_HISTORY_WINDOW`
- `INACTIVITY_DAYS_THRESHOLD`
- `PAYMENT_GRACE_DAYS`
- `MEMBERSHIP_EXPIRING_DAYS`: días para marcar una membresía como próxima a vencer y mostrar el aviso de renovación. Valor por defecto: `7`.
- `CRON_SECRET`: secreto compartido que Vercel Cron envía como `Authorization: Bearer ...` al mantenimiento diario.
- `DB_DISABLE_SERVER_SIDE_CURSORS=True`: obligatorio al usar el Transaction Pooler de Supabase en el puerto 6543.

Las tolerancias operativas se guardan por plan: 0 días para diario, 1 para semanal, 2 para quincenal y 7 para periodos mayores. `PAYMENT_GRACE_DAYS` queda como valor heredado para flujos antiguos.

## Membresías
- `MemberSubscription` es la membresía individual del miembro y se administra desde `/api/member-memberships/`.
- Cada miembro puede tener solo una membresía operativa a la vez (`pending`, `active`, `expiring` o `suspended` con `is_active=True`).
- La renovación extiende de forma controlada la membresía existente y crea un nuevo `PaymentSchedule`/`PaymentRecord` para el siguiente periodo.
- Una membresía `expired`, `suspended` o `cancelled` bloquea check-in. El trainer/admin puede hacer override manual solo si envía un motivo en `notes`; el motivo queda en `AuditLog.details`.
- La tarea diaria `run_daily_membership_maintenance` actualiza `expiring`/`expired` y crea notificaciones deduplicadas por evento y día.
- El mismo mantenimiento activa rutinas publicadas con estado `scheduled` cuando llega su fecha inicial y finaliza la rutina activa anterior del cliente.

En Vercel, `gymhub/vercel.json` invoca diariamente `/api/internal/daily-membership-maintenance/` a las 12:05 UTC (06:05 Costa Rica). El endpoint es idempotente y exige `CRON_SECRET`.
- `DEMO_TRAINER_PASSWORD`
- `DEMO_MEMBER_PASSWORD`
- `CORS_ALLOWED_ORIGINS`
- `CSRF_TRUSTED_ORIGINS`
- `SECURE_SSL_REDIRECT`
- `USE_X_FORWARDED_PROTO`
- `VITE_API_BASE_URL`
- `VITE_PROXY_TARGET`
- `VITE_API_TIMEOUT_MS`

## Consideraciones De Despliegue

Para un entorno con datos reales, establece `DEMO_HABILITADO=False` en el servidor y verifica que el reinicio demo sea rechazado. La configuración de ejemplo no modifica el despliegue actual; las credenciales demo expuestas deben rotarse o desactivarse por separado.
- `render.yaml` declara solamente la API web en Render; usa caché local y no declara Redis, Celery Worker ni Celery Beat.
- La API activa está en Vercel; Render queda como referencia histórica y no requiere publicación.
- Render usa el Session Pooler de Supabase (`5432`); `6543` se reserva para serverless.
- El predeploy aplica migraciones y `auditar_esquema` valida tablas y columnas.
- La demo mantiene `USE_S3_STORAGE=True`: bucket privado `gymhub-media`, firmas `s3v4` y credenciales S3 sensibles exclusivamente en backend.
- La API y el bucket limitan las imágenes a 2 MB y admiten JPG, PNG y WebP.
- Las consultas de miembros y panel del frontend reutilizan respuestas durante 30 segundos y desactivan refetch por foco; las mutaciones invalidan esas consultas para mantener la información actualizada sin multiplicar llamadas a la API.
- Antes de cambiar el frontend a `api.pulsocr.me`, valida la API directamente y conserva el rewrite de Vercel como plan de reversión.
- El flujo Docker local usa `runserver` para recarga rápida.
- El flujo `--prod` usa Gunicorn en backend y Nginx para servir el frontend compilado.
- La base de datos es Supabase PostgreSQL en todos los entornos; los compose no crean un contenedor PostgreSQL local.
- Usa `DATABASE_URL` con `sslmode=require` o las variables `DB_*` equivalentes.
- `ALLOWED_HOSTS` ya debe configurarse por entorno desde `.env`.
- En producción local con `docker-compose.prod.yml`, deja `VITE_API_BASE_URL=` vacío para que Nginx enrute `/auth/`, `/api/` y `/media/` al backend.
- Para pruebas E2E desde contenedores, incluye `host.docker.internal` en `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS` y `CSRF_TRUSTED_ORIGINS`.
- Si usas frontend y backend en orígenes distintos, alinea `VITE_API_BASE_URL`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS` y la política de cookies antes de probar login.
- En Vercel, elimina `VITE_API_BASE_URL` y usa `VITE_API_TIMEOUT_MS=60000`. `./gym-connection-check` falla si el bundle vuelve a apuntar al backend absoluto mientras la CSP mantiene `connect-src 'self'`.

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
con acceso ya vigente no sustituye la asistencia. Aplicar `attendance.0008` antes
de publicar el backend; crea `permisos_entrenamiento_pago` sin cambiar datos existentes.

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
## Correos de demo con Resend Free

Los comprobantes PDF de pagos confirmados (incluido el registro inicial), los
recordatorios de pago y los avisos de mora usan una cola persistente en la tabla
`correos_pendientes`. Los envíos están desactivados por defecto.

1. Crear una cuenta en https://resend.com/signup y conservar el plan **Free**:
   3.000 correos/mes y 100/día. No activar planes de pago.
2. Crear una API key de envío y guardarla únicamente en el entorno del backend.
3. Configurar `RESEND_HABILITADO=True`, `RESEND_API_KEY`,
   `DEFAULT_FROM_EMAIL=PULSO <avisos@pulsocr.me>`, con el dominio
   verificado. Todos los tipos de correo usan ese remitente central, también
   `SERVER_EMAIL`. Si `RESEND_MODO_DEMO=True`, los avisos generales se redirigen
   a `RESEND_DESTINATARIO_DEMO`; las pruebas autorizadas y los comprobantes
   conservan su destinatario. Nunca poner claves privadas en variables `VITE_*`.
4. Aplicar `python manage.py migrate` y reiniciar/desplegar el backend.
5. Confirmar un pago demo y comprobar el PDF adjunto y el registro de Resend.
   La aceptación del proveedor no demuestra entrega al buzón.

Para enviar a clientes hay que verificar un dominio en Resend, configurar su
remitente y cambiar `RESEND_MODO_DEMO=False`. Cambiar el destinatario demo no
redirige correos que ya estaban en cola; requieren revisión manual.

Cada comprobante se encola una vez por pago, junto con la transacción. Los avisos
se encolan junto con sus notificaciones. La red se usa después del commit.
Los fallos del proveedor no revierten pagos. Los comprobantes intentan enviarse
inmediatamente; Celery Beat procesa pendientes cada cinco minutos. El cron diario
existente de Vercel también procesa hasta diez pendientes después del commit.
En Vercel sin worker persistente, ejecutar `python manage.py procesar_correos`
para reintentar antes de 23 horas: el cron diario por sí solo no garantiza esa
ventana. No se agrega un cron frecuente incompatible con Vercel Hobby.

El backend limita sus aceptaciones a 90 en 24 horas y 2.700 en 31 días para dejar
margen al plan gratuito; otros envíos desde la cuenta también consumen cuota.
Los errores de red, HTTP 429 y HTTP 5xx se reintentan con espera creciente. Los
HTTP restantes requieren revisar la configuración. Se conserva la misma petición
y clave de idempotencia; tras 23 horas desde el primer intento se marca `revisar`
para evitar reenvíos fuera de la ventana de 24 horas de Resend. Antes de resolver
un resultado ambiguo, consultar el panel del proveedor.

Estados: `pendiente`, `fallido`, `revisar`, `aceptado`. Se guarda el identificador
de Resend, pero no se implementan webhooks de entrega o rebote. La cola contiene
correo, texto y adjuntos financieros; limitar el acceso a administradores y
aplicar la política de retención del gimnasio. No registra claves ni cuerpos de
error del proveedor. Bienvenida y recuperación de contraseña quedan fuera de
esta integración de comprobantes y cobros.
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

## Operación del demo de presentación

Habilitar `DEMO_HABILITADO=True` únicamente en el entorno de demostración.
`DEMO_CORREOS_CLIENTES=imasisc@ctpplatanares.ed.cr` identifica el cliente principal;
el reinicio también incluye las 99 cuentas sintéticas etiquetadas del simulacro.
`DEMO_CORREO_ADMINISTRADOR=dacunar@ctpplatanares.ed.cr` identifica
la cuenta existente que será propietaria de las rutinas. Reiniciar el backend al
cambiar estas variables. No se crean ni reemplazan cuentas mediante esta función.
Consultar [Demo](DEMO.md) antes de poblar o reiniciar. El reinicio elimina actividad
de esos clientes y debe utilizarse solo con datos de demostración.
El simulacro incluye 99 cuentas ficticias en `demo.invalid` y el cliente principal:
100 en total, con 10 atrasados, 5 inactivos y 85 al día. Los correos ficticios no
reciben comprobantes. `python manage.py reiniciar_simulacro` muestra la vista previa;
añadir `--yes` restaura las proporciones, el historial y el atraso inicial del
principal. Conserva el mismo QR y las contraseñas para repetir el recorrido
escaneo bloqueado → pago y comprobante → nuevo escaneo → asistencia → rutina.

Los correos de prueba requieren `RESEND_HABILITADO=True` y una lista explícita en
`DEMO_CORREOS_DESTINATARIOS` con los correos personales del grupo, separados por
comas. Se conserva `DEFAULT_FROM_EMAIL`. Las pruebas explícitas se envían al
destinatario seleccionado de esa lista; los demás correos conservan la redirección
de `RESEND_MODO_DEMO` hacia `RESEND_DESTINATARIO_DEMO`. La lista no amplía los permisos
del proveedor: con `onboarding@resend.dev`, Resend permite únicamente el destinatario
autorizado en su cuenta. Verificar aceptación en la cola y recepción en el buzón.
El reinicio y la carga de pagos simulados no envían comprobantes.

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
