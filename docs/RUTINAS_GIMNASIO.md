# Biblioteca de gimnasio

La ampliación agrega ocho rutinas compartidas, 16 bloques y 25 ejercicios distintos
del catálogo existente. No asigna planes, altera sesiones, sustituye rutinas ni
reinicia el simulacro.

La carga inicial publicada contiene 89 prescripciones, video asociado en los 25
ejercicios y animación en 15. Las ocho rutinas permanecen desactivadas porque aún
faltan animaciones de abducción de cadera en máquina, aperturas en máquina,
crunch abdominal, dead bug, extensión de rodilla, jalón al pecho, plancha, plancha
lateral, press de pecho en máquina y sentadilla con barra.

| Rutina | Bloques | Acceso previsto |
| --- | --- | --- |
| Gimnasio · Cuerpo completo inicial | 3 | Asignación por administración |
| Gimnasio · Torso y pierna | 4 | Asignación por administración |
| Gimnasio · Empuje, tirón y piernas | 3 | Asignación por administración |
| Gimnasio · Piernas y glúteos | 2 | Asignación por administración |
| Gimnasio · Empuje | 1 | Rutina libre tras confirmar entrada |
| Gimnasio · Tirón | 1 | Rutina libre tras confirmar entrada |
| Gimnasio · Piernas | 1 | Rutina libre tras confirmar entrada |
| Gimnasio · Abdomen y estabilidad | 1 | Rutina libre tras confirmar entrada |

Los bloques siguen un ciclo flexible A/B/C. Cada ejercicio tiene una prescripción
de fuerza o de tiempo, descansos separados entre series y entre ejercicios e
instrucciones en español. No se precargan pesos: el instructor los ajusta.
En los ejercicios unilaterales se indica que la prescripción corresponde a cada lado.

## Carga

Desde el directorio del backend:

```bash
python manage.py cargar_rutinas_gimnasio --administrador dacunar@ctpplatanares.ed.cr
python manage.py cargar_rutinas_gimnasio --administrador dacunar@ctpplatanares.ed.cr --aplicar
```

La primera orden solamente revisa el catálogo y muestra los medios pendientes.
La segunda crea las rutinas desactivadas para revisión. Repetirla conserva las
rutinas existentes, incluidas sus ediciones manuales. Si falta una ficha activa,
la carga se cancela antes de crear rutinas.

Después de publicar y verificar los archivos de demostración del frontend,
`--completar-medios --aplicar` asocia las referencias revisadas del manifiesto
incluido en el backend. Completa solamente campos vacíos y conserva los créditos
de las ilustraciones existentes. Esta operación también se puede repetir.

`--activar-completas` activa únicamente rutinas nuevas cuyos ejercicios tienen
video y animación registrados. Si ya se cargaron desactivadas, se revisan y activan
desde la biblioteca; la carga repetida no modifica decisiones de administración.

## Demostraciones

Las imágenes estáticas no cuentan como animaciones. Los videos de wger se
recodifican a MP4 sin audio y sus movimientos se convierten a WebP animado en
bucle. Se conserva la atribución a Goulart y la licencia CC BY-SA 4.0 de los archivos,
incluidas las adaptaciones, con enlaces a las fuentes en los créditos publicados.
Los videos de YouTube continúan reproduciéndose mediante su reproductor oficial.

Antes de activar una rutina se comprueba que cada demostración corresponda al
movimiento y equipo prescritos, que la animación contenga varios cuadros y que
ambos recursos se sirvan correctamente desde el sitio publicado.
