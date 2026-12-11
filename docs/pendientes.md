# Pendientes

Cosas detectadas que quedan por arreglar o decidir. Al resolver una, bórrala de aquí.

## Por arreglar

- **`backend/scripts/reset_password.py` no valida la contraseña.** Acepta cualquier texto, mientras que la API exige 8+ caracteres, una mayúscula, un número y un símbolo (`validate_password_strength` en `app/schemas/validators.py`). Hacer que el script use la misma validación.
- **`test_booking_concurrency` escribe en la base de desarrollo** (usa `async_session_factory`, no la base de test) y no limpia: deja owners "Concurrency Owner" y apartamentos "Concurrency Apt", que pueden aparecer en la web pública. Moverlo a la base de test o limpiar al terminar.
- **Rate limit** en `GET /bookings/by-confirmation/{código}` (el código es de 8 caracteres hex y esa ruta es pública) y en `POST /auth/forgot-password`.
- **Owners de prueba en la base de desarrollo** (`bel+2@ejemplo.com`, `maria.owner@example.com`, "Concurrency Owner"): desactivarlos o limpiarlos antes de enseñar la demo.

## Flujo de reserva por solicitud (ver Decisión 044)

- Etapa 2: bandeja de solicitudes en el panel (aprobar / rechazar), con aviso de solapes ordenadas por fecha de solicitud, y email de rechazo al huésped.
- Etapa 3: email de aprobación con enlace de pago propio (`/pagar/<token>`) que crea la sesión de Stripe al momento.
- Etapa 4: caducidad automática a las 24 h de las reservas aprobadas y sin pagar, con email al huésped y recordatorio previo.
- Etapa 5: textos, tests y documentación.
- El calendario del panel (`calendar.vue`) solo carga reservas `confirmed`: añadir las `approved`.

## Antes de producción

- SMTP: pasar de Gmail a un proveedor transaccional con dominio propio (SPF, DKIM, DMARC).
- Stripe Connect para repartir cobros entre los 6 propietarios.
- iCal es por sondeo: riesgo de doble reserva con Booking. El propietario debe cerrar las fechas a mano en Booking al aprobar.
- SEO avanzado (sitemap, robots, schema.org, `baseUrl` de i18n).
- Contenido real de Nosotros y Entorno.
- Decidir si se exige 2FA a los propietarios.
