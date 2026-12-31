<p align="center"><img src="assets/logo.png" alt="Logo de SteamOS Deck Flasher" width="128"></p>

<h1 align="center">SteamOS Deck Flasher</h1>

<p align="center">
  <a href="LICENSE"><img alt="Licencia: MIT" src="https://img.shields.io/badge/license-MIT-green.svg"></a>
  <img alt="Python 3.8+" src="https://img.shields.io/badge/python-3.8%2B-blue.svg">
  <img alt="Plataforma: Windows | Linux" src="https://img.shields.io/badge/platform-Windows%20%7C%20Linux-lightgrey.svg">
</p>

<p align="center"><a href="README.md">English</a> | Español</p>

Un asistente gratuito y de código abierto (MIT), con interfaz oscura y también línea de comandos, que crea una **unidad USB de recuperación / reinstalación de SteamOS** para la Steam Deck a partir de la imagen oficial de Valve. Funciona en Windows y Linux, no necesita nada más que la biblioteca estándar de Python y **simula por defecto**: no se escribe nada en ninguna unidad hasta que desactivas la simulación y escribes el identificador del dispositivo.

> **Estado: 0.1.0, versión previa.** Todo se ha probado solo en simulación, con dispositivos falsos y una imagen falsa. **No** se ha probado con un USB real, una Steam Deck real, Windows real ni una descarga real de Valve. Lee [Verificado y NO verificado](#verificado-y-no-verificado) antes de confiarle una unidad.

## Contenido

[Características](#características) · [Cómo funciona](#cómo-funciona) · [Capturas](#capturas-de-pantalla) · [Instalación](#instalación) · [Línea de comandos](#línea-de-comandos) · [Modelo de seguridad](#modelo-de-seguridad) · [Integridad](#integridad-qué-se-comprueba-y-qué-no) · [Verificado y NO verificado](#verificado-y-no-verificado) · [Antecedentes](#antecedentes--por-qué-existe) · [Cómo arrancar](#cómo-arrancar-el-usb-en-una-steam-deck) · [Hoja de ruta](#hoja-de-ruta) · [Contribuir](#contribuir) · [Apoyo](#apoya-el-proyecto) · [CI](#nota-sobre-ci) · [Licencia](#licencia)

## Características

- Asistente de cinco páginas (Bienvenida, Imagen, Unidad USB, Escritura, Fin) en español e inglés, con interfaz oscura.
- Encuentra la imagen de recuperación oficial más reciente en el servidor de Valve, o usa un archivo que ya tengas (`.img.bz2`, `.img.zip` o `.img` sin comprimir).
- Muestra el EULA de Steam y exige aceptarlo **antes** de descargar nada.
- Descarga reanudable que solo habla con el servidor oficial de imágenes de Valve por HTTPS (se vuelve a comprobar en cada redirección).
- Comprobación de integridad del archivo (descompresión completa y sumas internas) y comparación opcional con un SHA-256 que tú aportes.
- Solo lista las unidades que es seguro ofrecer; el disco del sistema nunca se ofrece.
- Confirmación escribiendo el identificador exacto del dispositivo, escritura en bruto por bloques, `fsync` y **verificación por relectura con SHA-256**.
- Motor de línea de comandos con códigos de salida documentados, para scripts y equipos sin pantalla.
- Solo biblioteca estándar. Sin telemetría. La imagen nunca se incluye.

## Cómo funciona

1. **Elige la familia de dispositivo** (Steam Deck, Steam Machine o Steam Frame; el proyecto está pensado en torno a la Deck).
2. **Consigue la imagen**: marca la casilla del EULA y descarga, o elige un archivo local. El archivo se descomprime por completo y se comprueba.
3. **Elige la unidad USB** de la lista segura y escribe su identificador para confirmar.
4. **Escritura**: se ejecuta el plan (desmontar, escribir, sincronizar, releer); se muestran progreso, lista de pasos y registro.
5. **Fin**: instrucciones de arranque para el dispositivo.

Hay una explicación técnica más larga en [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) (en inglés).

## Capturas de pantalla

Capturas reales hechas con una pantalla virtual (Xvfb) y datos **simulados**: un archivo diminuto generado y una unidad falsa. No aparece ninguna unidad real ni imagen de Valve, y ninguna persona las ha revisado visualmente.

| | |
|---|---|
| ![captura de pantalla: página de Bienvenida](docs/screenshots/page-1-welcome.png) | ![captura de pantalla: página de Imagen](docs/screenshots/page-2-image.png) |
| ![captura de pantalla: página de Unidad USB](docs/screenshots/page-3-usb.png) | ![captura de pantalla: página de Escritura, ejecución simulada](docs/screenshots/page-4-write.png) |
| ![captura de pantalla: página Fin tras una ejecución simulada](docs/screenshots/page-5-done.png) | |

Las capturas muestran la interfaz en inglés.

### Maquetas

Ilustraciones SVG hechas a mano (generadas por [`tools/make_mockups.py`](tools/make_mockups.py) a partir de los colores del tema y los textos en inglés). **Son maquetas / ilustraciones, no capturas de pantalla**; las unidades, nombres y cifras que aparecen son inventados, y tampoco se han revisado visualmente.

| | |
|---|---|
| ![maqueta / ilustración, no es una captura: Bienvenida](docs/mockups/page-1-welcome.svg) | ![maqueta / ilustración, no es una captura: Imagen](docs/mockups/page-2-image.svg) |
| ![maqueta / ilustración, no es una captura: Unidad USB con la confirmación escrita](docs/mockups/page-3-usb.svg) | ![maqueta / ilustración, no es una captura: Escritura](docs/mockups/page-4-write.svg) |
| ![maqueta / ilustración, no es una captura: Fin](docs/mockups/page-5-done.svg) | |

## Instalación

Necesitas Python 3.8 o superior (3.8 es el mínimo declarado y **no** se ha probado; ver más abajo). La interfaz gráfica también necesita `tkinter` (en Debian/Ubuntu: el paquete `python3-tk`) y una pantalla; la línea de comandos no.

```
git clone https://github.com/lordciber12/steamos-deck-flasher
cd steamos-deck-flasher
pip install .
python -m steamos_deck_flasher        # abre la interfaz; igual que: steamos-deck-flasher gui
```

Sin instalar, desde el repositorio clonado: `PYTHONPATH=src python -m steamos_deck_flasher` (en PowerShell de Windows: `$env:PYTHONPATH="src"; python -m steamos_deck_flasher`).

El paquete no está publicado en PyPI. Se puede construir una rueda (wheel) en local con `python -m pip wheel . --no-deps`; en [docs/PACKAGING.md](docs/PACKAGING.md) (en inglés) están eso, el zip de publicación y una receta opcional de PyInstaller.

**Las escrituras reales requieren root (Linux) o Administrador (Windows).** El programa nunca se eleva por sí mismo ni pide ni guarda contraseñas: inícialo tú de ese modo (por ejemplo con `sudo`, o «Ejecutar como administrador»). La simulación no requiere permisos especiales. Que una sesión gráfica como root pueda abrir una ventana en tu escritorio depende de tu configuración y no se ha probado; la línea de comandos funciona en ambos casos.

Define `STEAMOS_DECK_FLASHER_SIMULATE=1` para fijar la simulación en ACTIVADA (mientras esté definida no se puede escribir). `STEAMOS_DECK_FLASHER_LANG=es` o `en` (o `--lang`) elige el idioma de los mensajes.

## Línea de comandos

`steamos-deck-flasher --help` lo lista todo. La opción global `--lang es|en` va antes del subcomando.

```
steamos-deck-flasher version
steamos-deck-flasher gui                                   # igual que ejecutarlo sin argumentos

# Qué hay en el servidor de Valve (lo más nuevo por familia; si no se puede leer el índice usa una entrada fija, posiblemente anticuada)
steamos-deck-flasher catalog
steamos-deck-flasher catalog --all --format zip --json
steamos-deck-flasher catalog --offline                     # sin red, solo la entrada fija

# Descargar (se niega si no pasas la opción que significa que leíste y aceptas el EULA de Steam)
steamos-deck-flasher download --accept-valve-eula --family deck --dest ~/Downloads
steamos-deck-flasher download --accept-valve-eula --url https://steamdeck-images.steamos.cloud/recovery/<archivo>.img.bz2

# Comprobar un archivo; --sha256 es un hash que TÚ conseguiste por otra vía (del archivo o de la imagen descomprimida)
steamos-deck-flasher verify ~/Downloads/<archivo>.img.bz2
steamos-deck-flasher verify ~/Downloads/<archivo>.img.bz2 --sha256 <64 caracteres hexadecimales>

# Dispositivos que es seguro ofrecer; --all muestra todos los discos con el motivo del rechazo
steamos-deck-flasher list-devices
steamos-deck-flasher list-devices --all --json

# Escribir. Sin --write solo imprime el plan.
steamos-deck-flasher write --image <archivo>.img.bz2 --device /dev/sdX
# Con --write: comprobación de integridad, confirmación escrita y una ejecución SIMULADA (no se escribe nada)
steamos-deck-flasher write --image <archivo>.img.bz2 --device /dev/sdX --write
# Escritura real: añade --no-simulate, ejecuta como root/Administrador y escribe el identificador cuando se pida
sudo steamos-deck-flasher write --image <archivo>.img.bz2 --device /dev/sdX --write --no-simulate
```

En Windows los identificadores son como `PhysicalDrive2`. `--allow-fixed-disk` (en `list-devices` y `write`) ofrece también discos no extraíbles que no sean el del sistema; evítalo salvo que sepas por qué lo necesitas.

Códigos de salida: `0` correcto, `1` error, `2` uso incorrecto, `3` EULA no aceptado, `4` falló la comprobación de integridad, `5` rechazado por seguridad, `6` no confirmado, `7` requiere root/Administrador, `130` cancelado.

## Modelo de seguridad

- **Confirmación escrita, sin valor por defecto.** La interfaz pide el identificador exacto del dispositivo (por ejemplo `/dev/sdb`) cada vez que se entra en la página de USB. La línea de comandos acepta el identificador exacto o la etiqueta «modelo + tamaño» si no es ambigua. «sí», «todo», una entrada vacía y el fin de entrada significan no. No existe «sí a todo».
- **El disco del sistema en uso nunca se ofrece**, ni siquiera con `--allow-fixed-disk`. En Linux un disco se considera del sistema si él o cualquiera de sus particiones está montado en `/`, `/boot`, `/efi`, `/home`, `/var`, `/usr`, `/etc`, `/opt` y similares, o es swap. En Windows es el disco marcado como arranque/sistema o el que contiene `C:`.
- **Los discos fijos están ocultos por defecto.** Solo se listan unidades extraíbles / USB / de clase SD de al menos 8 GB y con espacio para la imagen. Esto también protege la unidad interna de una Steam Deck si ejecutas esta herramienta en ella: es un disco NVMe fijo que contiene el sistema en ejecución, así que queda oculto por doble motivo. No hay código que reconozca «una Steam Deck»; la protección son esas dos reglas. La ranura microSD de la Deck cuenta como extraíble y lleva un aviso, así que comprueba qué tarjeta eliges.
- **La simulación es lo predeterminado.** La interfaz arranca con el interruptor de Simulación activado; la línea de comandos simula salvo que pases `--no-simulate`; `STEAMOS_DECK_FLASHER_SIMULATE=1` la fuerza en todas partes. Una simulación no ejecuta ningún comando ni abre ningún dispositivo, y la página final dice claramente que el USB no arrancará.
- **EULA antes de descargar.** La imagen es software de Valve bajo el EULA de Steam, así que hay que aceptarlo antes (casilla en la interfaz, `--accept-valve-eula` en la línea de comandos).
- **Solo el servidor oficial.** Las descargas deben ser HTTPS al servidor de imágenes de Valve, comprobado de nuevo en cada redirección.
- **El dispositivo se vuelve a comprobar justo antes de una escritura real**; si cambió o ya no es seguro, la ejecución se detiene.
- **Verificación por relectura.** Tras escribir, se relee la unidad y se compara su SHA-256 con lo escrito. Una diferencia se notifica como fallo.
- **Los comandos son listas de argumentos, nunca cadenas de shell**, y un identificador de dispositivo debe cumplir un patrón estricto antes de poder aparecer en uno.
- **Sin telemetría.** El único tráfico de red es leer el índice de imágenes de Valve y descargar la imagen de su servidor. Sin analítica, sin comprobación de actualizaciones, sin cuentas.
- **La imagen nunca se incluye** ni se replica en este proyecto.

## Integridad: qué se comprueba y qué no

Valve **no** publica un hash de las imágenes de recuperación, así que esta herramienta no puede decirte que el archivo sea auténtico.

Lo que hace:

- Descomprime el archivo por completo y se apoya en las sumas internas de bz2 / zip para detectar corrupción o truncamiento.
- Calcula el SHA-256 del archivo y de la imagen descomprimida y muestra ambos.
- Si pegas o pasas un SHA-256 que conseguiste de una fuente de confianza, indica si coincide con alguna de las dos formas.
- Muestra siempre un aviso: «NO comparado con un hash de Valve».

Lo que no hace: demostrar que la imagen viene realmente de Valve. Es tan fiable como el servidor oficial de descarga y tu conexión con él (HTTPS). Un `.img` sin comprimir no tiene suma interna, por eso se indica «legible», no «íntegro».

## Verificado y NO verificado

**Verificado** (ejecuciones registradas, ver el registro de cambios y la pull request que introdujo este README):

- La batería de pruebas unitarias, que ejecuta el motor en simulación con dispositivos falsos, ejecutores de comandos falsos y una imagen falsa.
- Las pruebas de humo de la interfaz bajo `xvfb-run` (pantalla virtual): se recorren las cinco páginas en simulación.

**NO verificado:**

- Una escritura en un **USB real**.
- Una **Steam Deck real**: arrancar una unidad hecha con esta herramienta, y ejecutar la herramienta en una Deck.
- **Windows real** (listado de discos con PowerShell, `Clear-Disk`, acceso en bruto al dispositivo, comprobación de administrador).
- Una **descarga real** de una imagen de Valve (el descargador solo se ha ejecutado contra servidores/lectores falsos).
- **Python 3.8** (las pruebas se ejecutaron solo con un Python más nuevo).
- **Revisión visual humana** de la interfaz, las capturas y las maquetas.
- **CI**: no hay ninguna en marcha; ver la [nota sobre CI](#nota-sobre-ci).

Trata la primera escritura real como un experimento: usa una unidad sin nada que te importe y ten copia de seguridad de los datos de tu Deck.

## Antecedentes / por qué existe

Los datos siguientes son los conocidos a 30 dic 2026; consulta las páginas enlazadas para ver su estado actual. Cada una de estas opciones es una forma legítima de hacer el trabajo.

- **La guía de Valve** (instrucciones de recuperación de SteamOS) recomienda escribir la imagen con herramientas como Rufus o balenaEtcher, o en Linux con `bzcat` canalizado a `dd`. Son herramientas maduras y de propósito general. El precio de esa generalidad es que no saben nada de SteamOS: tú buscas y descargas la imagen y eliges la unidad de destino.
- **[ryanrudolfoba/SteamOS-Recovery-Downloader-and-Flasher](https://github.com/ryanrudolfoba/SteamOS-Recovery-Downloader-and-Flasher)** es un script de bash pensado para ejecutarse en la propia Steam Deck, lo cual es cómodo si no tienes otro ordenador. En la revisión que leímos comprueba la descarga con un MD5 fijo en el código (hay que actualizarlo cada vez que Valve cambia la imagen) y escribe en `/dev/sda` (depende de que sea tu USB). Es un compromiso razonable para un script pequeño, pero no es lo que hace este proyecto.
- **[pathartl/SteamDeck.Recovery.VHD](https://github.com/pathartl/SteamDeck.Recovery.VHD)** convierte automáticamente la última imagen de recuperación en un VHD para dispositivos multiarranque tipo IODD. Resuelve otro problema (un dispositivo IODD en lugar de un USB).
- **Ventoy** es popular para memorias multiarranque, pero Valve no lo admite para la recuperación de SteamOS, así que no sustituye a una imagen escrita directamente.

SteamOS Deck Flasher apunta al hueco entre ellas: un asistente para Windows y Linux que encuentra la imagen oficial, te hace aceptar el EULA, ofrece solo unidades seguras, pide una confirmación escrita, verifica por relectura y es sincero sobre lo que no pudo comprobar. No está respaldado por Valve ni afiliado a ella.

## Cómo arrancar el USB en una Steam Deck

1. Apaga la Deck por completo (no en suspensión) y conecta la unidad USB.
2. Mantén pulsado **Bajar volumen**, pulsa **Encendido** y suelta ambos cuando oigas el tono.
3. En el menú de arranque, elige la unidad USB.
4. En el menú de recuperación elige una opción (Valve las muestra en inglés):
   - **Re-image**: **borra todo**, juegos y datos incluidos.
   - **Repair** / reinstalar: intenta conservar tus juegos y datos.
   - **Recovery tools**: herramientas extra de diagnóstico.

Para la Steam Machine y la Steam Frame, la página final solo da pasos genéricos y enlaza la página de recuperación de Valve, porque aquí no se pudieron confirmar sus combinaciones de teclas ni los textos del menú. Página de Valve: <https://help.steampowered.com/en/faqs/view/1B71-EDF2-EB6D-2BB3>.

## Hoja de ruta

Ideas, no promesas:

- Hacer las pruebas con hardware real indicadas arriba y corregir lo que aparezca.
- Imágenes de SteamOS para otras consolas portátiles, como la Lenovo Legion Go S.
- Recuperación de la Steam Frame mediante QDL (Valve la documenta; esta herramienta no la hace).
- Desplazamiento para muchas tarjetas de unidad en la página de USB (límite conocido: más de unas cuatro se salen con el tamaño mínimo de ventana).
- Listar dispositivos fuera del hilo de la interfaz.

## Contribuir

Se agradecen informes de errores, correcciones e informes de pruebas con hardware real; ahora mismo lo más valioso son los informes de ejecuciones con USB, Deck y Windows reales. Mira [CONTRIBUTING.md](CONTRIBUTING.md) para ejecutar las pruebas y las reglas básicas (en inglés), y [SECURITY.md](SECURITY.md) para informar de una vulnerabilidad.

```
PYTHONPATH=src python -m unittest discover        # las pruebas de humo de la interfaz se omiten sin pantalla
xvfb-run -a python -m unittest discover           # con pantalla virtual (Linux)
```

## Apoya el proyecto

La herramienta es gratuita y seguirá siéndolo. Si quieres apoyarla, estos son marcadores **aún sin configurar**:

- GitHub Sponsors: TODO
- Ko-fi: TODO
- PayPal: TODO

[`ci/FUNDING.yml.example`](ci/FUNDING.yml.example) es una plantilla para el botón de patrocinio de GitHub; el propietario del repositorio debe copiarla a `.github/FUNDING.yml` y poner identificadores reales.

## Nota sobre CI

Todavía no hay integración continua en marcha. Hay una plantilla de flujo de trabajo en [`ci/github-workflows/tests.yml`](ci/github-workflows/tests.yml) (Ubuntu y Windows, Python 3.8 y 3.12). Está fuera de `.github/` porque aquí no se permite que los cambios automáticos toquen esa carpeta, así que **el propietario del repositorio debe copiarla a `.github/workflows/tests.yml`**. Hasta que alguien lo haga y pase, lo de Python 3.8 y Windows sigue sin verificar.

## Licencia

[MIT](LICENSE). © 2026 Anthony Atencio / ElementX Corporation. «Steam», «Steam Deck» y «SteamOS» son marcas de Valve Corporation; este proyecto es independiente y la imagen de SteamOS es software de Valve bajo el EULA de Steam.
