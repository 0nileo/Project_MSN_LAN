# Historial de Project MSN LAN

Las entradas se ordenan de la versión más reciente a la más antigua. La [política de versionado](docs/VERSIONING.md) describe cómo preparar cada entrega.

## Sin publicar

- El proyecto se presenta como portfolio personal para consulta pública del código fuente, sin licencia de código abierto en la revisión actual. Se mantienen los [avisos de terceros](THIRD_PARTY_NOTICES.md).
- Guías en inglés y español con capturas de demostración, inventario de terceros y revisión de privacidad.
- Exclusiones adicionales de perfiles locales y copias. Corrección del temporizador en la prueba de recuperación del panel.

## v0.2.0 — Sprint R1 (versión experimental de portfolio)

### Agregado

- Botón para volver a los mensajes nuevos y seguimiento automático del final de la conversación.
- Control para mostrar u ocultar contraseñas y confirmación durante el registro.
- Selector de 16 emoticones originales Anime Retro generados mediante IA y representación gráfica local de 25 atajos.
- Versión en «Acerca de», propiedades de los dos ejecutables y carpeta de compilación identificada por versión.

### Cambiado

- Inicio de sesión, grupos de contactos y conversaciones con dos avatares y controles compactos.
- Efecto de notificación personalizado para mensajes entrantes.
- Los atajos originales permanecen en el historial. Los atajos sin gráfico equivalente, como `(Y)` y `(F)`, se muestran como texto.

Se mantienen el protocolo, la base de datos y las configuraciones del MVP. Ver el [informe de R1](docs/sprints/R1/R1_Report.md).

## v0.1.0 — MVP original

Primera versión funcional para Windows en red local, identificada retrospectivamente.

- Servidor con administración local, cuentas por invitación, perfiles y recuperación de acceso.
- Cliente con contactos, grupos, presencia, conversaciones individuales, historial y notificaciones.
- Transporte HTTPS y WSS, persistencia SQLite, copias de seguridad y restauración.
