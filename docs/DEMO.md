# Demo de presentación

Se usan dos cuentas existentes: cliente `imasisc@ctpplatanares.ed.cr` y administrador
`dacunar@ctpplatanares.ed.cr`. El login conserva las tarjetas desplegables con
los botones para usar y copiar credenciales: dacunar como administrador e imasisc
como cliente. Las claves demo visibles corresponden a estas cuentas de Pulso.
El reinicio conserva sus identidades y contraseñas.

## Preparar

En el entorno del backend, configurar y reiniciar el servicio:

```dotenv
DEMO_HABILITADO=True
DEMO_CORREOS_CLIENTES=imasisc@ctpplatanares.ed.cr
DEMO_CORREO_ADMINISTRADOR=dacunar@ctpplatanares.ed.cr
DEMO_CORREOS_DESTINATARIOS=imasisc@ctpplatanares.ed.cr,dacunar@ctpplatanares.ed.cr
```

Desde `gymhub`, `python manage.py poblar_demo` muestra los clientes seleccionados.
`python manage.py poblar_demo --yes` prepara 100 clientes: la cuenta principal
existente y 99 cuentas ficticias identificadas con el grupo
`clientes_sinteticos_simulacro` y correos `cliente.simulacroNNN@demo.invalid`.
Estas cuentas tienen contraseña inutilizable y no reciben correos. Si sus
identificadores están ocupados por una cuenta ajena, la operación se revierte.
Repetir la carga no duplica ejemplos ni revierte un recorrido ya realizado.

La base contiene 100 planes con tres bloques de cuatro ejercicios, nutrición,
mediciones, asistencias y sesiones históricas. Los datos sintéticos se insertan
por lotes. Las credenciales de las dos cuentas reales del grupo se conservan.

La distribución inicial es exactamente:

| Estado | Clientes | Porcentaje |
| --- | ---: | ---: |
| Al día y activos | 85 | 85% |
| Atrasados | 10 | 10% |
| Inactivos | 5 | 5% |

Los grupos son separados. Los atrasados tienen perfil activo, membresía vencida
hace siete días y un cargo `late`. Los inactivos tienen el perfil desactivado,
última asistencia hace 42 días y una alerta de seguimiento. Las membresías no
generan cargos futuros automáticamente y los pagos históricos son ficticios.

El cliente principal `imasisc@ctpplatanares.ed.cr` forma parte de los 10 atrasados.
Tiene 12 sesiones de tres bloques distintos en los últimos 28 días. La última
sesión corresponde al bloque C para que el siguiente entrenamiento sea A.

Agrega cuatro rutinas libres publicadas con cinco bloques y catorce prescripciones:
fuerza de cuerpo completo, intervalos y resistencia, movilidad y recuperación,
y una demostración rápida con fuerza y reloj. Incluyen instrucciones, series,
repeticiones o duración, descanso entre series y descanso entre ejercicios.
No agregan videos ni imágenes externas sin una fuente verificada.

## Reiniciar

**Flujo histórico de desarrollo, no parte del piloto público.** El panel ya no está montado en el dashboard y la acción web de reinicio siempre se rechaza. Para un entorno local de demostración sigue disponible
`python manage.py reiniciar_simulacro --yes` o
`python manage.py poblar_demo --reiniciar --yes`. Sin `--yes`, el comando solo
muestra la vista previa. Los comandos requieren `DEBUG=True` y
`DEMO_HABILITADO=True`; no deben ejecutarse contra los datos del piloto.

Elimina planes, sesiones y registros técnicos, asistencias, mediciones,
suscripciones y pagos, métodos de pago, seguimiento comercial, alertas, ausencias
justificadas, notificaciones del cliente, chats y tokens QR temporales de los
100 clientes del simulacro. Los reemplaza con los ejemplos anteriores: el
principal vuelve a estar atrasado, recupera su cargo pendiente y su siguiente
bloque es A. No deja una entrada ni sesión abiertas para hoy. También restaura
los 10 atrasados, los 5 inactivos y los 85 al día después de registrar pagos,
sesiones o asistencias durante una presentación.
Conserva cuentas, contraseñas, credenciales QR permanentes, otros clientes,
catálogos, clases y rutinas ajenas a los ejemplos. No restablece la configuración
global del gimnasio ni la bandeja de correos ya enviados. Los comprobantes todavía
pendientes de envío de los pagos eliminados se cancelan para evitar correos
obsoletos después del reinicio. La operación es
transaccional; un fallo revierte sus cambios. El reinicio web queda auditado.

## Recorrido

1. Iniciar sesión como `dacunar@ctpplatanares.ed.cr`, revisar los 100 clientes,
   los cobros atrasados y los perfiles inactivos.
2. Como `imasisc@ctpplatanares.ed.cr`, mostrar el QR y el historial del último mes.
3. Escanear su QR desde administración. La entrada se bloquea por siete días
   de atraso y se abre el cobro del cliente. No usar una excepción comercial.
4. Registrar el cargo pendiente con la opción de pagar y activar la membresía.
   Se genera el comprobante y se encola el correo para `imasisc@ctpplatanares.ed.cr`
   con el remitente actual. El perfil del cliente queda habilitado.
5. Volver al escáner y leer el mismo QR para registrar la asistencia de hoy.
   Una segunda lectura reutiliza esa entrada. El cliente puede abrir su rutina
   e iniciar el bloque A. Confirmar series, omitir una serie o finalizar antes.
6. Elegir la rutina libre **Demostración rápida** para mostrar fuerza y tiempo
   con descansos cortos. La rutina libre no modifica el avance del plan.
7. Revisar el comprobante recibido en la bandeja del cliente y su estado en
   administración. La carga y el reinicio no envían mensajes; registrar el pago
   durante la demostración sí utiliza el flujo normal de correo.
8. En **Más → Ajustes**, pulsar **Reiniciar simulacro** y repetir desde el escaneo bloqueado.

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

El estado inicial del cliente principal conserva el ejemplo recurrente: seis meses
de antigüedad, 27 mediciones (peso, estatura de 168 cm y composición corporal),
tres programas de gimnasio finalizados, 84 sesiones, 79 asistencias y 466 registros
técnicos de series, repeticiones, carga y RPE. Los datos son ficticios y se
reconstruyen al reiniciar, junto con la rutina activa base y el escenario de cobro.
La confirmación web es un modal; no solicita escribir frases.


### Demostrar el comprobante y el seguimiento

En Pagos, abre un cobro real del cliente y registra únicamente el pago recibido. Al confirmarlo se envía el PDF al correo de ese cliente. Si ya está pagado, usa **Enviar correo** en el historial para mostrar el envío sin registrar otro pago. Comprueba el correo y el adjunto en la bandeja del cliente, y la entrega en Resend. En el asistente, abre **Contactar clientes para regresar** para mostrar teléfonos, correos y accesos de contacto. Los datos ficticios se identifican como demostración.
