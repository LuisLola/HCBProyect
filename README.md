# Entrega de cierre de proyecto — Google Workspace & migraciones (HCB)

Esta carpeta es el paquete de cierre del proyecto de migración a Google Workspace
de Haute Custom Beauty (HCB), listo para compartir con el cliente.

## Contenido

- **`docs/cierre-proyecto-HCB.md`** — documento técnico principal: qué se hizo,
  cómo, con qué herramientas, tiempos estimados y qué queda pendiente.
- **`manuales/`** — los manuales de uso y administración ya entregados
  (branding AndinaIt), en PDF.
- **`capturas/consola-admin/`** — capturas de la consola de administración de
  Google Workspace (importación de correo, unidades organizativas, roles,
  Gemini Enterprise).
- **`capturas/andinaconectors-box-drive/`** — capturas de la aplicación interna
  de AndinaIt usada para migrar Box → Google Drive.
- **`scripts/`** — los scripts usados para automatizar tareas puntuales
  (firmas de marca, alias de grupos). Son scripts de uso interno de AndinaIt;
  no contienen credenciales.
- **`plantillas-csv/`** — plantillas y ficheros CSV *sin datos sensibles* usados
  durante el proyecto (mapeos, plantillas de importación).

## Importante — seguridad

Esta carpeta **no incluye el código fuente de la aplicación AndinaConectors**
(el conector Box → Drive vive en el resto de este repositorio); solo
documentación, capturas y los dos scripts puntuales de aprovisionamiento.

Al hacer commit de esto (o de cualquier otra cosa de este proyecto) a un
repositorio que se vaya a compartir con el cliente, **no incluyas nunca**
estos ficheros de `/mnt/user-data/outputs/` ni ningún otro con el mismo
contenido, porque tienen contraseñas reales en texto plano:

- `HCB_import_imap_cuentas.csv`
- `HCB_import_restantes_a_accounting.csv`
- `migracion_imap_pendientes_corregido.csv`
- `HCB_Usuarios_Pendientes.csv`
- `HCB_Credenciales_GSuite.xlsx`

Los CSV de `plantillas-csv/` en esta carpeta sí son seguros: no tienen
contraseñas reales (usan la columna vacía o el placeholder
`RELLENAR_CONTRASEÑA_TEMPORAL`).
