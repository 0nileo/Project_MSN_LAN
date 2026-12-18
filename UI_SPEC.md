# UX/UI

## Revisión R1

El chat abre en los últimos mensajes y vuelve al final al enviar. Si el usuario está leyendo arriba, una recepción conserva su posición y ofrece **Mensajes nuevos ↓**. Paginar conserva la fila visible. El indicador de navegación es independiente de la lectura privada.

El acceso, registro, recuperación y cambio de contraseña usan un ojo dentro de cada campo. La contraseña empieza oculta y se vuelve a ocultar al vaciar el campo o cerrar la vista. Registro y recuperación requieren repetirla en el cliente.

Los grupos conservan sus secciones plegables. Las acciones secundarias ocupan dos filas. Cada chat muestra el avatar del contacto junto al historial y el propio junto al editor. La barra de formato se mantiene compacta, con indicador de escritura separado. La paleta y los controles se definen en `client/theme.qss` y la iconografía original se dibuja en `client/artwork.py`.

## Criterios generales
Referencia MSN Messenger 6.2: interfaz compacta, celestes y degradados suaves, iconos de presencia, avatares, ventanas de conversación independientes. Mejoras modernas de usabilidad, escalado, accesibilidad y legibilidad. Recursos originales o licenciados, sin redistribuir recursos propietarios de Microsoft. QSS y recursos separados del comportamiento. UI español; código inglés.

Ventanas: login (recordar sesión), registro por invitación, contactos (directorio, grupos plegables, contadores conectados/total, Sin agrupar), conversación independiente (historial, avatares, editor, formato, emoticones, zumbido, indicador escritura), perfil, recorte de avatar, configuración, gestión de grupos y administración local del servidor.

## Matriz de disponibilidad

El cliente confirma la lectura de cada mensaje entrante al mostrarlo en la zona visible de la conversación activa con foco. Volver a evaluar al activar la ventana, desplazar el historial o recibir contenido. Un chat minimizado, una pestaña inactiva o un popup por sí solos no descuentan mensajes del contador.

| Estado | Recibe | Popup | Sonido | Quick Reply | Zumbido intrusivo |
|---|---|---|---|---|---|
| Online | Sí | Sí | Sí | Sí | Sí, sin tomar foco |
| No disponible | Sí | No | No | No | No |
| Ausente | Sí | Sí | No | Sí | No |
| Desconectado | Pendiente servidor | No | No | No | No |

En Ausente y No disponible, mostrar cada zumbido recibido únicamente como aviso silencioso dentro del chat, sin vibración, sonido, popup ni cambio de foco. Esta regla específica prevalece sobre el popup habitual de Ausente. Los zumbidos son efímeros y no se guardan en el historial ni se entregan a usuarios desconectados.

Nunca tomar foco automáticamente. En No disponible mostrar motivo opcional (p.ej. Jugando Overwatch) y conservar mensajes sin leer. No reproducir zumbidos viejos al reconectar. Preferencias personales pueden silenciar más avisos, no anular No disponible. El popup admite respuesta escrita con clic explícito, usa el mismo servicio que chat y conserva borrador mientras se escribe. Valores iniciales revisables: opacidad 90%, 8 s, pausa al pasar mouse, máximo 3 popups, vista previa configurable. En pantalla completa no interrumpir: probar Windows; no prometer overlay sobre juegos exclusivos. Si no se puede mostrar sin interferir, usar aviso diferido/contador.

Fondos privados en cliente; formato de mensajes visible a ambos con opciones permitidas y fallback de fuentes. No interpretar HTML arbitrario. Recordar geometría de ventanas, asegurar que sigan visibles al cambiar monitor. Cerrar ventana principal minimiza a bandeja; opción Salir cierra y desconecta. Arrastrar/soltar contactos debe ofrecer modo claro de agregar a otro grupo o mover sin borrar membresías involuntariamente. Diseñar mockups detallados al llegar a M4–M6.
