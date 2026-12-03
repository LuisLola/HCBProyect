# Cierre de proyecto — Migración a Google Workspace (Haute Custom Beauty)

Documento técnico de cierre. Describe, a nivel de configuración y herramientas,
todo lo realizado en el proyecto de migración de HCB a Google Workspace:
correo, Drive, permisos, Gemini Enterprise, grupos, firmas y seguridad de
dispositivos. Incluye capturas de pantalla, scripts utilizados y tiempos
estimados.

Última actualización: 03/12/2026.

---

## 0. Resumen ejecutivo

| Bloque | Resultado |
|---|---|
| Migración de correo (Gmail, vía IMAP) | 3 a 4 semanas; 257,67 GB en Gmail |
| Migración de Box → Google Drive | ~360 GB migrados en ~4 semanas (ver §2) |
| Unidades organizativas y permisos según matriz | Aplicadas por país/área y por tipo de dispositivo |
| Gemini Enterprise | Activado para todos los usuarios, ediciones Business y Standard/Plus/Frontline (ver §4) |
| Grupos de Google (bandeja colaborativa, alias de envío) | Completado (ver §5) |
| Firmas de marca (despliegue centralizado) | 49 de 53 cuentas (ver §6) |
| Seguridad de dispositivos móviles | Unidades organizativas para iPads y Android creadas; política diferenciada diseñada (ver §7) |

---

## 1. Migración de correo — Gmail (Data Migration Service)

### 1.1 Herramienta

Se usó el **Data Migration Service** nativo de Google Workspace
(Admin Console → Datos → Importación y exportación de datos → Importación de
datos). No es una herramienta de desarrollo propio: es la utilidad que Google
ofrece dentro del propio Admin Console para importar correo de un servidor
externo a Gmail.

![Opciones del Data Migration Service, con "Otros proveedores de correo" desplegado](../capturas/consola-admin/01-migracion-datos-otros-proveedores-imap.jpg)

![Resumen del Data Migration Service](../capturas/consola-admin/02-migracion-datos-resumen.jpg)

### 1.2 Protocolo y método

- **Protocolo:** IMAP, para todas las cuentas (opción "Otros proveedores de
  correo" del Data Migration Service — el servidor antiguo de HCB
  (webhostinghub) se trató como un proveedor IMAP genérico).
- **Método:** importación **por lotes**, mediante **plantillas CSV** (formato
  `Source ImapUser, Source ImapPassword, Target GUser`) subidas al asistente
  de importación en modo "Avanzado". Cada lote agrupa varias cuentas de
  usuario para no lanzar una importación manual cuenta por cuenta.
- Las plantillas CSV usadas como base están en `plantillas-csv/` (sin
  contraseñas reales — ver nota de seguridad en el README de esta entrega).

### 1.3 Tiempos y volumen

La migración completa del correo (todas las cuentas, todos los lotes) ha
tardado **de 3 a 4 semanas**.

Total de almacenamiento de Gmail en el dominio (Admin Console → Almacenamiento): **257,67 GB**.

![Desglose de almacenamiento de Workspace: Gmail, 257,67 GB](../capturas/consola-admin/13-almacenamiento-gmail-total.jpg)

---

## 2. Migración de Box → Google Drive

### 2.1 Qué es

Script de migración construido específicamente para este proyecto, con una
interfaz web propia para lanzar el proceso y supervisarlo en tiempo real:
migra el contenido completo de Box a Google Drive (carpetas, archivos y
permisos de todos los usuarios). No es una utilidad nativa de Google.

Se ejecutó **en un ordenador local**: mueve datos **directamente de un
servicio en la nube (Box) a otro (Google Drive)** — en ningún momento el
contenido migrado se guarda en el disco del ordenador desde el que se lanza.
Cada archivo se descarga de Box en streaming y se sube a Drive en el mismo
flujo, en bloques en memoria, sin tocar disco.

### 2.2 Interfaz

![Pantalla de acceso de la herramienta de migración](../capturas/andinaconectors-box-drive/07-andinaconectors-login.png)

![Catálogo de herramientas internas, con el script de migración Box → Google Drive](../capturas/andinaconectors-box-drive/08-andinaconectors-catalogo.png)

![Resumen del script de migración: estado de conexión con Box y Google, usuarios mapeados, carpetas de equipo y últimos lotes](../capturas/andinaconectors-box-drive/09-andinaconectors-resumen-conector.png)

![Mapeo de usuarios y grupos de Box a sus cuentas de Google](../capturas/andinaconectors-box-drive/10-andinaconectors-mapeo-usuarios.png)

![Carpetas de equipo de Box, para mapear a unidades compartidas de Drive](../capturas/andinaconectors-box-drive/11-andinaconectors-carpetas-equipo.png)

![Creación de un lote de migración: usuarios, carpetas de equipo, opciones de permisos externos, enlaces compartidos, accesos directos y modo incremental](../capturas/andinaconectors-box-drive/12-andinaconectors-lotes-y-progreso.png)

### 2.3 Autenticación (sin claves estáticas)

- **Box:** app JWT con alcance de empresa ("App + Enterprise Access"),
  autorizada por un administrador de Box, actuando con cabecera `as-user`
  (solo lectura: listar usuarios/grupos, leer archivos y carpetas, leer el
  Events API).
- **Google:** cuenta de servicio con **delegación de dominio** (domain-wide
  delegation), impersonando a cada usuario destino para escribir en su propia
  unidad de Drive, y al superadministrador de Workspace para leer el
  directorio (usuarios y grupos).
- Las credenciales de ambas plataformas solo se leen de archivos locales (o
  variables de entorno); nunca se guardan en la base de datos de la
  herramienta ni se muestran en la interfaz.

### 2.4 Cómo migra el contenido

Por cada lote (uno o varios usuarios, o una carpeta de equipo):

1. **Escaneo:** recorre Box en anchura, registra carpetas, archivos,
   colaboraciones directas y enlaces compartidos. Lo que pertenece a otro
   usuario se marca como referencia (se migra una sola vez, desde su
   propietario real) para no duplicar contenido compartido.
2. **Revisión y aprobación:** se revisan los totales del escaneo antes de
   seguir.
3. **Contenido:** copia carpetas y después archivos en paralelo, carpeta por
   carpeta; valida el tamaño y el SHA-1 de Box contra lo subido a Drive.
4. **Permisos:** traslada las colaboraciones de Box a permisos de Drive según
   la tabla de equivalencia de roles (ver §2.5), y los enlaces compartidos
   (abierto / solo organización / ninguno).
5. **Pasadas incrementales (delta):** una vez completado el lote, se pueden
   lanzar pasadas periódicas que solo migran lo que cambió en Box desde la
   última vez (altas, cambios, borrados, movimientos), para mantener Drive al
   día mientras los usuarios siguen trabajando en Box.

Cada objeto creado en Drive queda marcado internamente con el id de origen de
Box, así que si el proceso se interrumpe a mitad de un lote se puede
reanudar sin duplicar archivos ni permisos ya creados.

### 2.5 Mapeo de permisos (Box → Drive)

| Rol en Box | Mi unidad (Drive) | Unidad compartida (Drive) |
|---|---|---|
| owner | propietario (el usuario impersonado) | organizer |
| co-owner | writer | organizer (writer en subcarpetas) |
| editor | writer | writer |
| viewer uploader / previewer uploader / uploader | writer | writer |
| viewer | reader | reader |
| previewer | reader | reader |

Colaboradores externos al dominio solo se crean si el lote lo permite
explícitamente; si no, quedan registrados como "pendiente de revisión" en el
informe. Los enlaces compartidos de Box nunca notifican por email al
recrearse en Drive.

### 2.6 Robustez y cuotas

Reintentos con backoff exponencial ante límites de las APIs de Box y Google;
control de la cuota de subida de Drive (750 GB/día por usuario) con pausa
automática del lote si se acerca al límite, reanudando al día siguiente.

### 2.7 Tiempos y volumen

El tiempo estimado de la migración de Drive fue de **4 semanas**, para un
total migrado de **~360 GB**.

### 2.8 Verificación

El script incluye un comando de verificación post-migración independiente
del inventario (`verify_migration`): recorre el árbol actual de cada usuario
en Box, localiza cada elemento ya migrado en Drive por su marca de origen y
compara tamaño y SHA-1, para confirmar que no falta ni ha quedado
desactualizado nada.

---

## 3. Permisos y unidades organizativas (según la matriz acordada)

### 3.1 Unidades organizativas

Se organizó el directorio de HCB en unidades organizativas (OU) bajo
`hautecustombeauty.com`, siguiendo la matriz acordada con Gerard (separación
por país/área y por tipo de dispositivo):

- Workspace Guests
- Corporativo-Global
- España
- México
- USA
- Pendiente-de-asignar
- **Dispositivos Corporativos (iPads)**
- **Dispositivos Corporativos (Android)**

![Unidades organizativas antes de crear las OU de dispositivos](../capturas/consola-admin/03-unidades-organizativas-antes.jpg)

![Unidades organizativas tras crear "Dispositivos Corporativos (iPads)"](../capturas/consola-admin/05-unidades-organizativas-despues-ou-dispositivos.jpg)

![Unidades organizativas con "Dispositivos Corporativos (iPads)" y "Dispositivos Corporativos (Android)"](../capturas/consola-admin/14-unidades-organizativas-android-ipads.jpg)

### 3.2 Roles de administrador

Se revisaron los roles de administrador del sistema disponibles en Google
Workspace (15 roles: Superadministrador, Administrador de usuarios,
Administrador móvil, Administrador de grupos, etc.) para asignar, según la
matriz, el rol mínimo necesario a cada responsable en vez de dar
superadministrador por defecto.

![Roles de administrador disponibles en el Admin Console](../capturas/consola-admin/04-roles-administrador.jpg)

---

## 4. Gemini Enterprise

Activado y configurado a nivel de organización para `hautecustombeauty.com`:

- **Estado del servicio:** ACTIVADO para todos los usuarios.
- **Edición Business:** acceso a datos de Workspace activado ("Permitir que
  Gemini Enterprise acceda a datos de Google Workspace"). Opción de compartir
  chats fuera de HCB limitada a "Dominios incluidos en la lista de
  permitidos".
- **Ediciones Standard, Plus y Frontline:** acceso a datos de Workspace
  activado de la misma forma, aplicado también a `hautecustombeauty.com`.
- **Garantía de privacidad:** las conversaciones y archivos subidos a Gemini
  Enterprise no los revisan personas ni se usan para entrenar modelos de IA
  generativa (términos adicionales de Gemini Enterprise, no los términos
  generales de Workspace).

![Estado de Gemini Enterprise: activado para todos](../capturas/consola-admin/06-gemini-enterprise-activado.jpg)

![Configuración detallada: edición Business y ediciones Standard/Plus/Frontline, acceso a datos de Workspace y opciones para compartir](../capturas/consola-admin/15-gemini-enterprise-configuracion-detalle.jpg)

---

## 5. Anexo — Grupos de Google

Trabajo ya documentado en detalle en un manual específico
(`manuales/Manual de uso de Grupos - HCB.pdf`). Resumen:

- **Bandeja colaborativa (Collaborative Inbox)** activada en los 10 grupos de
  correo de HCB (admin, administracionmx, buyer, citas, jobs, orders,
  partnerships, soporte, spa, support).
- `accounting@` añadida al grupo `orders@`.

### 5.1 Alias "Enviar correo como" para los grupos — script `provision_sendas.py`

Antes de este trabajo, para que un correo saliera con remitente la dirección
de un grupo (por ejemplo `soporte@hautecustombeauty.com`) alguien tenía que
iniciar sesión directamente en esa cuenta de grupo. **Ahora cada miembro real
de los 10 grupos de correo de HCB ya puede enviar correo desde su propia
cuenta de Gmail eligiendo como remitente la dirección de su grupo**, sin
compartir contraseñas ni salir de su propia bandeja de entrada.

Mecanismo (mismo patrón sin claves estáticas que las firmas de marca, §6):

1. Para cada uno de los 10 grupos, se obtiene con la Directory API la lista
   de miembros reales (solo usuarios, no subgrupos ni externos),
   impersonando a un superadministrador de Workspace.
2. Para cada miembro, se obtiene un token de acceso delegado — impersonándolo
   a él — firmando un JWT bajo demanda con la API de IAM Credentials: la
   clave privada de la cuenta de servicio nunca se descarga ni se guarda en
   ningún sitio.
3. Con ese token, se da de alta en la Gmail API del propio usuario un alias
   `sendAs` con `treatAsAlias: true` apuntando a la dirección de su grupo, ya
   verificado — el usuario no tiene que confirmar ningún correo de
   verificación, el alias aparece listo para usar en el selector "De" al
   redactar un correo.

Se procesó así, para los 10 grupos de HCB, a todos sus miembros reales.

### 5.2 Organizar la bandeja de entrada por grupos con Gemini

Cada persona puede pedirle directamente a **Gemini en Gmail** que le organice
su propia bandeja de entrada por los grupos a los que pertenece: una etiqueta
por grupo, aplicada automáticamente al correo nuevo y también al correo ya
recibido. No requiere ningún desarrollo ni configuración por parte de
administración: cada usuario lo hace en su propia cuenta, en vivo, durante la
sesión de formación.

**Cómo usarlo:** abrir Gmail, abrir el panel de Gemini (icono de Gemini en la
barra lateral derecha) y pegar el siguiente prompt, sustituyendo la lista de
grupos por los grupos reales de los que esa persona es miembro (puede
consultarlos en groups.google.com o preguntárselo a Gemini si tiene acceso al
directorio):

> Quiero organizar mi bandeja de entrada por los grupos de Google a los que
> pertenezco en hautecustombeauty.com. Soy miembro de estos grupos: [citas@,
> orders@, soporte@ — sustituir por mis grupos reales]. Para cada uno de esos
> grupos: 1) crea una etiqueta de Gmail con el mismo nombre que el grupo, sin
> el dominio (por ejemplo "soporte" para soporte@hautecustombeauty.com); 2)
> crea un filtro que aplique automáticamente esa etiqueta a cualquier correo
> nuevo dirigido a esa dirección de grupo; 3) busca en mi bandeja de entrada
> los correos que ya tengo dirigidos a ese grupo y aplícales también la
> etiqueta, para dejarlos organizados desde ya. Hazlo grupo por grupo y al
> final dime qué etiquetas y filtros has creado.

Si en algún caso Gemini no puede crear la etiqueta o el filtro directamente,
devuelve los pasos exactos (nombre de la etiqueta, condición del filtro) para
crearlos a mano en Gmail → Configuración → Ver todos los ajustes →
Filtros y direcciones bloqueadas / Etiquetas — en dos minutos por grupo.

---

## 6. Anexo — Firmas de marca (despliegue centralizado)

Se detectaron discrepancias entre el directorio real de Google Workspace y
los datos usados para generar firmas (nombres/cuentas que no coincidían), que
se corrigieron antes del despliegue.

**Mecanismo:** script `push_signatures.py` (§8), que escribe la firma de
marca oficial de HCB directamente en el campo de firma de la propia entrada
"Enviar correo como" principal de cada usuario, usando delegación de dominio
**sin generar ni descargar ninguna clave de cuenta de servicio** (la cuenta
de servicio se impersona firmando JWT bajo demanda vía la API de IAM
Credentials). La cuenta de servicio temporal usada se eliminó al terminar,
por higiene de seguridad.

**Resultado:** 49 de 53 cuentas actualizadas correctamente. 4 casos
particulares documentados:

| Cuenta | Motivo |
|---|---|
| adriana.armesto@ | Credencial inválida / ID de usuario no reconocido |
| andrea.sandoval@ | Servicio de correo no habilitado en la cuenta |
| spacare2@ | Servicio de correo no habilitado en la cuenta |
| spacare3@ | Servicio de correo no habilitado en la cuenta |

---

## 7. Anexo — Seguridad de dispositivos móviles

Se crearon dos unidades organizativas para separar los dispositivos
corporativos de los dispositivos personales del equipo:

- **Dispositivos Corporativos (iPads)**
- **Dispositivos Corporativos (Android)**

Ambas pensadas para agrupar los móviles y tablets propiedad de la empresa,
marcados como *Company-owned* en Dispositivos → Móviles y endpoints →
Inventario propiedad de la empresa, exentos de las restricciones diseñadas
para los dispositivos personales.

![Unidades organizativas de dispositivos corporativos (iPads y Android)](../capturas/consola-admin/14-unidades-organizativas-android-ipads.jpg)

**Política diseñada para los teléfonos personales del equipo** (estéticas,
skin coaches, auxiliares), a aplicar por OU en Dispositivos → Móviles y
endpoints → Configuración → iOS/Android → Uso compartido de datos:

- Bloquear la descarga de contenido de Drive manteniendo la posibilidad de
  abrir/editar.
- Impedir guardar fotos o vídeos de trabajo en el carrete personal del
  teléfono (la subida de fotos propias no se ve afectada).
- Impedir compartir datos de trabajo a aplicaciones o cuentas personales
  (incluido el correo personal del dispositivo).

Dos limitaciones de plataforma, documentadas por Google, que aplican
independientemente de la configuración elegida:

- En un iPhone personal no supervisado no es técnicamente posible bloquear
  capturas de pantalla.
- La visibilidad de calendario "solo libre/ocupado" no se puede condicionar
  por tipo de dispositivo; solo mediante la visibilidad predeterminada del
  calendario y los permisos de uso compartido a nivel de calendario.

---

## 8. Scripts utilizados

Carpeta `scripts/` de esta entrega:

- **`push_signatures.py`** — despliega la firma de marca de HCB en la
  entrada principal "Enviar correo como" de cada usuario real. Usa
  delegación de dominio sin clave de cuenta de servicio (JWT firmado bajo
  demanda vía la API de IAM Credentials). Ver resultado en §6.
- **`provision_sendas.py`** — da de alta, para los miembros reales de los 10
  grupos de correo de HCB, un alias "Enviar correo como" pre-verificado hacia
  la dirección del grupo correspondiente, para que cada uno pueda enviar
  correo con remitente su grupo desde su propia cuenta. Ver detalle en §5.1.
  Mismo patrón de autenticación que el anterior.

Ninguno de los dos scripts contiene credenciales ni claves: ambos leen la
configuración y se autentican en el momento de ejecutarse, dentro de Cloud
Shell, usando la sesión ya autenticada de un administrador con el rol
necesario sobre la cuenta de servicio correspondiente.

---

## 9. Manuales y documentación ya entregada

Carpeta `manuales/` de esta entrega (todos con el formato de marca de
AndinaIt ya usado en el proyecto):

- Manual de administración de la consola — Google Workspace (HCB)
- Manual de uso de correo (Gmail) — HCB
- Manual de uso de Grupos — HCB
- Manual de administración de Gemini Enterprise — HCB
- Manual de migración de Box a Google Drive — HCB
- Manuales de administración y uso — Google Workspace (HCB) (paquete
  combinado de los anteriores)
- Formación Google Workspace y Gemini — Guion de sesión (HCB)
