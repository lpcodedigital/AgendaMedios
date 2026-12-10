# Misión y principios de AgendaMedios

- **Estado:** aprobado por el Product Owner.
- **Fecha:** 2026-12-09.
- **Responsable de mantenimiento:** Lead Planner.

## 1. Misión

Centralizar en un sistema web privado el directorio de reporteros y medios, el registro de pagos realizados y sus evidencias digitales, ofreciendo consulta, trazabilidad y reportes confiables sin depender de archivos físicos dispersos ni hojas de cálculo individuales.

## 2. Propósito

AgendaMedios existe para que un equipo pequeño pueda:

- Mantener información organizada y localizable de reporteros y medios.
- Registrar pagos y asociarlos con sus comprobantes.
- Consultar evidencias con rapidez y precisión.
- Obtener indicadores y exportaciones sin duplicar capturas.
- Conservar evidencia de auditoría de las operaciones realizadas por los usuarios.

## 3. Principios no negociables

### Privacidad y acceso mínimo

El sistema será completamente privado. No existirá autoregistro. El acceso y las acciones estarán limitados por autenticación, roles y permisos. Los módulos de usuarios y auditoría serán exclusivos de administradores.

### Confidencialidad de la información y las evidencias

Los datos de contacto, cuentas, pagos y archivos adjuntos no se expondrán públicamente. Las evidencias se descargarán únicamente mediante controles de autorización. Los secretos nunca se almacenarán en el repositorio, especificaciones, logs o historial.

### Trazabilidad

Las operaciones definidas en el alcance conservarán usuario, fecha y hora. La eliminación será física y exclusiva de administradores, pero el evento de eliminación permanecerá en un historial de auditoría independiente.

### Simplicidad mantenible

Se utilizará un monolito modular Django MVT. No se introducirán microservicios, SPA, Clean Architecture completa, colas, motores de búsqueda ni patrones adicionales sin una necesidad demostrada y aprobación del Product Owner.

### Evidencia antes que suposiciones

Las reglas de negocio proceden del Product Owner. Las decisiones técnicas y APIs se verifican con Context7 y documentación oficial. Ningún agente inventará campos, relaciones, estados, dependencias o criterios de aceptación.

### Calidad verificable

Ninguna tarea se considerará completada sin superar `scripts/verify.sh`, la revisión independiente y los gates humanos aplicables.

## 4. Alcance durable de la versión actual

- **Directorio:** gestión y consulta de reporteros y medios, contactos, cuentas y datos relacionados aprobados.
- **Pagos:** registro de pagos ya realizados, periodos, montos y evidencias digitales.
- **Usuarios y seguridad:** autenticación, roles, administración de cuentas y restablecimiento de contraseñas.
- **Auditoría:** registro y consulta administrativa de las operaciones aprobadas.
- **Reportes y dashboard:** consultas filtradas, exportación a Excel/PDF e indicadores calculados por periodo.
- **Infraestructura:** ejecución local y en VPS mediante Docker Compose, con configuración development, testing y production.

## 5. No objetivos de la versión actual

- Importar el Excel existente.
- Ejecutar pagos o integrarse con instituciones bancarias.
- Interpretar comprobantes mediante OCR.
- Gestionar estados o aprobaciones de pagos.
- Ofrecer autoregistro o recuperación de contraseña por correo.
- Implementar un mecanismo de respaldos adicional al ya existente en el VPS.
- Crear una API pública, aplicación móvil nativa o frontend independiente.
- Automatizar decisiones del Product Owner ni permitir agentes autónomos fuera del harness.

## 6. Gobierno

Esta misión fija límites y principios, no diseños de implementación. Los campos, reglas concretas y criterios verificables se definen en las especificaciones de cada feature. Cualquier cambio de alcance requiere aprobación del Product Owner y una entrada fechada que indique qué texto o decisión reemplaza.

## Registro de cambios

- **2026-12-09:** documento inicial derivado del descubrimiento aprobado. No reemplaza una constitución anterior.
