# Política de versionado

Cliente y servidor comparten una versión de producto. La única fuente ejecutable es la constante `VERSION` en [shared/version.py](../shared/version.py). Usamos SemVer con tres números decimales sin ceros iniciales. El prefijo `v` identifica la versión en la interfaz, el historial y las carpetas. El MVP corresponde a v0.1.0 y R1 a v0.2.0. Las carpetas históricas conservan sus nombres.

## v0.2.0 como versión de portfolio

`v0.2.0` identifica el código funcional de R1 en `c7350f3`. Se presenta como versión experimental para revisión del código fuente y pruebas locales. El número permanece en `0.2.0`. Esta descripción no crea un tag ni una release. La revisión vigente presenta el desarrollo personal para consulta pública del código fuente sin licencia de código abierto.

La [revisión de publicación](PUBLICATION_REPORT.md) separa la exposición del código de la distribución de ejecutables, que queda postergada. La validación pendiente de [M8.6](../TESTING.md) impide declarar estabilidad de producción.

## Elección del incremento

- **PATCH** aumenta para correcciones compatibles sin nuevas funciones.
- **MINOR** aumenta para funciones compatibles y reinicia PATCH. Durante el desarrollo inicial 0.x también se usa para cambios incompatibles aprobados, que deben detallarse junto con los pasos de migración.
- **MAJOR** pasa a 1 cuando se declara estable el contrato público. Desde entonces aumenta ante cambios incompatibles y reinicia MINOR y PATCH.

La compatibilidad abarca las operaciones públicas entre cliente y servidor, las configuraciones y los datos guardados. La versión del producto es independiente de los números del protocolo, el esquema SQLite y los manifiestos de recursos. Un incremento de producto por sí solo no autoriza cambios de contrato ni migraciones.

## Preparar una entrega

1. Registrar los cambios visibles en «Sin publicar» del [CHANGELOG](../CHANGELOG.md) al implementar cada tarea. Documentar correcciones, incompatibilidades y pasos de actualización cuando correspondan.
2. Al cerrar la entrega, elegir el incremento, cambiar `VERSION` una sola vez y mover las novedades a una entrada encabezada por la versión. Mantener «Sin publicar» disponible para el ciclo siguiente. Conservar las entradas ya entregadas.
3. Ejecutar los controles y el comando de compilación del [README](../README.md). El empaquetador admite entregas finales sin sufijos y componentes de 0 a 65535 por el formato nativo de Windows. Los campos de texto conservan los tres números. El recurso numérico de Windows añade un cuarto componente cero.
4. Comprobar ambos resultados de `--self-test`, las propiedades de los ejecutables y «Acerca de». El nombre final es `dist/MSN-LAN-vX.Y.Z`. Las carpetas temporales viven en `build` mientras se verifican los dos programas.

Si la carpeta de destino ya existe, la compilación se detiene. Antes de reemplazar una copia local se requiere autorización expresa y conservar la anterior en una ubicación de archivo. Una versión ya distribuida es inmutable. Para entregar cambios hay que asignar una versión nueva. Compilar localmente no crea etiquetas Git ni publica artefactos.
