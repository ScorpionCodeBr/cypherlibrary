# CypherLibrary (LIV) — La Biblioteca Incensurable

**En una línea:** LIV es una biblioteca descentralizada e incensurable — libros replicados punto a punto (P2P) por voluntarios, verificados por hash, legibles sin conexión, sin cuentas y sin servidor central.

**[⬇ Descargar LIV (instalador para Windows y otras opciones)](https://scorpioncodebr.github.io/cypherlibrary/#baixar)**
· **[Visitar el sitio / leer en el navegador](https://scorpioncodebr.github.io/cypherlibrary/)**
· [English](README.md) · [Português](README.pt-BR.md) · [Cómo ayudar](#cómo-ayudar)

![La estantería del lector LIV con obras cargadas](docs/screenshot-shelf.png)

*Captura de pantalla: la estantería del lector con obras (el diseño visual se sigue refinando, por lo que algunos detalles pueden cambiar).*

**La red, en palabras simples (opcional, desactivada por defecto):** tu copia de LIV comienza como una estantería privada en tu propia computadora. Si activas la red — un solo botón, explicado antes de pulsarlo — tu estantería encuentra otras estanterías LIV por sí sola, intercambian catálogos cada pocos minutos y las obras que otras personas añadieron aparecen en tu catálogo para descargarlas y leerlas, cada copia verificada por hash. Las obras que añades viajan de la misma forma a otras estanterías. Nadie necesita permiso, una cuenta ni un servidor central.

**Límites honestos, desde el principio:** aún **no existe una gran red viva de voluntarios** — la malla existe entre las estanterías que la gente realmente conecta, y cada estantería conectada la hace más real. El descubrimiento y el NAT tienen límites reales: detrás de un carrier-grade NAT otras estanterías pueden no alcanzar la tuya directamente (aunque la tuya sí puede descargar de estanterías alcanzables), y una obra se descarga únicamente mientras alguien que la guarda esté en línea. Si ningún nodo conserva una obra, desaparece. El instalador de Windows aún no cuenta con firma digital comercial (EV), por lo que Windows puede mostrar un aviso de SmartScreen; el sitio publica el `SHA-256` oficial y el instalador `.exe` de 64 bits se verifica automáticamente en Windows real en GitHub Actions.

## Cómo ayudar

Caminos concretos, con código o sin código — consulta también [CONTRIBUTING.md](CONTRIBUTING.md) y los [good first issues](https://github.com/ScorpionCodeBr/cypherlibrary/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22):

- **Mantén una estantería / nodo.** Instala LIV, activa la red si lo deseas y guarda copias de las obras que te importan. Muchas estanterías pequeñas superan a unas pocas grandes.
- **Prueba el instalador de Windows** en una máquina Windows real y reporta cualquier fricción encontrada.
- **Añade una obra de dominio público** con registros honestos de derechos y procedencia.
- **Traduce** la documentación, el sitio o la interfaz del lector.
- **Escribe código** — lector, EPUB, accesibilidad, sincronización. Pruebas: `python3 -m pytest tests/ -v`.
- **Revisa la seguridad** — lee [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) y [docs/SECURITY_REVIEW.md](docs/SECURITY_REVIEW.md) e intenta romper las invariantes.

Sitio ↔ repositorio: el sitio vive en <https://scorpioncodebr.github.io/cypherlibrary/> y este repositorio en <https://github.com/ScorpionCodeBr/cypherlibrary>.

---

**Una biblioteca que nadie puede quemar.**

Los libros desaparecen de formas cotidianas: una editorial cierra, una plataforma retira un título, un servidor es incautado, un país prohíbe una obra o un archivo se corrompe en el único disco que lo guardaba. CypherLibrary es una biblioteca sin edificio y sin dueño. Cada obra se identifica por la huella criptográfica de su contenido (`cl1-<sha256>`), se describe en un catálogo que los voluntarios replican y se almacena en fragmentos verificables en las estanterías de quienes eligen conservarla.

> **Una biblioteca no es un lugar. Es la promesa de que existen copias y una forma de probar que son reales.**

Sin empresa. Sin servidor central. Sin cuentas. Solo hashes, firmas, filtros locales antispam y voluntarios.

## Documentación principal

- 📜 **[Manifiesto](docs/MANIFESTO.md)** — por qué existe este proyecto.
- 📐 **[Especificación del Protocolo](docs/SPEC.md)** — obras, fragmentos, catálogo, colecciones y sincronización.
- 🕶️ **[Modelo de Amenazas](docs/THREAT_MODEL.md)** — qué resiste el sistema y cuáles son sus límites honestos.
- 🔎 **[Paquete de Revisión de Seguridad](docs/SECURITY_REVIEW.md)** — invariantes, pruebas y reproducción.
- 🗺️ **[Hoja de Ruta](ROADMAP.md)** — qué añade cada versión.

## Cómo funciona en 3 pasos

1. **Añade una obra.** Un libro o documento (PDF, EPUB, TXT, MD u otro formato conocido) se divide en fragmentos verificables y se nombra por su hash de contenido (`cl1-<sha256>`). El mismo archivo siempre recibe el mismo identificador en todos los nodos.
2. **Lee sin conexión.** Todo funciona localmente en tu equipo, en tu propia ventana, sin depender de internet ni de cuentas externas.
3. **Replica con voluntarios (opcional).** Si activas la sincronización P2P, las estanterías intercambian catálogos firmados, aplican políticas locales antispam/seguridad (`safety.py`) y preservan copias íntegras verificadas criptográficamente.

*Para la referencia técnica completa y detallada de comandos CLI, empaquetado y arquitectura, consulta la edición completa en [English (README.md)](README.md) o [Português (README.pt-BR.md)](README.pt-BR.md).*
