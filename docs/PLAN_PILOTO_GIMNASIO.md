# Plan de piloto de Pulso para Pitbull Gym

Documento de trabajo. Las cantidades y metas son propuestas para validar con el gimnasio, no capacidades certificadas ni funciones ya implementadas.

## Comprobación aislada — 17 de diciembre de 2026

- Se conservó `admin@gymhub.com` como acceso técnico de emergencia y se rotó su contraseña después de ensayar el procedimiento en una restauración aislada y crear un respaldo nuevo. La clave nueva se comprobó contra la cuenta en producción sin imprimirla; se revocó el token de renovación existente y la cuenta del dueño permaneció activa y administradora. La contraseña se entregó únicamente en un archivo local ignorado por Git con permisos `600`, dentro de un directorio `700`; debe trasladarse a un gestor de contraseñas y retirarse el archivo local después. Los tokens de acceso ya emitidos pueden seguir válidos hasta su vencimiento de 60 minutos.
- Se restauró en PostgreSQL 17 aislado y sin red el respaldo privado creado antes del último cambio de plantillas, limitado al esquema `public`: 122 usuarios, 142 registros de cobro, 116 planes y 314 asistencias presentes en la copia. Esto verifica que el archivo permite recuperar esas tablas, no una restauración integral de Supabase ni los archivos multimedia.
- La auditoría de cuentas anteriores encontró `trainer1@gymhub.com` inactivo y `member1@gymhub.com` todavía activo. Tras el respaldo y la comprobación de identidad y rol, se desactivó únicamente `member1`; sus registros se conservaron y la lectura posterior confirmó ambos accesos demo desactivados. `admin@gymhub.com` sigue como superusuario técnico activo; la cuenta del dueño está activa y es administradora, pero no superusuaria. No se retiró el acceso técnico sin establecer primero otro mecanismo seguro de recuperación.
- La lectura de producción posterior al simulacro encontró 99 cuentas sintéticas anteriores inactivas y ninguna activa; la muestra nueva conserva tres entrenadores, diez clientes ficticios, cuatro rutinas activas, cuatro cobros pagados y cinco pendientes. El plan personal de Derian permanece publicado. El panel de reinicio no está montado en el dashboard y su acción web devuelve denegación.
- Antes de cambiar disponibilidad, ninguna rutina no demo estaba disponible para la biblioteca libre del cliente. Las cuatro plantillas antiguas `[DEMO]` sí lo estaban y ningún plan activo dependía de ellas. Tras respaldo privado y verificación de cuatro nombres exactos, se cambió únicamente `disponible_clientes` a `false` en esas cuatro; se preservaron las plantillas, planes, cobros y asistencias. La lectura posterior confirmó las cuatro en `false` y las cuentas y cobros de muestra sin variación. No se habilitó una rutina genérica sin revisión del entrenador.
- Los comandos manuales `seed_data --clear`, `restablecer_demo --yes` y `reiniciar_simulacro --yes` se restringieron en el código a `DEBUG=True` junto con `DEMO_HABILITADO=True`; 22 pruebas dirigidas pasaron. El backend con esta protección se desplegó en producción sin migraciones ni despliegue del frontend; la comprobación pública de frontend, backend, base, caché y rewrites pasó. El valor efectivo cifrado de `DEMO_HABILITADO` en Vercel no se pudo leer con la consulta disponible y sigue pendiente de confirmación operativa.
- Se restauró una copia privada del esquema `public` en PostgreSQL 17 temporal, sin conexión de red, y se sirvió el backend con dos procesos Gunicorn y cuatro hilos por proceso. No se enviaron solicitudes de carga a producción ni se registraron pagos o asistencias. La copia no incluye la extensión `supabase_vault`, medios ni los últimos ajustes del plan personal.
- Con cuatro cuentas ficticias de cliente, tres de entrenador y una de dueño, las rutas de planes, clientes asignados y resumen administrativo respondieron 200 en el control inicial. A 1, 5 y 10 clientes virtuales más tres operadores, cinco rondas devolvieron 20/20, 40/40 y 65/65 respuestas 200, respectivamente. Las latencias p95 medidas fueron 49, 76 y 169 ms.
- La primera corrida de 20 clientes virtuales reutilizó cuatro cuentas de cliente en cinco rondas: obtuvo 98 respuestas 200 y 17 respuestas 429 de 115. La configuración limita a 30 solicitudes por minuto por usuario; este ensayo agotó el cupo de algunas cuentas, por lo que no se debe presentar como fallo de capacidad del servidor ni aumentar el límite sin evidencia.
- Tras reiniciar únicamente el backend temporal, se repitió el escenario de 20 clientes virtuales y tres operadores durante tres rondas: **69/69 respuestas 200**, mediana 167 ms y p95 229 ms. Los clientes virtuales siguieron reutilizando cuatro cuentas; no representa 20 identidades distintas ni escrituras simultáneas, y no certifica capacidad de la infraestructura pública. Antes del piloto real faltan una prueba de flujos completos de QR, cobro y guía con sesiones legítimas, una medición de carga representativa en preproducción y la recuperación íntegra de medios.
- La página pública de ingreso carga, pero permanece sin sesión. No se probó la reproducción integrada de los dos videos desde la guía del cliente ni las pantallas de dueño y entrenadores en producción. No se creó un pago real para forzar el acceso de Derian.
- Una lectura de solo lectura del plan personal activo y de la plantilla compartida, seguida de solicitudes HTTP a sus referencias, confirmó **38/38 enlaces de imagen o video del plan personal** y **17/17 de la plantilla** con respuesta satisfactoria. Esto verifica disponibilidad de enlaces, no calidad visual, correspondencia técnica de cada demostración ni reproducción dentro de la guía. La cabecera pública `Referrer-Policy: strict-origin-when-cross-origin` y la política `frame-src` permiten intentar el iframe de YouTube, pero el recorrido autenticado sigue pendiente.

## Actualización verificada — 16 de diciembre de 2026

Esta actualización prevalece sobre las reglas y resultados históricos posteriores:

- El commit `3ea7c48` está desplegado. Un QR bloqueado por membresía puede registrar la asistencia al confirmar un pago que activa la membresía, siempre que el escaneo sea del mismo día y tenga como máximo 15 minutos. Sin intento válido se requiere volver a escanear; una salida registrada no se reabre. No se ha hecho una prueba integral interactiva con pago en producción.
- La suite completa de backend pasó con 550 pruebas; también pasaron las pruebas dirigidas de interfaz y la compilación. El recorrido QR, pago y entrenamiento se verificó en una copia PostgreSQL aislada. No equivale a una prueba de carga.
- El respaldo privado anterior al último despliegue se restauró en PostgreSQL 17 aislado y sin red, limitado al esquema `public`; se pudieron consultar migraciones, perfiles y pagos. La restauración completa falló porque PostgreSQL local no dispone de la extensión `supabase_vault`. Siguen pendientes la recuperación de medios y una restauración integral compatible con Supabase; no se alteró la base de producción.
- Una consulta de solo lectura confirmó tres entrenadores y diez clientes ficticios activos, cuatro planes activos de muestra y nueve cobros ficticios (cuatro pagados y cinco pendientes). No son pagos reales.
- La consulta inicial encontró para Derian un borrador de cuatro días, 38 ejercicios y 36 entradas con imagen. Más abajo se documenta la publicación posterior. La membresía personal de ₡12.500 iniciada el 10 de diciembre tiene un cobro vencido y ningún pago registrado; publicar la rutina no cambió esa situación.
- En la consulta inicial, las dos entradas sin imagen, video ni catálogo eran **curl de pierna** del martes y **máquina de abdominales ABS FIT PRO** del miércoles. Posteriormente se agregaron videos a ambas entradas; la reproducción integrada en el navegador del cliente sigue pendiente de comprobar.
- El inicio de sesión público responde, pero todavía falta ensayar en producción las pantallas y el recorrido integral de las tres funciones con cuentas de muestra. No se ha establecido una capacidad máxima de usuarios.
- El 16 de diciembre se añadió al borrador personal el video de NASM para **curl de pierna sentado**, tras ensayarlo en una restauración PostgreSQL aislada y crear un respaldo reciente. El comando dejó el plan en `draft`; la comprobación posterior confirmó 38 ejercicios, ningún pago personal y el cobro vencido intacto.
- Revisión posterior: la fotografía del equipo de Fitbarz y la miniatura del video oficial muestran la plataforma de rodillas; la descripción «asiento» se refería al apoyo, no demuestra una variante sentada. Se asoció el video oficial tras ensayo aislado y respaldo. Una consulta de solo lectura confirmó **38 de 38 ejercicios con imagen o video**, incluidos los dos videos agregados. El plan aún no estaba publicado al momento de esa comprobación.
- Se detectó que la publicación normal de un plan exigía membresía pagada, aunque el entrenamiento ya comprueba pago y asistencia por separado. El ajuste limitado permite publicar la prescripción de un perfil activo sin crear pagos ni permitir que el cliente entrene antes de cumplir ambas condiciones. Pasaron 23 pruebas dirigidas de roles, publicación y flujo piloto.
- El ajuste se publicó en el backend y la comprobación de servicios públicos pasó. La rutina personal se publicó mediante la acción normal de la API, tras ensayo en copia aislada y respaldo. La lectura posterior confirma plan `active`, cuatro días, 38 ejercicios, 38 referencias visuales o videos, **cero pagos personales**, un cobro vencido y ninguna rutina personal en borrador. El ejercicio sigue sujeto a pago y asistencia; falta verificar el recorrido interactivo con la cuenta real y sin simular un pago.
- Se corrigió la etiqueta temporal del plan activo a **Rutina personal de Derian**, con auditoría y sin alterar su prescripción. La lectura posterior volvió a confirmar 38 de 38 referencias y ambos videos.

### Referencias de video investigadas

- Curl de pierna sentado: se asoció [NASM — Seated Leg Curl](https://www.youtube.com/watch?v=_2Kd0d-JEUM) al borrador. [Vitar Club — Curl femoral sentado](https://www.youtube.com/watch?v=POgzKaM92X4) permanece como alternativa. La aplicación muestra un enlace externo a YouTube si el reproductor integrado falla; no se ha comprobado que la reproducción integrada funcione en el navegador del cliente.
- ABS FIT PRO: se asoció al borrador el [video oficial enlazado por Fitbarz](https://www.youtube.com/watch?v=Ev8mPMMPM3A). La [ficha y foto del equipo](https://fitbarz.com.gt/producto/maquina-de-abdomen-abs-fit-pro/) muestran el apoyo para las rodillas confirmado por Derian. La reproducción integrada en el navegador del cliente aún no se ha comprobado; la guía también ofrece abrirlo en YouTube.

## Estado vigente — 14 de diciembre de 2026

Esta sección prevalece sobre los estados históricos que aparecen más abajo:

- El backend y el frontend se publicaron en la dirección actual de Pulso; la comprobación de conexión indicó que frontend, backend, base, caché y rewrites responden. La cuenta de administración inició sesión y exige cambiar la contraseña temporal antes de usar el panel.
- Se desactivaron de forma reversible las 99 cuentas sintéticas del simulacro anterior; sus planes, pagos y asistencias se conservaron. La cuenta técnica anterior no se modificó.
- Se crearon en producción tres entrenadores y diez clientes ficticios, con nueve cobros identificados como muestra. Los entrenadores tienen claves temporales privadas y requieren cambiarlas; se comprobó el inicio de sesión de uno de ellos. No se registraron pagos reales.
- Cuatro clientes ficticios con membresía vigente tienen publicada la plantilla `Gimnasio · Empuje, tirón y piernas`: 17 ejercicios por plan. Se verificaron cuatro planes y 68 ejercicios, sin crear asistencias ni modificar los nueve cobros. Las 17 referencias respondieron a una comprobación HTTP, que no sustituye una revisión visual de su contenido.
- Se habilitó una única cuenta ficticia de cliente con membresía vigente y plan activo mediante una contraseña temporal privada; el ingreso devolvió HTTP 200 y exige cambiarla. Las otras nueve cuentas ficticias de cliente no se habilitaron con contraseña. La operación no creó pagos ni asistencias.
- La cuenta personal de Derian se creó en producción. La membresía de ₡12.500 empieza el 10 de diciembre de 2026; el 15 de diciembre la lectura de producción encontró un cobro vencido (`late`) con fecha del 10 de diciembre y ningún pago realizado. El ingreso se verificó y exige cambiar la contraseña temporal. Los correos automáticos de cobro se suspendieron durante la preparación.
- La rutina personal está en producción como borrador privado: cuatro días y 38 ejercicios. Una comparación de solo lectura verificó orden, series, repeticiones o tiempos, cargas, unidades, descansos y notas contra la transcripción. Tiene 36 referencias de imagen provisionales y 2 entradas sin referencia; aún no se ha publicado ni está disponible para entrenar.
- Las protecciones para separar importes ficticios y evitar notificaciones automáticas de los perfiles identificados están publicadas. Quedan pendientes la verificación funcional de los paneles después del cambio de contraseña, la recuperación de archivos multimedia, el ensayo de capacidad y la revisión de cualquier dato ficticio no identificado.
- La última suite completa del backend terminó con 532 pruebas aprobadas y dos fallidas por expectativas anteriores a la nueva regla de asistencia. Las dos se ajustaron y pasaron en una ejecución dirigida posterior; el ensayo de rendimiento del reinicio antiguo también pasó en esa ejecución. No se ha vuelto a ejecutar la suite completa después de esos ajustes.
- Se revisaron visualmente las referencias del borrador; representan los ejercicios de forma general. Tras confirmar variantes, se agregaron imágenes de extensión tras nuca en polea, elevación de piernas en el suelo y sentadilla con barra sobre la espalda. El curl sentado y la máquina ABS FIT PRO están confirmados, pero todavía requieren una referencia adecuada. Se añadieron ilustraciones generadas para la elevación de talón en máquina Smith y el pullover en polea con cuerda, con el agarre confirmado por Derian. Los recursos públicos respondieron HTTP 200. Las operaciones se ensayaron en una copia restaurada, sin modificar el cobro ni publicar el plan.
- Se añadió una imagen genérica de apertura inversa en máquina para las dos entradas de hombro posterior. Tras un ensayo en copia restaurada, se verificaron entonces 33 referencias y se confirmó que la prescripción y el cobro no cambiaron.
- Se añadió una ilustración genérica de press inclinado en máquina a las dos entradas correspondientes. El recurso publicado respondió HTTP 200 y la operación se ensayó en una copia restaurada; la prescripción y el cobro no cambiaron. Las 256 pruebas de frontend pasaron mediante ejecución directa de Vitest; el comando npm habitual encontró un problema de permisos local.
- El análisis estático del frontend detectó tres errores y trece advertencias; se corrigieron las dependencias de efectos, referencias no utilizadas y la ubicación de una función compartida. Tras los cambios pasaron ESLint, la comprobación TypeScript y las 256 pruebas de frontend. La compilación remota y el deploy finalizaron; la comprobación pública de salud devolvió estado correcto para base y caché.
- Una lectura en producción confirmó tres entrenadores ficticios, diez clientes ficticios, cuatro planes activos de muestra y nueve cobros ficticios. Cuatro plantillas antiguas con el prefijo `[DEMO]` siguen activas y disponibles para clientes; Derian confirmó que desea conservarlas como ejemplos.
- Una prueba aislada con 300 clientes ficticios comprobó que el listado administrativo conserva como máximo tres consultas al solicitar páginas de 5, 20 y 100 clientes. No mide tiempos reales, concurrencia, capacidad de infraestructura ni equivale a una prueba de carga.
- Derian confirmó que usa la máquina ABS FIT PRO de rodillas. El fabricante enlaza un video de su producto: abierto directamente el reproductor devolvió error 153; al enviar el referente de Pulso se identificó el video correcto, pero no se confirmó su reproducción. El video no se ha asociado al borrador. La prueba aislada del comando preparado pasó y el cambio se ensayó en una copia restaurada; todavía falta validar la reproducción antes de aplicarlo.
- Derian indicó que, después de pagar, se debe escanear nuevamente el QR para registrar la asistencia antes de entrenar. El cambio se publicó en frontend y backend: se requiere membresía vigente y entrada abierta del día; los permisos históricos de pago se conservan, pero ya no las sustituyen. El pago que activa membresía lleva al escáner en administración y lo abre en recepción de entrenador. El flujo se ensayó con datos sintéticos en una restauración PostgreSQL sin red y el despliegue pasó la comprobación de salud. Falta una verificación interactiva completa en producción con una cuenta de muestra.
- Una prueba de interfaz verificó que, mientras la pantalla de entrenamiento está abierta y bloqueada, al confirmar la asistencia en el servidor se muestra el acceso automáticamente en el siguiente sondeo de cinco segundos. La prueba usa respuestas simuladas y no reemplaza el ensayo integral en producción.

## Orden de ejecución del piloto

1. **Estabilizar y validar:** ejecutar la suite completa, investigar cada fallo y comprobar por separado pagos, acceso, asistencia, rutinas y permisos. Las pruebas específicas aprobadas no sustituyen la suite general.
2. **Preparar los entornos:** conservar los datos existentes, comprobar respaldos mediante una restauración aislada y definir con el gimnasio el entorno que se usará para el piloto. Verificar la desactivación del reinicio demo y proteger los accesos antes de incorporar datos reales.
3. **Completar las funciones del personal:** validar una cuenta de dueño y tres de entrenador, atención de recepción y registro de pagos, separación de reportes financieros y acceso a rutinas individuales. El catálogo y las plantillas se comparten sin exponer historiales ajenos.
4. **Preparar datos:** comprobar en entorno aislado casos ficticios de pagos, fechas y estados distintos. La membresía de Derian es de ₡12.500 el día 10; no aplicar esas condiciones automáticamente a otras personas. Revisar las demostraciones antes de cargar su rutina.
5. **Ensayar la operación:** comprobar pago, asistencia, acceso y avance de rutina; hacer pruebas de duplicación de pagos y entradas, pérdida de conexión y restauración. Medir capacidad con hasta 20 clientes virtuales y tres personas de recepción en un entorno aislado.
6. **Puesta en marcha gradual:** acordar responsables, fecha y alcance con el gimnasio. Propuesta inicial de 10 voluntarios durante la primera semana, con crecimiento sujeto a resultados y aprobación del gimnasio. No se ha certificado una capacidad ni se ha iniciado el piloto real.

Estado previo: inicialmente las cuentas y el cobro personal, la rutina en borrador y los casos ficticios se prepararon solo en la base local aislada. La situación actual de la muestra se detalla en la sección de estado vigente.

El 10 de diciembre se levantó una copia de desarrollo en `http://localhost:13000`, enlazada exclusivamente a la base local aislada y publicada solo en la interfaz de bucle local. Se verificaron el proxy y el inicio de sesión del administrador y de un entrenador ficticio; ambos exigen cambiar la contraseña. Esta copia depende de contenedores temporales y no es la versión pública ni un ensayo de capacidad. Las credenciales se guardan en el directorio privado del backend, no en esta documentación.

### Estado de validación — 8 de diciembre de 2026

- La compilación de frontend pasó. La suite completa de backend terminó con 466 pruebas aprobadas y 29 fallidas; no se debe tratar el resultado como una validación integral aprobada. Los fallos incluyen pruebas del reinicio demo deshabilitado y otras de roles, acceso, rutinas y progreso que requieren clasificación individual.
- Posteriormente se corrigieron seis expectativas de esas pruebas y se verificaron individualmente: borrador sin membresía, motivo de asistencia requerida, protección del historial de plantillas, conservación de máquinas y dos permisos financieros con cuentas que realmente tienen rol de entrenador. El total de fallos de la suite completa aún no se ha recalculado.
- Una ejecución específica posterior de roles de entrenador, flujo del piloto, acceso, cobro mensual y preparación de casos ficticios obtuvo 34 pruebas aprobadas. Esto no resuelve ni sustituye los fallos de la suite completa.
- Se corrigió localmente el alcance de lectura de perfiles y vínculos nutricionales: un entrenador consulta únicamente los de clientes asignados. La prueba cubre listas, acceso directo, otro cliente y administración; falta desplegar y verificar el resto de rutas sensibles.
- El conteo de clientes en plantillas compartidas se limita a los clientes asignados al entrenador; el dueño ve el total. Una prueba adicional verificó que un entrenador no puede abrir por identificador los planes, días, ejercicios, sesiones ni registros de progreso de clientes asignados a otra persona.
- Se creó un respaldo privado de la base PostgreSQL actual y se restauró el esquema `public` en PostgreSQL 17 sin red. La restauración permitió consultar migraciones, perfiles y registros de pagos. No se ha comprobado la recuperación de archivos multimedia, otros esquemas ni el funcionamiento integral de la aplicación restaurada.
- La base de pruebas local aislada no es la base publicada. No se han cargado en producción las cuentas ni la rutina personal preparadas localmente; los clientes y entrenadores de muestra tienen contraseñas inutilizables.
- Bloqueantes antes de publicar: completar las pruebas de roles reales y aislamiento de datos, revisar las otras fallas no relacionadas con el simulacro, revisar las demostraciones, completar las verificaciones del respaldo y preparar una carga para producción que preserve los datos existentes.

### Avance de seguridad — 10 de diciembre de 2026

- Se verificó un respaldo privado adicional de la base por estructura; ese archivo reciente todavía no se ha restaurado. A continuación se desactivó la cuenta de entrenador del simulacro `trainer1@gymhub.com`, conservando sus datos y relaciones. La cuenta del dueño sigue activa y su ingreso público respondió HTTP 200. Permanecen 99 perfiles identificados por el dominio del simulacro: no se borraron, pues todavía se deben revisar sus dependencias. También permanece un superusuario anterior cuya titularidad no se ha confirmado.
- Se corrigió localmente la conversión de cargas en libras al crear o editar ejercicios desde la interfaz del entrenador: la API recibe kilogramos y conserva la unidad elegida para mostrarlos. Esta corrección aún requiere publicación.
- La última suite completa del backend obtuvo 496 pruebas aprobadas y 9 fallidas. Los fallos corresponden a pruebas del reinicio del simulacro deshabilitado; se deben adaptar conservando la cobertura de seguridad antes de considerar la suite aprobada. Las siete pruebas de la pantalla de rutinas del entrenador pasaron, incluidas las conversiones de carga.
- El 12 de diciembre se adaptaron las pruebas del reinicio para comprobar que la ruta HTTP esté bloqueada y mantener las verificaciones del servicio aislado, incluidas transacciones y protección de datos ajenos. En la ejecución dirigida hubo 12 aprobadas y una fallida: la prueba de rendimiento del servicio antiguo midió 452 consultas frente al límite de menos de 450. La suite completa aún no se ha repetido después de esta adaptación.
- Una ejecución dirigida de acceso, cobros, privacidad, preparación local y protección del reinicio pasó 33 pruebas. El respaldo privado del 10 de diciembre se restauró en PostgreSQL 17 sin red: el esquema `public` se restauró sin errores y se consultaron las tablas de usuarios y pagos. Esto no verifica los archivos multimedia ni una recuperación integral de la aplicación.
- Una consulta de solo lectura identificó 99 perfiles del simulacro mediante grupo, dominio y nombre; tienen 99 planes, 198 asistencias y 108 registros de pago asociados. No se han eliminado y deben tratarse como ficticios al planear la muestra.
- Los 99 están asignados al administrador demo ya desactivado. No se encontraron sesiones de clientes ajenos en planes sintéticos ni sesiones sintéticas en planes ajenos; estas dos comprobaciones no cubren todas las relaciones y no autorizan por sí solas un borrado por cascada.
- La suite completa posterior obtuvo 504 pruebas aprobadas y una fallida: únicamente la prueba de rendimiento del reinicio antiguo, con 452 consultas frente al límite de menos de 450. La ruta web de reinicio permanece bloqueada; no se ha certificado el rendimiento del producto ni se han desplegado los cambios.
- Se preparó el comando de auditoría `previsualizar_muestra_publica`: cuenta colisiones y relaciones sin cambiar datos, y en PostgreSQL usa una transacción de solo lectura y cierra la conexión. Una ejecución en la base pública confirmó dueño activo, ninguna cuenta con el correo de Derian, ningún identificador ficticio ocupado y 99 perfiles antiguos; la auditoría no es una herramienta de carga ni una autorización para borrar.
- La creación de casos ficticios se separó en una función transaccional reutilizable, conservando la restricción del comando existente a la base local aislada; ahora también rechaza correos que colisionen sin distinguir mayúsculas. No se habilitó una carga pública. El resumen administrativo suma pagos con estado `paid` sin separar registros ficticios, de modo que añadir los casos pagados a la base pública contaminaría la cifra de ingresos mostrada. Debe existir una separación verificable antes de cargar esos pagos.
- Posteriormente se corrigieron localmente los cálculos monetarios de los resúmenes administrativos, el gráfico de ingresos y la exportación CSV para excluir perfiles ficticios identificados inequívocamente por las herramientas existentes. La atención individual conserva los pagos. El panel local muestra por separado el total mensual ficticio y lo etiqueta como muestra; la identificación no cubre datos ficticios ajenos a esos patrones y la corrección no está desplegada.
- Las tareas automáticas locales de recordatorios, pagos vencidos, alertas de membresía y generación de alertas de inactividad omiten los perfiles ficticios identificados, para no enviarles correos ni producir avisos administrativos que parezcan reales. Esta protección no cubre identificadores desconocidos ni está publicada.
- Se preparó `preparar_muestra_publica`, con vista previa, detección de colisiones, transacción y claves temporales en archivo privado; exige verificar previamente las protecciones publicadas y no borra registros. La bandera correspondiente es una afirmación del operador, no una comprobación automática del despliegue. En una restauración PostgreSQL 17 sin red, el ensayo creó 3 entrenadores, 10 clientes y 9 cobros: el total de usuarios pasó de 108 a 121 y el de pagos de 132 a 141. Una segunda ejecución rechazó la colisión. El ensayo y sus claves eran temporales; no se han creado esas cuentas en la base pública.
- La carga registra una auditoría asociada al administrador y exige cambio de contraseña a los entrenadores ficticios. No crea la cuenta ni la rutina personal de Derian; estas se preparan por separado y la fecha del primer período sigue sin confirmar.
- Se preparó también `preparar_cliente_personal_publico`, que requiere indicar explícitamente el correo, el importe y una fecha inicial día 10; para Derian el importe acordado es ₡12.500. Crea un cobro pendiente, pero no registra pagos, y carga la rutina solo como borrador sin medios. En PostgreSQL aislado se ensayó con una fecha ficticia de prueba: una cuenta, cuatro días, 38 ejercicios y cero pagos realizados. No se ha ejecutado contra producción ni se ha decidido la fecha real del primer período.
- El 12 de diciembre se creó un respaldo actualizado y se restauró el esquema `public` en PostgreSQL aislado. Se ensayó la desactivación de los 99 perfiles sintéticos sin borrar su historial y luego se aplicó en la base pública: se desactivaron 99 cuentas y 94 perfiles que estaban activos; 5 perfiles ya estaban inactivos. Se registraron los identificadores cuyo estado cambió para una eventual recuperación. Una consulta posterior verificó cero cuentas y perfiles sintéticos activos y conservó el conteo de 99 planes, 198 asistencias y 108 pagos asociados. El dueño volvió a ingresar con HTTP 200. No se retiró la cuenta técnica ni se borraron registros.
- Se corrigió localmente el cálculo de antigüedad de asistencia, sesiones y progreso para usar la fecha local. Las pruebas dirigidas de esta corrección, del agente administrativo, del simulacro y del retiro reversible pasaron 15 pruebas. La suite completa posterior obtuvo 516 aprobadas y una fallida: el límite de consultas del reinicio antiguo (452 frente a menos de 450). Esa ejecución comenzó antes de incorporar la preparación de la cuenta personal, que se verificó aparte con seis pruebas dirigidas.
- Las vistas previas remotas de frontend y backend compilaron. La del backend se construyó con una dirección de base de datos ficticia para no conectar la vista previa a producción; esto no valida su funcionamiento conectado. Se excluyó el directorio privado del empaquetado. Los pagos de muestra de clientes retirados ya no aparecen como muestra activa ni se suman a ingresos reales; la corrección fue verificada con 12 pruebas dirigidas.
- Se comprobó que el acceso administrativo demo publicado permitía iniciar sesión. Se creó una cuenta de dueño con contraseña temporal privada y se comprobó el ingreso público antes y después de retirar el acceso demo.
- La cuenta administrativa demo se desactivó sin borrar su identidad ni sus registros; se registró la acción. El inicio de sesión con ese acceso devuelve 401. La pantalla publicada todavía puede mostrar el botón demo hasta actualizar la interfaz. No se han revisado todas las demás cuentas administrativas ni se ha probado la revocación de sesiones previas.
- Se tomó un respaldo privado actualizado de la base y se restauró su esquema `public` en PostgreSQL aislado. La recuperación de medios y la validación integral restaurada siguen pendientes.
- El 10 de diciembre se ejecutó la revisión de migraciones sobre otra restauración aislada del respaldo: no había migraciones pendientes y la auditoría informó 55 modelos y 60 tablas coherentes. Esto no constituye una validación del comportamiento de la aplicación ni aplica cambios a la base pública.
- Se actualizaron y ejecutaron pruebas con cuentas de rol entrenador real: nueve pruebas de privacidad y clientes asignados, dos de permisos de progreso y una del resumen financiero administrativo pasaron. El total de fallos de la suite completa todavía no se ha recalculado después de estos cambios.
- Una ejecución conjunta posterior de recepción, reportes, clientes asignados, progreso y resumen administrativo pasó 25 pruebas. Las comprobaciones de recepción y permisos usan cuentas de entrenador reales; las pruebas de la suite completa aún deben repetirse.
- La suite completa más reciente terminó con 477 pruebas aprobadas y 23 fallidas. Algunas corresponden a expectativas del simulacro deshabilitado y otras a roles y flujos que requieren revisión; el resultado no autoriza a considerarla aprobada.
- Los clientes y entrenadores ficticios, la membresía y la rutina personal continúan únicamente en la base local aislada. Las herramientas de preparación del dueño y retiro del demo son cambios locales aún sin desplegar.

La versión local bloquea la operación HTTP de reinicio del simulacro incluso si la configuración demo estuviera activa. El código existente y sus datos no se eliminan automáticamente; este cambio no afecta la versión publicada hasta que se despliegue.

## Preparación local posterior

En la base local aislada y persistente se crearon las cuentas autorizadas de administración y cliente; la cuenta administrativa es responsable provisional. Se configuró una membresía mensual de ₡12.500 con primer cobro el 10 de diciembre de 2026 y ciclo fijo el día 10. El cobro figura pendiente, no existe pago confirmado y el cliente no tiene acceso de entrenamiento mientras no cumpla las reglas de membresía. Las credenciales iniciales se guardan en un archivo privado local y exigen cambio. Esta preparación no se ha publicado ni ha creado esas cuentas en producción.

La rutina personal se cargó como borrador privado únicamente en la base local aislada. Veintiséis de las 38 entradas cuentan con ilustraciones genéricas revisadas; el resto sigue pendiente. Es necesario confirmar que cada ilustración corresponde al equipo disponible. El plan no está publicado.

La biblioteca local tiene ocho plantillas cargadas como preparación e inactivas; no se han asignado a clientes. Se añadieron 708 fichas nuevas del catálogo de RepDB sin modificar fichas existentes. Antes de activar plantillas hay que revisar sus medios y la atribución visible. Esta carga no se realizó en producción.

## Verificación inicial — 3 de diciembre de 2026

La sección siguiente conserva los hallazgos de esa fecha. Posteriormente se prepararon el rol de entrenador, la interfaz de recepción y el entorno local aislado; estos cambios aún requieren validación integral y no se han publicado.

- La interfaz local retiró el acceso y el botón de reinicio de demostración; esos cambios no se han publicado ni invalidan credenciales anteriores.
- El servidor protege el reinicio con `DEMO_HABILITADO`; la plantilla del piloto lo desactiva, pero falta verificar el valor efectivo del entorno que se vaya a usar.
- Con la configuración de pruebas en memoria, 64 pruebas críticas de pagos, asistencia, acceso, ejecución y roles pasaron. La suite completa registró 412 aprobadas, 41 fallidas y 2 errores; todavía no es una base validada para el piloto.
- Dos errores de preparación crean un rol `trainer` que la restricción actual del modelo no acepta. En una prueba adicional, una cuenta de la fixture de entrenador pudo listar un cliente sin asignar, debido a que el modelo de permisos vigente trata la cuenta como administrativa. Es necesario diseñar y comprobar los roles antes de afirmar que el acceso está restringido.
- Regla comercial confirmada: una membresía pagada y vigente permite la entrada aunque exista otro cobro vencido; ese cobro continúa pendiente y visible. Sin vigencia pagada, el acceso permanece sujeto a las reglas habituales.
- En el código local, un cobro pendiente de un período finalizado con fechas completas y sin asistencias registradas se marca para revisión. Administración puede anularlo tras confirmar y registrar un motivo; se conserva la auditoría. La ausencia de registros no demuestra por sí sola que el cliente no asistió. No se anulan cobros automáticamente.
- En el código local, las altas y reposiciones generan contraseñas temporales aleatorias y exigen cambiarlas al entrar, incluso si la configuración antigua del simulacro estaba desactivada. La instalación publicada aún no tiene esta protección; las contraseñas anteriores requieren reposición individual.
- La dirección personal indicada para Derian se conserva en un borrador privado; la cuenta y la rutina aún no están creadas. La base desplegada todavía contiene cuentas demo y sus registros, que no fueron eliminados.

## Alcance

- Nombre provisional del gimnasio: Pitbull Gym.
- Contacto provisional del dueño: `dueno@pitbullgym.example.invalid`. Es un marcador ficticio no entregable, no una cuenta creada ni un correo de contacto real; sustituirlo cuando el dueño proporcione sus datos. No enviar mensajes a esta dirección.
- Gimnasio de aproximadamente 300 clientes, con unas 20 personas en hora pico.
- Tres entrenadores que también atienden recepción y registran pagos, con cuentas individuales y una misma interfaz operativa. El dueño tiene una interfaz con acceso financiero y de administración adicional.
- Piloto sugerido: comenzar con 10 clientes voluntarios, crecer a 30 y, si las comprobaciones son satisfactorias, a 50. Son cantidades operativas propuestas, no límites del sistema.
- Una instalación dedicada al gimnasio y separada de la demostración y de los datos de prueba.
- El archivo `clientes_piloto_ficticios.csv` es un inventario local de escenarios sintéticos, no un archivo compatible de importación validado ni datos cargados en la aplicación. No contiene personas reales ni contraseñas.

## Instalación separada propuesta

Una instalación independiente utilizaría su propia aplicación desplegada, base de datos, almacenamiento de archivos y credenciales. El nombre de dominio y los servicios de infraestructura se elegirán después; no se ha contratado ni creado nada. Si el proveedor cobra por proyecto, almacenamiento o uso, habrá que incluirlo en el presupuesto antes de crear recursos.

El piloto no debe mezclar información real del gimnasio con la demostración ni con los clientes ficticios. El dueño tendrá una cuenta individual cuyo correo real y método seguro de acceso se definirán más adelante. Las cuentas de recepción y sus permisos se crearán una vez que el rol esté implementado y comprobado.

La plantilla de configuración del piloto declara `DEMO_HABILITADO=False`. Antes de usar un entorno real, comprobar el valor efectivo en el servidor y verificar que el intento de reinicio por API sea rechazado. Cambiar una plantilla local no modifica la configuración desplegada. Las credenciales demo publicadas deben rotarse o desactivarse conservando un acceso administrativo seguro; retirar el formulario visible no las invalida.

## Permisos propuestos

| Operación | Recepción | Dueño |
| --- | --- | --- |
| Buscar clientes y consultar el estado de membresía | Sí | Sí |
| Registrar entrada y atender incidencias del QR | Sí | Sí |
| Crear y editar los datos operativos del cliente | Sí, con registro de cambios | Sí |
| Registrar un pago y entregar comprobante | Sí, con importe, medio y autor identificados | Sí |
| Consultar pagos de un cliente para atenderlo | Sí, limitados a la atención | Sí |
| Consultar ingresos globales, reportes financieros y exportaciones | No | Sí |
| Corregir o anular un pago | Solicitar corrección | Sí, con motivo, historial y auditoría |
| Administrar cuentas del personal y permisos | No | Sí |
| Configuración sensible, credenciales, respaldos y cierre del servicio | No | Dueño y responsable técnico autorizado |

Los permisos deben aplicarse y probarse en el servidor, no solo ocultando botones. El código local permite que el dueño cree cuentas de entrenador y les asigne clientes. El entrenador puede buscar clientes, registrar asistencia por QR sin excepciones, consultar y registrar cobros individuales, solicitar anulaciones y gestionar rutinas y observaciones de sus clientes asignados. Puede crear borradores semanales, agregar días y ejercicios del catálogo, publicar y usar plantillas compartidas incluso para clientes sin rutina previa. La implementación aún requiere pruebas integrales, y algunas operaciones de clientes y correcciones de pagos siguen reservadas al dueño.

Los entrenadores podrán atender la asistencia y los pagos de todos los clientes, pero consultar y editar rutinas y progreso solo de sus clientes asignados. El dueño podrá reasignar clientes y consultar los reportes financieros globales. Esta matriz aún debe implementarse y validarse por API e interfaz.

La búsqueda local de recepción devuelve únicamente identidad, contacto y estado de acceso, con búsqueda mínima de dos caracteres y hasta 20 resultados. Está conectada a la interfaz de recepción y no incluye rutina ni progreso de clientes no asignados.

Las plantillas creadas por entrenadores en la biblioteca local se comparten para su reutilización; otro entrenador puede aplicarlas a clientes asignados, pero no modificar la plantilla original ni consultar desde ella el historial de clientes ajenos. La publicación local de planes está implementada, pero aún no está publicada en producción.

Los entrenadores también pueden consultar y añadir ejercicios al catálogo común; las modificaciones posteriores del catálogo quedan reservadas al administrador. No confundir el catálogo compartido con el historial o la prescripción individual de cada cliente.

El flujo local de solicitud registra el motivo y conserva el cobro pendiente hasta la decisión del dueño. El entrenador puede solicitar la anulación desde recepción y el dueño aprobar o rechazar con motivo desde Pagos; al aprobar, el sistema vuelve a comprobar asistencia y estado del cobro.

### Alcance técnico del control de acceso

- Las cuentas actuales con `is_staff` son administradoras: no crear cuentas de recepción con esa marca hasta que exista un rol limitado y esté probado.
- Proteger por acción y alcance las operaciones de clientes, asistencia y cobros, y restringir reportes, exportaciones, configuración, cuentas de personal y anulación al dueño. Revisar también la administración Django, los gráficos, el asistente y las rutas indirectas, no solo la página de cobros.
- Registrar la solicitud de anulación con responsable, cobro y motivo. Solo el dueño puede resolverla; conservar la decisión y evitar que un pago concurrente o una solicitud duplicada produzcan una anulación indebida.
- Probar directamente la API con credenciales reales de cada rol, incluidos identificadores de otros clientes, acceso por URL directa, sesiones y acciones simultáneas. Confirmar que ninguna respuesta de recepción incluya reportes globales financieros.
- El 4 de diciembre de 2026, las pruebas de roles consultadas arrojaron 9 aprobadas y 12 fallidas: varias siguen esperando el rol de entrenador eliminado. No reinterpretar esas cuentas como recepción ni eliminar las pruebas sin sustituirlas por pruebas del comportamiento vigente y de los nuevos permisos.

## Datos de clientes

Recoger únicamente lo necesario y acordado con el gimnasio:

- Identidad y contacto: nombre, medio de contacto y correo solo cuando se necesite; fecha de nacimiento o contacto de emergencia solo si existe una finalidad clara.
- Operación: fecha de alta, estado de la cuenta, plan y fecha de vencimiento, acceso, asistencia y credencial QR.
- Cobros: período, importe, fecha, medio de pago, comprobante, usuario que registró la operación y trazabilidad de correcciones. No almacenar números completos de tarjetas ni claves de banca.
- Entrenamiento: rutina asignada, ejercicio, series, repeticiones o duración, peso sugerido cuando el instructor lo indique e historial de progreso.
- Fotos y notas adicionales: opcionales y con finalidad definida. No pedir diagnósticos médicos ni datos sensibles para probar una función que no los requiere.

Separar datos de prueba y reales. Definir con asesoría qué información se entrega a proveedores externos, cuánto tiempo se conserva, quién accede y cómo se corrige, exporta o elimina conforme corresponda.

## Escenarios ficticios

El inventario CSV describe una muestra hipotética de 300 perfiles; no se ha importado. En la base local aislada se crearon diez clientes ficticios y tres entrenadores ficticios, con cuatro membresías vigentes, dos vencidas, tres pendientes y un cliente sin membresía. Los cobros de muestra se marcan como ficticios. Los clientes ficticios tienen contraseñas inutilizables; los tres entrenadores disponen de claves temporales independientes guardadas en el directorio privado local y deben cambiarlas al entrar. Los correos usan `example.invalid` y no deben recibir mensajes. No representan personas ni pagos reales.

Preparar el piloto para tres entrenadores, que también atenderán recepción y registrarán pagos, y una cuenta de dueño. Los nombres, correos y el responsable del gimnasio aún están pendientes. Los casos anteriores se cargaron con un comando que solo admite la base local aislada y rechaza duplicados; todavía no existe una carga validada para producción. No usar credenciales de demostración en producción.

La membresía de ₡12.500 con cobro el día 10 corresponde únicamente a Derian. No asignar ese importe ni ese vencimiento por defecto a los demás. Para comprobar el sistema, los casos ficticios deben incluir importes y fechas diferentes, clientes al día, pagos pendientes y períodos anteriores sujetos a revisión; no representan acuerdos reales del gimnasio. Los precios y fechas de clientes reales se configurarán cuando el gimnasio los facilite.

## Pruebas antes de usar datos reales

1. Verificar que el reinicio y las credenciales demo estén deshabilitados en el servidor del piloto, y que el entorno no apunte a la base ni al almacenamiento de presentación.
2. Comprobar permisos de dueño, recepción y cliente por API y por pantalla, incluyendo intentos de consultar registros ajenos.
3. Registrar un cliente, asignarle membresía, confirmar el pago, registrar asistencia y seguir un entrenamiento. Verificar los casos de mora, pago y desbloqueo sin repetir QR.
4. Con dos recepcionistas, intentar registrar simultáneamente el mismo pago o entrada; no deben existir duplicados ni respuestas que oculten un conflicto. Registrar qué ocurre y revisar el historial.
5. Interrumpir la conexión al registrar pago y al guardar una serie; reintentar y comprobar que no se creen duplicados ni se pierda el resultado confirmado.
6. Verificar salida, vencimiento, cuenta inactiva, errores de QR, cambio de contraseña, permisos financieros y envío de comprobantes a buzones controlados.
7. Realizar y documentar un respaldo de base y archivos, y restaurar una copia en un entorno independiente; comprobar que el gimnasio puede recuperar la información necesaria.
8. Validar la tarea programada de vencimientos, el correo real y la recepción de alertas, sin enviar mensajes a personas reales durante las pruebas.

## Prueba de capacidad

Solo en infraestructura de pruebas aislada y con autorización de sus proveedores. Confirmar que la base, el almacenamiento, el correo y las credenciales no son los de producción. Las pruebas de escritura usan únicamente datos sintéticos.

1. Cargar el escenario de 300 perfiles, 3 cuentas de entrenador con funciones de recepción y una de dueño; verificar conteos y que los datos sean ficticios.
2. Medir una línea base con una persona. Después aumentar a 5, 10 y 20 clientes virtuales, más hasta 3 entrenadores en recepción; repetir con tráfico de lectura y con escritura controlada. El objetivo es una prueba representativa, no asumir que siempre habrá 23 personas operando a la vez.
3. Simular llegadas, consultas de estado, registro de pagos, ejecución de rutinas y una proporción de clientes bloqueados. Observar el límite de solicitudes y la consulta periódica de acceso.
4. Medir por operación: cantidad, tasa de errores, respuestas 429/5xx, tiempos mediano y percentil 95, conexiones y uso de recursos. Verificar en base de prueba que no hay pagos, entradas o transiciones duplicadas.
5. Como metas iniciales para acordar, proponer al menos 95 % de operaciones críticas por debajo de 3 segundos y cero duplicados o pérdidas confirmadas; registrar errores, condiciones de red y excepciones. Son objetivos de aceptación propuestos, no resultados ni garantías.
6. Detener la prueba si afecta a otros servicios, excede el presupuesto o expone información real. Registrar entorno, versión, fecha y resultados antes de proponer una capacidad.

## Etapas y decisión

- Preparación: responsables designados, instalación separada, accesos individuales, respaldo probado y datos ficticios.
- Semana 1 sugerida: 10 voluntarios; revisar diariamente asistencia, pagos y dudas del personal.
- Semanas 2–3 sugeridas: hasta 30 voluntarios en total si no hay problemas que afecten cobros, privacidad o continuidad.
- Semana 4 sugerida: hasta 50 en total; comparar los cobros con el control acordado y decidir el siguiente paso.
- Antes de crecer: revisar incidencias, resultados de capacidad, costos, soporte y acuerdo sobre tratamiento y salida de datos.

No se ha validado el tamaño real de infraestructura, el plan contratado ni la capacidad del sistema. El cronograma, los permisos y las metas deben acordarse con el gimnasio y ajustarse con los resultados.
