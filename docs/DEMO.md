# Demo de presentación

Se usan dos cuentas existentes: cliente `imasisc@ctpplatanares.ed.cr` y administrador
`dacunar@ctpplatanares.ed.cr`. Sus identidades y contraseñas se conservan.

## Preparar

En el entorno del backend, configurar y reiniciar el servicio:

```dotenv
DEMO_HABILITADO=True
DEMO_CORREOS_CLIENTES=imasisc@ctpplatanares.ed.cr
DEMO_CORREO_ADMINISTRADOR=dacunar@ctpplatanares.ed.cr
DEMO_CORREOS_DESTINATARIOS=imasisc@ctpplatanares.ed.cr,dacunar@ctpplatanares.ed.cr
```

Desde `gymhub`, `python manage.py poblar_demo` muestra los clientes seleccionados.
`python manage.py poblar_demo --yes` completa perfiles, un plan activo con tres
bloques de cuatro ejercicios, nutrición, dos mediciones, dos sesiones históricas
y una membresía pagada ficticia sin renovación automática. Archiva otros planes
activos y cancela membresías operativas previas de ese cliente conservando su
historial. No elimina cuentas. Repetir la carga no duplica sus ejemplos.

Agrega cuatro rutinas libres publicadas con cinco bloques y catorce prescripciones:
fuerza de cuerpo completo, intervalos y resistencia, movilidad y recuperación,
y una demostración rápida con fuerza y reloj. Incluyen instrucciones, series,
repeticiones o duración, descanso entre series y descanso entre ejercicios.
No agregan videos ni imágenes externas sin una fuente verificada.

## Reiniciar

En Inicio de administración, **Reiniciar demo** muestra el alcance y requiere
escribir `REINICIAR DEMO`. También está disponible
`python manage.py poblar_demo --reiniciar --yes`.

Elimina planes, sesiones y registros técnicos, asistencias, mediciones,
suscripciones y pagos, métodos de pago, seguimiento comercial, alertas, ausencias
justificadas, notificaciones del cliente, chats y tokens QR temporales de los
clientes configurados. Los reemplaza con los ejemplos anteriores y restablece el
avance al primer bloque. No deja una entrada ni sesión abiertas para hoy.
Conserva cuentas, contraseñas, credenciales QR permanentes, otros clientes,
catálogos, clases y rutinas ajenas a los ejemplos. No restablece la configuración
global del gimnasio ni la bandeja de correos ya enviados. La operación es
transaccional; un fallo revierte sus cambios. El reinicio web queda auditado.

## Recorrido

1. Mostrar clientes, membresía pagada, mediciones, historial y nutrición.
2. Registrar la entrada de hoy con QR o desde administración.
3. Iniciar el siguiente bloque del plan; confirmar series, omitir una serie,
   seguir el reloj de plancha y finalizar anticipadamente con confirmación.
4. Elegir la rutina libre **Demostración rápida** para mostrar fuerza y tiempo
   con descansos cortos. La rutina libre no modifica el avance del plan.
5. Mostrar la creación y asignación de rutinas, y el registro técnico del instructor.
6. Enviar un correo de prueba desde Inicio, seleccionando un correo personal del grupo y pulsando
   **Enviar correo de prueba**. La carga y el reinicio no envían mensajes.
7. Reiniciar para repetir la presentación.

## Correo

Se mantiene el remitente actual (`DEFAULT_FROM_EMAIL`) y se utiliza la cola y los
límites de Resend existentes. Los destinatarios indicados por el grupo son
`imasisc@ctpplatanares.ed.cr` y `dacunar@ctpplatanares.ed.cr`, configurados en
`DEMO_CORREOS_DESTINATARIOS`, separados por comas. Esta lista es independiente de
los correos de acceso del cliente y el administrador demo. La acción de prueba admite
solo esos destinatarios y requiere permisos administrativos. Un estado 202
significa encolado; verificar la recepción en entrada/spam y el estado del proveedor.

Las pruebas explícitas conservan el destinatario seleccionado de esa lista incluso
con `RESEND_MODO_DEMO=True`. Los comprobantes y otros correos conservan la redirección
a `RESEND_DESTINATARIO_DEMO`; no cambia la configuración general del proveedor.
Mantener `RESEND_HABILITADO=True` y la clave en el entorno privado. La lista de
destinatarios no amplía permisos de Resend: si el remitente sigue siendo
`onboarding@resend.dev`, el proveedor limita el envío al correo autorizado en su
cuenta. Un rechazo queda registrado en la cola; no implica entrega al grupo.
No cambiar el remitente ni salir de modo demo automáticamente.

Los comandos antiguos `restablecer_demo` y `seed_data --clear` tienen otro alcance:
no utilizarlos para restablecer estas dos cuentas.
