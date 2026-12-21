# Publicación de Project MSN LAN como portfolio personal

**P1.7 · 21 de diciembre de 2026.** Project MSN LAN es un desarrollo personal de portfolio. El objetivo es que el código fuente de **v0.2.0 experimental** sea visible públicamente para consulta y evaluación. La revisión actual no incluye una licencia de código abierto. El repositorio sigue privado y la distribución de ejecutables queda postergada.

**Recomendación.** Conservar el historial y mantener el repositorio privado hasta acreditar el permiso para publicar el efecto de notificación y revisar la exposición de la licencia anterior y los datos identificativos. Antes de cambiar la visibilidad, cotejar las referencias del servidor con las auditadas y obtener autorización del titular. La revisión no requiere reescribir Git.

## Visibilidad del código y licencia

En esta revisión se retiró `LICENSE`. El proyecto no concede una autorización general para reutilizar, modificar o redistribuir el código o sus recursos. Siguen vigentes los derechos que correspondan por ley y por los términos de la plataforma. Según la [documentación de GitHub](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository), la publicación en un repositorio público permite a los usuarios ver el contenido y crear forks en GitHub. Las dependencias conservan [sus propias licencias](../THIRD_PARTY_NOTICES.md).

**Alcance histórico.** El commit local `ab1149c` incorporó una [licencia MIT](https://opensource.org/license/mit). Se conserva como antecedente. Si se publica la rama completa, esa revisión y su licencia también serán accesibles. Retirar el archivo del árbol actual no borra la versión anterior ni debe interpretarse como una revocación retroactiva de permisos. El código de la aplicación es idéntico al de esa revisión. Si se pretende evitar que se pueda obtener bajo esos términos, recomiendo mantener privado este historial hasta resolver ese punto.

## Código fuente y recursos

| Prioridad | Hallazgo | Acción |
| --- | --- | --- |
| Bloqueante | El [efecto personalizado de notificación](../client/resources/bubble.wav) está versionado desde `6411230`. El [registro técnico](sprints/R1/UX-001_Report.md) no acredita permiso de redistribución. | Documentar el permiso para incluir el WAV y sus revisiones. El archivo se entregaría con cualquier clon público aunque no se publiquen ejecutables. |
| Decisión del titular | El historial incluye la licencia de `ab1149c` y datos personales ordinarios. | Confirmar que es aceptable exponer esas revisiones antes de publicar la rama. |
| Resuelto | **Anime Retro** reúne 16 emoticones originales generados mediante IA con ChatGPT ImageGen para este proyecto, según confirmó su responsable. | Se verificaron los [16 diseños](../client/resources/emoticons.json) en 19, 32 y 128 px. Los 48 PNG corresponden a esos tres tamaños. Ver [UX-004](sprints/R1/UX-004_Report.md) y los [avisos de recursos](../THIRD_PARTY_NOTICES.md). |
| Recomendado | La revisión cubre las referencias disponibles localmente. | Comparar ramas y tags del servidor antes de publicar. Mantener fuera de Git credenciales, perfiles, bases y backups. |
| Opcional | Evidencia de procedencia | Conservar en privado los registros de generación de los emoticones y documentar cualquier recurso que se incorpore en el futuro. |

El WAV permanece intacto. `client/windows.py` lo carga y `client/__main__.py` lo comprueba en `--self-test`. Si no se obtiene permiso, valorar por separado una sustitución que mantenga la funcionalidad. Reemplazarlo en un nuevo commit dejaría accesible la copia histórica.

## Privacidad y rutas

Se revisó la documentación vigente y se conservó el historial. La base previa a P1.7 fue `ab1149c`, con 52 commits locales, `main`, `origin/main` y ningún tag. No se consultó el servidor remoto.

| Tipo de información | Evidencia y alcance |
| --- | --- |
| Documentación actual | En [UX-001](sprints/R1/UX-001_Report.md) los dos comandos usan la entrada relativa `./sample.mp3`. La revisión de los Markdown no encontró rutas personales absolutas, referencias a directorios personales ni enlaces al archivo de licencia retirado. |
| Identificación ordinaria en Git | Una misma identidad de autor y committer, con correo distinto de `noreply`. El nombre y el correo permiten atribuir el trabajo y contactar al autor. La opción [noreply](https://docs.github.com/en/account-and-profile/reference/email-addresses-reference) solo afecta a futuros commits si se configura. |
| Identificación ordinaria en versiones anteriores | Dos líneas de UX-001 contenían una ruta personal en seis revisiones, desde `6411230` hasta `4023d5b`. `65e3204` anonimizó el ejemplo. P1.7 eliminó también la dependencia de la carpeta personal. El historial anterior permanece accesible. |
| Secretos y datos de operación | Las auditorías [P1.1](sprints/P1/P1.1_Report.md) y [P1.6](sprints/P1/P1.6_Report.md) no detectaron credenciales operativas, tokens reales, claves privadas, bases, perfiles de conexión ni backups versionados. Las [capturas](sprints/P1/P1.3_Report.md) utilizan datos ficticios. |

El nombre, el correo y la ruta histórica no confieren acceso al sistema. Los controles son locales y heurísticos. Se omiten los valores identificativos.

## Ejecutables de Windows y estabilidad

Los paquetes de prueba quedan fuera del repositorio. Los pendientes de esta sección se aplican a la distribución de binarios y a la declaración de estabilidad.

| Prioridad | Tarea pendiente |
| --- | --- |
| Bloqueante para binarios | Resolver [Qt Virtual Keyboard](https://doc.qt.io/qt-6/qtvirtualkeyboard-index.html), disponible bajo GPLv3 o licencia comercial. Ambos paquetes contienen `Qt6VirtualKeyboard.dll` y `qtvirtualkeyboardplugin.dll`. Si son prescindibles, excluirlos de una compilación futura y probar la entrada de texto. Si se conservan, documentar una vía de licencia compatible. |
| Bloqueante para binarios | Revisar FFmpeg y completar avisos, textos legales y fuentes correspondientes exigibles por componente. Resolver también el permiso del audio incluido. Ver [inventario](../THIRD_PARTY_NOTICES.md). |
| Pendiente para estabilidad | Completar [M8.6](../TESTING.md) en dos PCs sin Internet, con pruebas de recuperación y mediciones de rendimiento en LAN. |
| Recomendado | Repetir autopruebas e instalación sobre los paquetes definitivos. Revisar la advertencia de Starlette sobre httpx en la siguiente actualización de dependencias. |
| Opcional | Evaluar firma de ejecutables e inventario automático por compilación. |

## Evidencia técnica

[v0.2.0](VERSIONING.md) identifica el producto funcional de R1 en `c7350f3`. [P1.5](sprints/P1/P1.5_Report.md) documenta la instalación limpia y las 40 versiones verificadas. [P1.7](sprints/P1/P1.7_Report.md) registra los controles de documentación y regresión. Se conservaron el código, los recursos y los commits anteriores. No se cambió la visibilidad, no se crearon tags ni releases y no se hizo push.
