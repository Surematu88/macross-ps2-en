# Herramientas de traducción — Chou Jikuu Yousai Macross (PS2)

🇪🇸 Español | 🇬🇧 [English](#english)

Scripts para traducir *Chou Jikuu Yousai Macross* (SLPM-654.05) a cualquier idioma que use el alfabeto latino. Son los mismos con que se hizo la traducción al español, limpiados para que sirvan con otra traducción. **No incluyen texto del juego**: el texto se saca de tu propia ISO.

**Licencia:** los scripts de esta carpeta tienen licencia MIT (ver [LICENSE](LICENSE)). La licencia cubre solo los scripts, no el juego, sus textos, sus imágenes ni la ISO, que son de sus dueños.

## Contenido

| Archivo | Para qué sirve |
|---|---|
| `traducir.py` | Cadena completa: `extraer` (ISO → planillas CSV) y `construir` (planillas → ISO). |
| `config.json` | Todos los parámetros: offsets, tabla de caracteres, tamaños de recuadro, parches del ejecutable. |
| `bootdat.py` | Extrae e inserta el texto de `BOOTDAT.CMP` (diálogos, menús, misiones). |
| `parche_exe.py` | Parches del ejecutable: avance de letra, letras proporcionales, textos del sistema y parches de `config.json`. |
| `fuente.py` | Agrega letras acentuadas a la fuente y calcula el ancho de cada letra. |
| `cricmp.py` | Descompresor y compresor CRICMP 2.10 (archivos `.CMP`). |
| `iso_parche.py` | Escribe los archivos nuevos dentro de una copia de la ISO (y dentro de los `.CVM`). |
| `comun.py` | Funciones compartidas (config, formato MRG, codificación). |
| `graficos.py`, `tim2.py` | Extraen y reinsertan las imágenes TIM2 de los `.CMP` como PNG. |
| `cargas.py` | Reinserta las 20 pantallas de carga (`LOAD_xx.CMP`) desde PNG, con paleta nueva de 256 colores. |

Requisitos: Python 3.8 o más nuevo. `graficos.py` y `tim2.py` necesitan además Pillow (`pip install pillow`). Para el parche final: `xdelta3`.

## De la ISO original al parche xdelta, paso a paso

1. **Extrae el texto** de tu ISO japonesa (MD5 `026bd41c9f3b0d55346ad634251eed51`):
   ```bash
   python3 traducir.py extraer "Chou Jikuu Yousai Macross (Japan).iso" trabajo
   ```
   Se crean:
   - `trabajo/texto_bootdat.csv`: 3.081 cadenas, con las columnas `id`, `codigo`, `original` y `traduccion`.
   - `trabajo/texto_exe.csv`: 70 textos del sistema, con las columnas `direccion`, `original`, `bytes_max` y `traduccion`.
   - `trabajo/original/`: los archivos de la ISO que se van a modificar.
2. **Traduce**: llena solo la columna `traduccion` (UTF-8). Una celda vacía deja el texto original. No cambies `id`, `codigo` ni `direccion`. Se puede editar con LibreOffice Calc (al abrir: UTF-8, separado por comas) o con cualquier editor.
3. **Adapta `config.json`** a tu idioma si hace falta: letras acentuadas (`fuente.mapa`), tamaño de los recuadros (`bootdat.cajas`) y parches opcionales (`parches_exe`).
4. **Construye la ISO**:
   ```bash
   python3 traducir.py construir "Chou Jikuu Yousai Macross (Japan).iso" trabajo "Macross (traducido).iso"
   ```
   Revisa los `AVISO ... no cabe`: esa línea no entra en su recuadro y hay que acortarla.
5. **(Opcional) Imágenes**: `python3 traducir.py extraer <iso> trabajo --todo` copia todos los archivos de `JPN.CVM` y `BIN.CVM`. Con `graficos.py extraer` sacas las imágenes como PNG; las editas y con `graficos.py insertar` armas el `.CMP` nuevo. Si lo dejas en `trabajo/parcheado/JPN/` (o `BIN/`), el paso 4 lo mete en la ISO.
   - **Pantallas de carga**: las 20 finales de la v1.0 están en `arte/pantallas_carga/` (1448×1086, 4:3) como base editable, por ejemplo para traducir "Cargando...". No hay versiones sin ese texto: hay que taparlo y escribir encima. Para reinsertarlas: `python3 cargas.py trabajo/original/BIN ../arte/pantallas_carga trabajo/parcheado/BIN`. El script escala cada PNG a 512×392, lo pone en las filas 28–419 de la textura de 512×512 y arma una paleta nueva de 256 colores (`graficos.py` no sirve aquí porque conserva la paleta original). Con las imágenes de la carpeta, los 20 `.CMP` salen idénticos byte a byte a los de la v1.0.
6. **Prueba** la ISO en PCSX2 y en una PS2 real.
7. **Crea el parche** para publicar sin distribuir el juego:
   ```bash
   xdelta3 -e -9 -S djw -B 1610612736 -s "Chou Jikuu Yousai Macross (Japan).iso" "Macross (traducido).iso" Macross_traducido.xdelta
   ```
   `-B 1610612736` (1,5 GB) hace que xdelta vea la ISO entera como ventana, porque la ISO modificada mueve archivos al final.

## Estructura del disco

| Archivo | Qué es |
|---|---|
| `SLPM_654.05` | Ejecutable (ELF MIPS, little endian, **con símbolos**: los nombres de funciones de este documento salen de ahí). |
| `CRSDAT.MRG` | Fuente del texto y piezas de la pantalla de memory card. Hay una copia idéntica en `JPN.CVM`; se reemplazan las dos. |
| `JPN.CVM` | Contenedor con todo lo localizable: texto (`BOOTDAT.CMP`), menús, sesiones informativas, título, HUD. |
| `BIN.CVM` | Pantallas de carga `LOAD_xx.CMP` y otros datos. |
| `MOV.CVM` | Videos Sofdec (`TTL01.SFD` = fondo del título). |
| `ADXJ.CVM` | Voces (ADX). No tienen texto. |
| `ETC.CVM` | Vacío (ceros). |

**`.CVM` (CRI ROFS):** cabecera de 0x1800 bytes y luego una imagen ISO9660 normal, sin cifrar. En la cabecera hay tres tamaños en big endian (0x20 = tamaño total, 0x808 = total − 0x80C, 0x834 = total − 0x1800). `iso_parche.py` escribe cada archivo en su sitio si cabe en sus sectores. Si no cabe, lo pone al final del CVM y actualiza el directorio y esos tamaños. Si el CVM crece, lo mueve al final de la ISO.

**`.CMP` (CRICMP 2.10):** compresión LZ de CRI, la de las funciones `CMP_DecSlideStd` y `CMP_DecSdBlkStd` del ejecutable. La cabecera tiene la firma `CRICMP` y la versión `2.10`. En 0x14 está el tamaño descomprimido (u32 LE) y en 0x18 el inicio de los datos. Los datos van en bloques de 16 unidades de 2 bytes, con 16 bits de banderas en big endian:
- Bandera 1: 2 bytes literales.
- Bandera 0: palabra BE `w`.
  - Si `w < 0x1000`, se repite el byte anterior `w+3` veces.
  - Si no, se copian `(w>>12)+2` bytes desde la distancia `w & 0xFFF`.

`cricmp.py` descomprime y comprime de forma compatible.

**MRG:** `[n][off_0 … off_n-1]` (u32 LE, relativos al inicio del MRG). Justo antes de cada entrada va un u32 con su tamaño real. Ver `comun.leer_mrg` / `escribir_mrg`.

## El texto

### BOOTDAT.CMP (JPN.CVM): diálogos, menús y misiones

Descomprimido es un MRG de 6 entradas:
- La entrada 0 es otro MRG con **11 tablas de cadenas**.
- La entrada 5 es la sincronía de labios por línea.
- El resto son datos que no hay que tocar, salvo lo de la sección "Cambios hechos al juego".

| Tabla | Contenido | Recuadro (`bootdat.cajas`) |
|---|---|---|
| 0 | Sesiones informativas (centro de mando) | 57 letras × 2 renglones |
| 1 | Radio en vuelo | 55 × 2 (franja), ver parches |
| 2 | Tutorial, asignaciones y ascensos | 57 × 2 |
| 3 | Instrucciones | sin límite fijo |
| 4 | Prólogo e historias | 70 × 3 |
| 5–10 | Títulos de episodio, menús, nombres de misión, objetivos | sin corte automático |

- **Punteros:** cada tabla empieza con un u32 LE por cadena, relativo al inicio de la tabla. El primer puntero indica cuántos hay (`primer_puntero / 4`). Las cadenas terminan en 0 y el juego las lee byte a byte, así que no hace falta alinearlas. `bootdat.py` las reescribe sin alinear y, si una cadena es igual al final de otra, las dos comparten memoria.
- **Código de 6 caracteres** (tablas 0–4, columna `codigo`): prioridad (2), atributo de pantalla (1) y número de retrato (3). Se conserva tal cual. En la radio en vuelo el atributo venía en `0` (solo voz); `bootdat.py` lo pasa a `1` para mostrar el texto como subtítulo (`activar_texto_radio`). La función es `STR_GetDispAttr`, y `NAVI_DispNarrationExec` muestra la línea si `attr & 1`.
- **Fecha de las sesiones informativas:** las cadenas de la tabla 0 empiezan con `AAAAMMDD` + "hora estándar" + `HHMM` + una coma japonesa. El juego lee esa parte aparte; `bootdat.py` la conserva delante de tu traducción.
- **Límite de tamaño:** BOOTDAT descomprimido se carga en un búfer fijo de **0x50000 bytes** (`main_static_guibuff`). Si se pasa, el juego se cuelga al cargar. El original ocupa 316.988 bytes y la traducción al español 325.820, así que el margen es poco. Si `bootdat.py` se detiene por esto, acorta textos.
- **Saltos de línea:** escribe `\n` (Enter dentro de la celda) donde quieras cortar. Además, `bootdat.py` corta por palabras según el ancho real en píxeles, porque el juego corta letra a letra. Los `...` se convierten en un solo carácter de puntos suspensivos.
- **Tabla 2**, ids 2-34 a 2-40 (ascensos): esa ventana muestra 3 renglones, aunque el `AVISO` diga 2.

### Textos del ejecutable (`texto_exe.csv`)

Son 70 textos del sistema: avisos de la memory card, mando desconectado, sí/no, MISSION START y ayudas del tutorial. Están en el ejecutable, en las direcciones virtuales `ejecutable.textos` de `config.json`, entre 0x3B7C00 y 0x3CBBE0. Se traducen **en su sitio**: la traducción no puede pasar de `bytes_max`, que es el hueco hasta el siguiente texto. La dirección `3b7c98` ("MISSION") **no se debe tocar**, porque al cambiarla el centro de mando queda en negro. En la versión en español, el texto `3c8730` (aviso de espacio libre al guardar, con `%s` y `%d`) se dejó en blanco con `<vacio>`. Si traduces algo con `%s` o `%d`, respeta esos códigos.

### Codificación y fuente

- El texto es **Shift-JIS (cp932)**. Las letras de un byte (0x20–0x7E) se dibujan con glifos de medio ancho y las de dos bytes con glifos de ancho completo.
- **Fuente:** `CRSDAT.MRG`, desde el offset `0x3ECD8` (`fuente.offset`). Cada glifo mide 20×20 px, a 4 bits por píxel (nibble bajo primero), y ocupa 200 bytes. Están en orden JIS. El glifo de una letra de un byte es el `0x12F7 + código`.
- **Letras que no existen en Shift-JIS de medio ancho** (á, é, ñ, ¿, ¡…): `fuente.py` las dibuja sobre los glifos de símbolos ASCII que el texto no usa, según `fuente.mapa`. Por ejemplo, `á` se escribe con el byte de `#`. La tabla usada en español:

  | á | é | í | ó | ú | ñ | Á | É | Í | Ó | Ú | Ñ | ü | ¿ | ¡ | … |
  |---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
  | `#` | `$` | `&` | `*` | `<` | `=` | `>` | `@` | `[` | `\` | `]` | `^` | `_` | 0x60 (acento grave) | `{` | `\|` |

  Para otro idioma, cambia `fuente.mapa`. Usa solo símbolos que tu traducción no necesite. `fuente.py` sabe dibujar las letras de su lista `BASE`/`MARCA`: tildes agudas y graves, circunflejo, diéresis y virgulilla. Para otras (ç, ß…), agrégalas ahí.
- **Ancho de letra:** el juego avanzaba 10 px por letra de un byte. `parche_exe.py` lo cambia a letras proporcionales (`anchos.json`): el ancho de cada letra + 1 px, y el espacio en 5 px.

## Imágenes y video (no son texto)

Las imágenes son **TIM2** dentro de los `.CMP` (los offsets son dentro del archivo descomprimido).
- Las de 8 bpp usan una CLUT CSM1 con swizzle.
- Las de 4 bpp vienen subidas como CT32 con un ancho que depende de la imagen.

`graficos.py` las convierte a PNG y de vuelta. Al reinsertar, cada píxel se ajusta a la paleta original.

| Archivo | Qué tiene (offset de la TIM2) |
|---|---|
| `JPN/MENU_AUTH.CMP` | Menús, opciones, datos del jugador, elegir etapa (0x105020 nombres; 0x1357A0 y 0x1559A0 descripciones), 0xF0A20, 0xF8C20, 0x175BA0, 0x195DA0, 0x19DFA0, 0x230BA0, 0x250DA0, 0x270FA0, 0x2721A0 |
| `JPN/MENU_AUTH_RSLT.CMP` | Resultados y récords (0x78EE0) |
| `JPN/BRF_AUTH_*.CMP` (12) | Centro de mando, mapa y planetas (por ejemplo 0x4F6C0, 0x5FEE0, 0x70BC0, 0x78DC0, 0x7B3C0). La misma textura se repite en varios archivos. |
| `JPN/GLB_AUTH_*.CMP` (21) | Informe global, botones SEGUIR/SALTAR (0x24A20) |
| `JPN/SBTTL_*.CMP` (20) | Títulos de etapa (TIM2 en 0) |
| `JPN/TTL.CMP` | Título: logo y menú (textura 512×512, 8 bpp) |
| `JPN/RSLT.MRG` (sin comprimir) | Diálogo de guardar, elegir nave, OK/CANCEL, sí/no (0x81E0) y la carta NO DATA (0x18700) |
| `JPN/FLT_DATA.CMP` | HUD en vuelo. Su entrada 1 es otro CRICMP con 7 TIM2. La de 0x10560 (256×256, 4 bpp) tiene MISSILE, YOU HAVE CONTROL, RETURN TO AREA, AUTO PILOT, DEMO, AREA OVER y MISSION. |
| `CRSDAT.MRG` | Piezas de la pantalla de memory card (TIM2 8 bpp 512×256 en 0x16C0) |
| `BIN/LOAD_xx.CMP` (20) | Pantallas de carga: 512×512, 8 bpp. La imagen visible ocupa las filas 28–419 y el juego la estira a pantalla completa. |
| `MOV/TTL01.SFD` | Fondo animado del título |

`TTL01.SFD` es un video **Sofdec**: MPEG-2 de 640×448 a 29,97 cuadros por segundo, 900 cuadros, sin audio. Para cambiarlo:
1. Codifica un MPEG-2 elemental con ffmpeg usando los mismos parámetros. Por ejemplo: `-r 30000/1001 -frames:v 900 -vf format=yuv420p,setsar=14/15 -aspect 4:3 -c:v mpeg2video -g 15 -bf 2 -b:v 5500k -minrate 5500k -maxrate 5500k -bufsize 1835008`.
2. Reparte ese video en los paquetes de 2.048 bytes del SFD original. Conserva los sectores 0–2 y la cabecera de cada paquete de video (`00 00 01 E0`), y cambia solo la carga útil.

---

## Cambios hechos al juego (versión v1.0 en español)

Esta lista sale de comparar byte a byte la ISO japonesa con la ISO v1.0 (MD5 `c351dda96d311b2413dd33d29c033ee0`). Los offsets son **dentro del archivo** y las direcciones virtuales son las que muestra Ghidra con los símbolos del ejecutable. Para convertir: offset = virtual − 0x100000 + 0x80. Los valores son bytes tal como están en el archivo (little endian).

### En el ejecutable `SLPM_654.05`

Se cambiaron 81 tramos, todos listados abajo. El resto del ejecutable está igual al original. En particular, la llamada a `bootServer` desde `CRSBUP_GuiExecServer` (offset 0x1EAB30, `94 b6 0b 0c` = `jal bootServer`) **no se tocó**: la revisión de la memory card al iniciar funciona como en el original.

| # | Qué | Dónde (función · offset) | Original → nuevo | Por qué | Cómo se aplica o ajusta |
|---|---|---|---|---|---|
| 1 | Avance fijo de las letras de un byte | `createHn` · 0x1FF718 y 0x1FF720 | `43 10 03 00` / `43 10 02 00` (`sra v0,v1,1` / `sra v0,v0,1`) → `08 00 02 24` (`addiu v0,zero,8`) | El juego avanzaba la mitad del ancho de la fuente (10 px); con 8 entran más letras. | `parche_exe.avance()`, `ejecutable.avance_medio_ancho_px` |
| 2 | Letras proporcionales: código nuevo | `ADXF_AddPartition` (nunca se llama) · 0x13B2D0–0x13B323 | código original → 2 rutinas de 10 instrucciones (comentadas en `parche_exe.py`) | Calculan el avance de cada letra con la tabla de anchos. | `parche_exe.proporcional()`, `ejecutable.cueva_codigo` |
| 3 | Tabla de anchos | 0x13B380 (256 bytes, virtual 0x23B300) | relleno del original → ancho en px de cada byte 0–255 | Ancho de cada letra, calculado por `fuente.py` | `anchos.json`, `ejecutable.tabla_anchos` |
| 4 | Desvío en `strPrint` | 0x1FF234 | `bc 01 41 c6 b0 01 40 c6` → `94 ec 08 08 00 00 00 00` (`j 0x23B250; nop`) | Texto de diálogos | `parche_exe.proporcional()` |
| 5 | Desvío en `CRSSTR_WinPrint` | 0x1FEA20 | `ff 00 f1 30 46 bd 00 46` → `a0 ec 08 08 ff 00 f1 30` (`j 0x23B280; andi s1,a3,0xff`) | Texto de ventanas: avance y corte de renglón | `parche_exe.proporcional()` |
| 6 | Textos del sistema | 0x2B7C83–0x2CBCAC (62 tramos con los 70 textos; virtual 0x3B7C03–0x3CBC2C) | textos japoneses o ingleses → traducción, rellenando con ceros | Avisos de memory card, mando, MISSION START, ayudas del tutorial | `texto_exe.csv` → `parche_exe.textos()` |
| 7 | Centrado de objetivos y ayudas de pausa | `flt_DispMissionMessage` 0x78124, `flt_DispPauseChoice` 0x7F27C, `flt_DispPauseMainMenu` 0x7F580 | `28 41` → `00 41` (constante 10.5 → 8.0 en un `lui`) | El juego centra calculando 10,5 px por letra; con el avance nuevo quedaba descentrado. | `config.json` → `centrado_ascii` |
| 8 | Recuadro de la radio en vuelo como franja | `navi_dispWinMsg` (modo 0) · 0x91B28, 0x91B38, 0x91B40, 0x91B4C | `8c 43`, `34 43`, `8f 43`, `b0 42` → `dc 43`, `c0 41`, `5c 43`, `30 42` (constantes float: ancho 280→440, x 180→24, y 286→220, alto 88→44) | El recuadro original tapaba la nave. La franja de 440×44 px, con 2 renglones de 55 letras, queda sobre el retrato y el radar. | `radio_franja`. Si cambias el tamaño, ajusta `bootdat.cajas["1"]`. |
| 9 | Transparencia del recuadro de texto | `MSP_InitMsgSys` · 0x91810 | `40 00` → `14 00` (alfa 0x40 → 0x14) | Fondo más transparente, tipo subtítulo de cine | `radio_alfa` (prueba 0x28 si quieres más oscuro) |
| 10 | Título sin velo oscuro | `menu_DispTitleBg` · 0x83508 | `2c 89 06 0c` (`jal UTL_TransScreen`) → `00 00 00 00` (`nop`) | El juego oscurecía el fondo del título; el fondo nuevo se ve tal cual. | `titulo_sin_velo` (desactivado por defecto) |
| 11 | Carteles del HUD abajo y centrados | `flt_DispNormalHud` · 0x740B8 (12 bytes) y 0x740D0 (4): PILOTO AUTOMATICO en x=212, y=414. 0x740EC (24): TOMA EL CONTROL en x=199, y=414. `flt_DispOverArea` · 0x77294, 0x7729C (28) y 0x772BC (12): VUELVE AL AREA y FUERA en y=414. | instrucciones que leían x e y → constantes (detalle en `config.json`) | Los carteles traducidos son más anchos y tapaban la mira. | `hud_carteles_abajo` (desactivado por defecto: solo sirve si rehaces esos rótulos) |

### En los demás archivos

| Archivo | Qué se cambió | Cómo se reproduce |
|---|---|---|
| `CRSDAT.MRG` (raíz y `JPN.CVM`) | Fuente: letras acentuadas, puntuación y puntos suspensivos redibujados, letras corridas a la izquierda (desde 0x3ECD8). Pantalla de memory card: rótulos MEMORY CARD, RANURA, libres y Atrás (TIM2 en 0x16C0). | Fuente: `fuente.py`. Memory card: a mano con `tim2.py` (el archivo no está comprimido). |
| `JPN/BOOTDAT.CMP` | Todo el texto (tablas 0–10). Atributo de pantalla de la radio en vuelo en `1`. Rectángulos de los sprites 0x76 y 0x77 del HUD: (0,188)-(146,206) → (0,188)-(216,206) y (147,188)-(216,206) → (180,237)-(249,255). | `bootdat.py`. Los sprites, con `bootdat.parches` → `hud_sprites`. |
| `JPN/FLT_DATA.CMP` | Rótulos del HUD: MISIL, TOMA EL CONTROL, VUELVE AL AREA, PILOTO AUTOMATICO, FUERA, MISION. Se armaron con las letras de píxel de los mismos rótulos. | Imagen (TIM2 0x10560 de la entrada 1) |
| `JPN/MENU_AUTH.CMP`, `MENU_AUTH_RSLT.CMP` | Menú principal, opciones, sonido, controles, datos del jugador, elegir etapa, resultados y récords | `graficos.py` + edición de imagen |
| `JPN/BRF_AUTH_*.CMP` (12), `GLB_AUTH_*.CMP` (21) | CENTRO DE MANDO, etiquetas del mapa, planetas, INFORME GLOBAL, SEGUIR/SALTAR | `graficos.py`. La misma textura va en varios archivos: hay que reemplazarla en todos. |
| `JPN/SBTTL_*.CMP` (20) | Títulos de etapa | `graficos.py` |
| `JPN/RSLT.MRG` | Diálogo de guardar, confirmación de nave (Prometheus), OK/CANCEL, sí/no y la carta NO DATA | `tim2.py` (no está comprimido) |
| `JPN/TTL.CMP` | Logo y copyright transparentes (ahora van dentro del video de fondo), menú del título traducido | `graficos.py` |
| `MOV/TTL01.SFD` | Fondo del título: imagen fija nueva con el logo en español, el copyright y el crédito de la traducción | Ver la sección del video |
| `BIN/LOAD_10` a `LOAD_37.CMP` (20) | Pantallas de carga rediseñadas, con "Cargando..." (paleta nueva de 256 colores) | Imagen en las filas 28–419 de la textura de 512×512. Originales editables en `arte/pantallas_carga/`, reinsertar con `cargas.py` |

`traducir.py construir` reproduce todo lo del ejecutable, la fuente y el texto. Comprobado: con la traducción al español y todos los parches activos, el ejecutable y `BOOTDAT.CMP` salen **idénticos byte a byte** a los de la v1.0, y la fuente también. Las imágenes y el video no se reproducen, porque son trabajo de edición de imagen.

---

<a id="english"></a>

## English

Scripts to translate *Chou Jikuu Yousai Macross* (SLPM-654.05) into any Latin-alphabet language. They are the tools used for the Spanish translation, cleaned up for reuse. **No game text is included**: the text is extracted from your own ISO.

**License:** the scripts in this folder are MIT licensed (see [LICENSE](LICENSE)). The license covers the scripts only, not the game, its text, images or ISO.

### Files

- `traducir.py`: full pipeline, `extraer` (ISO → CSV) and `construir` (CSV → ISO).
- `config.json`: all parameters.
- `bootdat.py`: dialogue, menus and missions.
- `parche_exe.py`: executable patches.
- `fuente.py`: accented letters and proportional widths.
- `cricmp.py`: CRICMP 2.10 codec.
- `iso_parche.py`: writes the new files into a copy of the ISO.
- `graficos.py`, `tim2.py`: TIM2 ↔ PNG.
- `cargas.py`: loading screens (`LOAD_xx.CMP`) from PNG, with a new 256-color palette.

Requirements: Python 3.8+, Pillow for the image tools, `xdelta3` for the patch.

### From the original ISO to an xdelta patch

1. `python3 traducir.py extraer "Chou Jikuu Yousai Macross (Japan).iso" trabajo` creates:
   - `trabajo/texto_bootdat.csv` (3,081 strings)
   - `trabajo/texto_exe.csv` (70 system strings)
2. Fill in the `traduccion` column only (UTF-8). An empty cell keeps the original text, and `<vacio>` (in `texto_exe.csv`) blanks it. Do not change `id`, `codigo` or `direccion`.
3. Adapt `config.json`: accented letters (`fuente.mapa`), box sizes (`bootdat.cajas`), optional patches.
4. Build it with `python3 traducir.py construir <iso> trabajo "Macross (translated).iso"`. Fix every `AVISO ... no cabe` (line too long).
5. Optional images: use `extraer ... --todo`, then `graficos.py extraer` / `insertar`. Put the new `.CMP` files in `trabajo/parcheado/JPN/` or `BIN/` and they are included in step 4.
   - **Loading screens**: the 20 final v1.0 screens are in `arte/pantallas_carga/` (1448×1086, 4:3) as an editable base, for example to translate "Cargando..." ("Loading..."). There are no versions without that text, so cover it and write over it. To reinsert: `python3 cargas.py trabajo/original/BIN ../arte/pantallas_carga trabajo/parcheado/BIN`. It scales each PNG to 512×392, places it in rows 28–419 of the 512×512 texture and builds a new 256-color palette (`graficos.py` keeps the original palette, so it is not suitable here). With the images in that folder the 20 `.CMP` files come out byte-identical to v1.0.
6. Test on PCSX2 and real hardware.
7. Create the patch: `xdelta3 -e -9 -S djw -B 1610612736 -s <original.iso> <translated.iso> patch.xdelta`

### Formats in short

- **`.CVM`**: 0x1800-byte CRI header + plain ISO9660.
- **`.CMP`**: CRICMP 2.10 LZ (see above).
- **MRG**: `[n][offsets]`, with a u32 size before each entry.
- **Text**: `JPN.CVM/BOOTDAT.CMP` holds 11 string tables.
  - Each table is u32 pointers relative to the table, then null-terminated Shift-JIS strings.
  - Tables 0–4 are dialogue with a 6-character code (priority, display attribute, portrait) that must be kept.
  - The decompressed file must stay **≤ 0x50000 bytes** (fixed game buffer).
  - Boxes: 57×2 (briefings, tutorial), 55×2 (in-flight radio strip), 70×3 (story).
- **Executable strings**: translated in place. Each must fit `bytes_max`. Never touch `3b7c98` ("MISSION"): changing it turns the briefing room black.
- **Font**: `CRSDAT.MRG` at 0x3ECD8, 20×20 px, 4 bpp, 200 bytes per glyph. Single-byte character *c* uses glyph `0x12F7 + c`. Accented letters are drawn over unused ASCII symbols (`fuente.mapa`).
- **Images**: TIM2 inside the `.CMP` files (table above). Loading screens are 512×512 8 bpp, with the visible image in rows 28–419 (editable sources in `arte/pantallas_carga/`, reinsert with `cargas.py`).
- **Title video** `MOV.CVM/TTL01.SFD`: Sofdec, MPEG-2 640×448, 29.97 fps, 900 frames, no audio.

### Changes made to the game (Spanish v1.0)

This list comes from a byte-by-byte comparison of the Japanese ISO and the v1.0 ISO. Offsets are file offsets; virtual = offset + 0x100000 − 0x80.

**Executable `SLPM_654.05`** (81 changed ranges, all listed). The `jal bootServer` call in `CRSBUP_GuiExecServer` (0x1EAB30) is **untouched**: the memory card check at boot works as in the original.

1. `createHn` 0x1FF718/0x1FF720: single-byte advance 10 px → 8 px (`sra` → `addiu v0,zero,8`).
2. Proportional letters:
   - New code in the unused `ADXF_AddPartition` (0x13B2D0) and a width table at 0x13B380.
   - Jumps from `strPrint` (0x1FF234) and `CRSSTR_WinPrint` (0x1FEA20).
3. 70 system strings translated in place (62 ranges, 0x2B7C83–0x2CBCAC).
4. `centrado_ascii`: centering constant 10.5 → 8.0 in `flt_DispMissionMessage`, `flt_DispPauseChoice` and `flt_DispPauseMainMenu`.
5. `radio_franja`: in-flight radio box in `navi_dispWinMsg` changed to a 440×44 strip at x=24, y=220.
6. `radio_alfa`: text box alpha 0x40 → 0x14 in `MSP_InitMsgSys`.
7. `titulo_sin_velo`: `jal UTL_TransScreen` → `nop` in `menu_DispTitleBg`.
8. `hud_carteles_abajo`: AUTO PILOT, YOU HAVE CONTROL and RETURN TO AREA / AREA OVER moved to the bottom (y=414) in `flt_DispNormalHud` and `flt_DispOverArea`.

The exact bytes and reasons are in the Spanish table above and in `config.json`.

**Other files:**
- `CRSDAT.MRG`: font and memory card screen labels.
- `BOOTDAT.CMP`: all text, the radio display attribute, and the HUD sprite rectangles 0x76/0x77 (`hud_sprites`).
- Images: `FLT_DATA.CMP` (HUD), `MENU_AUTH*.CMP`, `BRF_AUTH_*`, `GLB_AUTH_*`, `SBTTL_*`, `RSLT.MRG`, `TTL.CMP`, and the 20 `BIN/LOAD_xx.CMP` loading screens.
- `MOV/TTL01.SFD`: new title background.

`traducir.py construir` reproduces the executable, font and text. Tested: with the Spanish translation and all patches enabled, the executable and `BOOTDAT.CMP` come out byte-identical to v1.0.
