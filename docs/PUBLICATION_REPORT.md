# Preparación para publicación de Project MSN LAN

**Decisión técnica del 21 de diciembre de 2026 — mantener privado.** El código funciona en las pruebas locales. Hay decisiones pendientes de derechos y privacidad que afectan incluso a una publicación sin ejecutables. La distribución de binarios tiene requisitos adicionales.

## Bloqueantes según el destino

| Destino | Hallazgo | Condición para avanzar |
| --- | --- | --- |
| Repositorio público | `client/resources/bubble.wav` permanece en HEAD y desde `6411230`. No se acreditó el derecho a redistribuir el fragmento suministrado. El MP3 de entrada no figura entre los objetos revisados. | Obtener una autorización documentada o aprobar un reemplazo y resolver también las revisiones históricas. Se conservó el WAV intacto. |
| Repositorio público | Faltan autoría y permiso verificables del pack Anime Retro, 48 PNG incorporados en `d7142c2`. | Acreditar derechos sobre los 16 diseños y sus tamaños o sustituirlos y revisar también el historial. Las [capturas](../README.es.md) nuevas evitan el pack. |
| Historial público | Un correo de autor y committer y una ruta de usuario en versiones anteriores de UX-001. La ruta ya se anonimizó en el informe vigente. | Confirmar que el titular acepta esa exposición o elegir otra estrategia de publicación. Configurar un correo privado para futuros commits no altera los anteriores. |
| Ejecutables | Cliente y servidor incluyen [Qt Virtual Keyboard](https://doc.qt.io/qt-6/qtvirtualkeyboard-index.html), disponible bajo GPLv3 o licencia comercial. El cliente incluye FFmpeg. Faltan avisos y evidencia de cumplimiento por componente. | Recomiendo excluir el plugin y la DLL si no son necesarios, recompilar y probar entrada de texto. Si se conservan, justificar una vía de licencia compatible. Completar los [avisos y requisitos de entrega](../THIRD_PARTY_NOTICES.md) de cada paquete, incluidas bibliotecas nativas y fuentes correspondientes. |
| Versión estable | Sigue abierta [M8.6](../TESTING.md). Las autopruebas locales no miden latencia en LAN ni cubren el ciclo completo sin Internet. | Completar la matriz en dos PCs y verificar los criterios de estabilidad de la [política](VERSIONING.md). La decisión sobre una licencia propia también corresponde al titular. |

**Audio propuesto, sin implementar.** Generar localmente una señal breve con barrido de frecuencia y envolvente de amplitud propios mediante `math` y `wave`. Conservar el generador y los parámetros, verificar volumen y reproducción con Qt y escuchar el resultado en Windows. Los pasos se detallan en [P1.2](sprints/P1/P1.2_Report.md).

**Historia de Git.** Sustituir un archivo en una revisión futura deja intactos los objetos anteriores. Si se consiguen permisos y consentimiento, conservar el historial mantiene la trazabilidad. Si faltan, recomiendo mantener el original privado y considerar una copia pública independiente basada en una revisión saneada, con menos historia pública. Una reescritura coordinada cambiaría los identificadores y exigiría revisar clones y referencias. Ninguna de estas acciones está autorizada ni fue realizada. Antes de cambiar la visibilidad, comparar las referencias del servidor con las auditadas y repetir el control sobre cualquier diferencia.

## Licencia propia pendiente de aprobación

Recomiendo **MIT** para el código propio si se busca facilitar su reutilización en un portfolio. Confirmar titularidad y alcance sobre código, documentación e imágenes antes de crear `LICENSE`. Las licencias de terceros se conservan por separado. Elegir una licencia propia no resuelve los permisos faltantes.

| Opción | Qué implica |
| --- | --- |
| [MIT](https://choosealicense.com/licenses/mit/) | Permisiva y breve. Exige conservar los avisos de autoría y licencia al redistribuir. |
| [Apache-2.0](https://choosealicense.com/licenses/apache-2.0/) | Permisiva con concesión expresa de patentes, identificación de cambios y conservación de avisos aplicables. |
| [GPL-3.0](https://choosealicense.com/licenses/gpl-3.0/) | Copyleft fuerte. Al distribuir obras derivadas cubiertas hay que mantener las condiciones aplicables y facilitar el código fuente correspondiente. |
| [Sin licencia por ahora](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository) | Conserva el régimen de derechos por defecto. La visibilidad pública por sí sola no concede una licencia general de reutilización. |

## Recomendados

- Antes de una publicación, limitar el alta de archivos locales al staging revisado. Los nombres de perfiles son libres. Preferir la carpeta ignorada `data/`. Ver [auditoría de privacidad](sprints/P1/P1.1_Report.md).
- Revisar la advertencia de Starlette sobre httpx en la siguiente actualización controlada del lock. Mantener pip 26.3.1 para la reconstrucción probada mientras el soporte de pylock siga marcado como experimental por esa versión.
- Verificar manualmente la interfaz, la visualización de «Acerca de», el sonido y la instalación completa. No distribuir las carpetas de prueba actuales.

## Opcionales

- Automatizar el chequeo de enlaces y el inventario de componentes por build.
- Evaluar la firma de ejecutables cuando se apruebe una distribución.

## Evidencia y límites de la auditoría

- [P1.1](sprints/P1/P1.1_Report.md) cubrió la base inicial de 196 archivos, 45 commits, las referencias locales de ramas y ningún tag. No se identificaron secretos reales vigentes o eliminados, bases, backups ni perfiles versionados. El alcance es local y heurístico. No se verificó el estado actual del servidor remoto.
- [P1.2](sprints/P1/P1.2_Report.md) contrastó las 40 distribuciones del lock y los recursos. [P1.3](sprints/P1/P1.3_Report.md) incorporó [inglés](../README.md), [español](../README.es.md) y capturas ficticias. Se conservaron los ADR y la evidencia de desarrollo.
- [P1.4](sprints/P1/P1.4_Report.md) identificó la última versión funcional de producto en `c7350f3a12d2e27a2ccdf08489bd37c0327a1d5e`. Propuesta de tag anotado **v0.2.0** sobre ese commit si se autoriza conservar la historia. Señalaría el estado previo a P1, incluida la ruta histórica. No se creó el tag. La versión es de desarrollo.
- [P1.5](sprints/P1/P1.5_Report.md) verificó el entorno habitual y una instalación limpia con 40 versiones coincidentes. En ambos pasaron las 132 pruebas, Ruff y pip check después de corregir [una interferencia del temporizador de prueba](sprints/P1/P1.5a_Report.md). Las dos aplicaciones locales devolvieron 0 en `--self-test`. Sin cambios en el programa ni en las dependencias.

Solo se hicieron commits locales. No se cambió la visibilidad, no se publicó una release, no se reescribió el historial y no se hizo push. El cierre técnico de la auditoría no representa aprobación de publicación.
