# Publicación del código fuente de Project MSN LAN

**Revisión P1.6 del 21 de diciembre de 2026.** El objetivo inmediato es presentar **v0.2.0 como versión experimental de portfolio**. El código puede revisarse y probarse en Windows. La distribución de ejecutables queda postergada y la estabilidad de producción sigue sin acreditarse.

**Recomendación.** Mantener privado el repositorio actual hasta documentar el permiso de publicación de `bubble.wav`. Es el único bloqueo de recursos identificado para exponer el árbol actual. Si se obtiene el permiso y el titular acepta la exposición de los metadatos descritos abajo, recomiendo publicar el código con su historial tras cotejar las referencias remotas y recibir autorización. No hace falta esperar a M8.6 ni resolver el empaquetado de Qt para presentar el código experimental.

## Código fuente y recursos versionados

| Clasificación | Hallazgo | Consecuencia para el portfolio |
| --- | --- | --- |
| Bloqueante | [Efecto de mensaje](../client/resources/bubble.wav) incorporado en `6411230` y presente en el árbol actual. [UX-001](sprints/R1/UX-001_Report.md) acredita la conversión de un MP3 aportado, sin constancia del permiso de redistribución. | Una copia pública del repositorio entregaría también el WAV aunque no se vendan ejecutables. Obtener autorización que cubra el archivo y su historial. El original MP3 no apareció en la auditoría. |
| Resuelto | Licencia del código propio | Se adoptó [MIT](../LICENSE) para el código propio y su documentación asociada. Los archivos multimedia quedan fuera de esa concesión. Las dependencias conservan sus respectivas licencias. Ver [alcance e inventario](../THIRD_PARTY_NOTICES.md). |
| Resuelto | Procedencia de Anime Retro | Según el responsable, los 16 diseños se generaron mediante ChatGPT ImageGen para este proyecto. Se verificaron 48 PNG, uno por diseño en 19, 32 y 128 px, contra el [manifiesto](../client/resources/emoticons.json). Se retira el bloqueo por procedencia desconocida de [P1.2](sprints/P1/P1.2_Report.md). |
| Recomendado | Comprobar el alcance exacto de la publicación | Comparar ramas y tags del servidor con las referencias locales antes del cambio de visibilidad. Examinar cualquier diferencia y mantener fuera de Git los perfiles, secretos, backups y datos de ejecución. |
| Opcional | Seguimiento de recursos | Conservar en privado la evidencia original de generación y registrar la procedencia de futuros recursos al incorporarlos. |

El ZIP mencionado en [UX-004](sprints/R1/UX-004_Report.md) describe el medio de importación. La procedencia se basa en la declaración del responsable. Los [términos de OpenAI](https://openai.com/policies/terms-of-use/) atribuyen al usuario los derechos de OpenAI sobre las salidas en la medida permitida por la ley y advierten que pueden existir resultados similares. Esta revisión no certifica exclusividad ni concede una licencia independiente de reutilización de los PNG.

**Si no se consigue permiso para el WAV**, la alternativa recomendada es aprobar por separado un efecto sintetizado localmente y verificar reproducción, preferencias y autopruebas. `client/windows.py` carga el archivo y `client/__main__.py` lo abre durante `--self-test`. Omitirlo sin sustitución dejaría incompleta esa copia. Una versión futura podría exponerse mediante una copia independiente sin las revisiones que contienen el WAV, manteniendo privado el original. Un commit que lo reemplace por sí solo no retira el archivo histórico. El audio permanece intacto.

## Privacidad del historial

Revisión sobre `a1cd421`, antes del commit documental P1.6. El clon local completo contenía 207 archivos en HEAD, 51 commits, `main`, `origin/main` y ningún tag. No se consultó el servidor remoto. Se omiten nombres, direcciones y rutas personales.

| Tipo de información | Evidencia | Evaluación y acción |
| --- | --- | --- |
| Identificación ordinaria en Git | Una misma combinación de nombre y correo en autor y committer de los 51 commits. El correo no es de tipo `noreply`. | Permite vincular el trabajo con una identidad y contactar al autor. Confirmar que esa atribución pública resulta aceptable. La opción [noreply de GitHub](https://docs.github.com/en/account-and-profile/reference/email-addresses-reference) puede reducir la exposición futura. |
| Identificación ordinaria del equipo | Dos comandos de `docs/sprints/R1/UX-001_Report.md`, líneas históricas 15 y 16, incluían la carpeta del usuario de Windows, Descargas y el nombre del MP3. La misma ruta figuraba en seis revisiones, desde `6411230` hasta `4023d5b`, incluidas `81cb90b` y `c7350f3`. | Puede correlacionar un nombre de usuario local con el autor. `65e3204` anonimizó el texto vigente. Las revisiones anteriores siguen siendo accesibles. |
| Secretos y datos sensibles de operación | Al repetir el análisis de [P1.1](sprints/P1/P1.1_Report.md) sobre los 459 blobs alcanzables, no se detectaron credenciales operativas, tokens reales, claves privadas, bases de datos, perfiles de conexión ni copias en el historial analizado. Las [capturas](sprints/P1/P1.3_Report.md) usan datos ficticios. | No se identificó una filtración que justifique rotar credenciales o reescribir Git. El análisis local es heurístico y no descarta material ajeno al clon. |

Las demás rutas absolutas detectadas corresponden a la ubicación estándar de OpenSSL en Git para Windows. Los literales de autenticación revisados son datos de prueba o comprobaciones de formato. Las direcciones IP corresponden a ejemplos, redes privadas permitidas y pruebas locales.

**Decisión de privacidad.** El nombre, el correo y la ruta son datos personales ordinarios. No confieren acceso al sistema. Si el titular acepta su exposición, conservar la historia mantiene la trazabilidad. Si prefiere ocultarlos, mantener privado el original y valorar una copia independiente con identidad de publicación elegida. Cambiar ahora el correo de Git no modifica los commits anteriores.

## Ejecutables de Windows — distribución postergada

Los paquetes de prueba inspeccionados en P1.2 están fuera del control de versiones. El árbol de fuentes no incluye DLL, ejecutables ni wheels. Las siguientes condiciones se aplican antes de distribuir binarios, incluso de forma gratuita.

| Prioridad | Tarea pendiente |
| --- | --- |
| Bloqueante para binarios | Resolver [Qt Virtual Keyboard](https://doc.qt.io/qt-6/qtvirtualkeyboard-index.html), disponible bajo GPLv3 o licencia comercial. Los dos paquetes contienen `Qt6VirtualKeyboard.dll` y `qtvirtualkeyboardplugin.dll`. Si son prescindibles, excluirlos en una compilación futura y volver a probar la entrada de texto. Si se conservan, documentar una vía de licencia compatible. |
| Bloqueante para binarios | Revisar FFmpeg en el cliente y completar los textos legales, avisos y fuentes correspondientes exigibles para cada paquete. Ver [inventario de terceros](../THIRD_PARTY_NOTICES.md). Resolver también el audio si se incluye. |
| Recomendado | Repetir las autopruebas sobre los paquetes definitivos y la instalación en dos PCs. |
| Opcional | Evaluar firma de ejecutables y automatización del inventario por compilación. |

## Versión y evidencia técnica

- [v0.2.0](VERSIONING.md) identifica el producto funcional de R1 en `c7350f3`. Ese commit precede a la anonimización, la licencia y los nuevos README. Para el portfolio conviene presentar la revisión documental vigente una vez resuelto el audio. No se creó ningún tag ni release.
- [M8.6](../TESTING.md) sigue pendiente para la estabilidad de producción. Quedan las pruebas completas sin Internet en dos PCs, recuperación ante interrupciones y mediciones de rendimiento en LAN.
- [P1.5](sprints/P1/P1.5_Report.md) documenta la instalación limpia y las 40 versiones verificadas. [P1.6](sprints/P1/P1.6_Report.md) registra la revisión actual y los controles de regresión. Conviene revisar la advertencia de Starlette sobre httpx en la próxima actualización controlada.

La revisión se limita a documentación y licencia. Se mantienen la funcionalidad, los recursos y el historial. No se realizó ningún cambio de visibilidad, push ni publicación.
