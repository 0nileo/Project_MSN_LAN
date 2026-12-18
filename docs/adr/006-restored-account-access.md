# ADR-006 — Acceso a cuentas restauradas

Opción A aprobada por el responsable del producto para M7.2. Cada contraseña vigente solo puede proceder de la base actual de confianza y corresponder a la misma cuenta. Una copia antigua puede contener una contraseña revocada. Un mismo login e ID entero pueden aparecer en instalaciones distintas.

Desde SQLite v11, cada cuenta recibe una clave aleatoria de 16 bytes al crearse o migrar. Se conserva en las copias y permanece estable al cambiar de contraseña. Sirve para identificar una cuenta, sin conceder acceso. Las copias nuevas excluyen hashes de contraseña, sesiones, invitaciones y códigos de recuperación. Una copia anterior a v11 carece de identidad comparable.

Un hash de contraseña vacío bloquea el login. El administrador local verifica al titular y puede emitir un código individual solo mientras dure el bloqueo. El cliente canjea el código mediante HTTPS. El servidor consume el código, guarda el nuevo hash Argon2id y revoca cualquier sesión residual en una transacción. El usuario inicia sesión por separado.

Esta política requiere que el administrador identifique correctamente la base vigente y custodie el directorio y los códigos. La identidad de cuenta no demuestra la actualidad de un archivo ni autentica un ZIP. Si se perdió la base, hace falta recuperar cada cuenta. El flujo queda limitado a la restauración.
