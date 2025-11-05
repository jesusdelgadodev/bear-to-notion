# Migración de Notas Bear a Notion

Este proyecto contiene un script completo para migrar notas en formato Markdown desde Bear App a Notion, manteniendo el formato, imágenes, PDFs y todas las características de las notas.

## 🚀 Características

### Contenido y Formato

- ✅ **Encabezados** (H1, H2, H3) convertidos correctamente
- ✅ **Texto formateado**: negrita, cursiva, código inline, enlaces
- ✅ **Texto resaltado** con fondo amarillo (`==texto==`)
- ✅ **Bloques de código** con resaltado de sintaxis
- ✅ **Listas** con viñetas y numeradas
- ✅ **Checkboxes/Tareas** (`- [ ]` y `- [x]`)
- ✅ **Citas** (`> texto`)
- ✅ **Dividers** (`---` o `⸻`)
- ✅ **Callouts/Tips** (`[!TIP]`) con icono de bombilla y fondo gris

### Imágenes y Archivos

- ✅ **Imágenes locales**: Detecta imágenes en carpetas con el mismo nombre del archivo
- ✅ **Subida automática a ImgBB**: Opcional, sube imágenes temporalmente y las borra después
- ✅ **PDFs embebidos**: Detecta y referencia PDFs con formato Bear (`nombre.pdf<!-- {"embed":"true", "preview":"true"} -->`)
- ✅ **URLs embebidas**: Convierte URLs con preview en bloques bookmark de Notion (`URL<!-- {"preview":"true"} -->`)

### Metadatos y Organización

- ✅ **Etiquetas de Bear**: Extrae etiquetas entre `#` y las convierte en propiedades de Notion
- ✅ **Categorías**: La primera parte de la etiqueta antes de `/` va a "Categorías"
- ✅ **Etiquetas múltiples**: El resto de la etiqueta va a "Etiquetas"
- ✅ **Iconos de página**: Si el título comienza con un emoji, se usa como icono de la página

### Limpieza Automática

- ✅ **Enlaces de Bear**: Elimina enlaces internos de Bear (`bear://x-callback-url/open-note?id=...`)
- ✅ **Comentarios HTML**: Elimina comentarios como `<!-- {"fold":true} -->`

## 📋 Requisitos Previos

1. **Python 3.7+**
2. **Cuenta de Notion** con acceso a crear bases de datos
3. **Token de integración de Notion** (gratuito)
4. **API Key de ImgBB** (opcional, solo si quieres subir imágenes automáticamente)

## 🔧 Instalación

1. **Clona el repositorio:**

```bash
git clone https://github.com/tu-usuario/bear-to-notion.git
cd bear-to-notion
```

2. **Crea un entorno virtual (recomendado):**

```bash
python3 -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate
```

3. **Instala las dependencias:**

```bash
pip install -r requirements.txt
```

4. **Configura las variables de entorno:**

**Opción A: Usando archivo .env (recomendado)**

Crea un archivo `.env` en la raíz del proyecto:

```bash
cp .env.example .env
```

Edita `.env` con tus credenciales:

```env
NOTION_TOKEN=tu_token_de_notion
DATABASE_ID=tu_database_id
ROOT_DIR=/ruta/a/tus/notas
IMGBB_API_KEY=tu_api_key_de_imgbb  # Opcional
IMGBB_DELETE_AFTER_UPLOAD=True
```

**Opción B: Crear archivo config.local.py (para uso local)**

Crea un archivo `config.local.py` (que está en `.gitignore` y no se subirá a GitHub):

```bash
cp config.local.example.py config.local.py
```

Edita `config.local.py` con tus valores reales. Este archivo se cargará automáticamente.

**Opción C: Configurar directamente en migrate.py**

Para uso local rápido, puedes modificar los valores por defecto en `migrate.py` (líneas 23-29). Estos valores NO se subirán a GitHub si están solo en tu instalación local.

## ⚙️ Configuración

### 1. Crear una integración en Notion

1. Ve a https://www.notion.so/my-integrations
2. Haz clic en "New integration"
3. Configura el nombre y permisos (necesitas permisos de lectura y escritura)
4. Copia el "Internal Integration Token" (tiene prefijo `secret_` o `ntn_`)

### 2. Crear una base de datos en Notion

1. Crea una nueva página en Notion
2. Convierte la página en una base de datos (tabla)
3. Asegúrate de que tenga estas propiedades:
   - **Nombre**: Propiedad de tipo "Title" (puede llamarse "Name", "Título", etc.)
   - **Categorías**: Propiedad de tipo "Select"
   - **Etiquetas**: Propiedad de tipo "Multi-select"
4. Copia el ID de la base de datos desde la URL:
   - La URL es: `https://www.notion.so/[TU_WORKSPACE]/[DATABASE_ID]?v=...`
   - Copia solo el `[DATABASE_ID]` (32 caracteres antes del `?`)

### 3. Compartir la base de datos con tu integración

1. Abre la base de datos en Notion
2. Haz clic en "..." (menú superior derecho) > "Add connections"
3. Selecciona tu integración

### 4. Configurar ImgBB (Opcional)

Si quieres subir imágenes automáticamente:

1. Ve a https://api.imgbb.com/
2. Crea una cuenta gratuita o inicia sesión
3. Copia tu API Key
4. Configúrala en `.env` o en `migrate.py`

Ver [IMAGENES_IMGBB.md](IMAGENES_IMGBB.md) para más detalles.

## 📁 Estructura de Carpetas

El script busca imágenes y PDFs en carpetas con el mismo nombre que el archivo `.md` (sin extensión):

```
notas/
├── Mi Nota.md
├── Mi Nota/
│   ├── imagen1.jpg
│   ├── imagen2.png
│   └── documento.pdf
└── Otra Nota.md
```

## 🚀 Uso

Ejecuta el script:

```bash
python3 migrate.py
```

El script mostrará:

- ✓ Confirmación de conexión a Notion
- Barra de progreso de migración
- Mensajes de éxito/error para cada archivo
- Referencias a imágenes encontradas (si no usas ImgBB)

## 📝 Formato de Etiquetas de Bear

El script procesa etiquetas en formato Bear:

```
#1 | proyectos/activos/Mis Neurodivergencias/libro#
```

- **Categoría**: `proyectos` (primera parte antes del primer `/`)
- **Etiquetas**: `activos/Mis Neurodivergencias/libro` (resto después del primer `/`)

## 🎨 Características Especiales

### Emojis como Iconos

Si el título de una nota comienza con un emoji, se usa como icono de la página:

- `🏗️ Achiviphy` → Icono: 🏗️, Título: "Achiviphy"

### Texto Resaltado

Texto entre `==` se muestra con fondo amarillo:

- `==Texto importante==` → Texto con fondo amarillo

### Callouts/Tips

Líneas que empiezan con `[!TIP]` se convierten en callouts con icono de bombilla:

- `[!TIP] Consejo útil` → Callout con 💡 y fondo gris

### Dividers

Líneas con solo guiones se convierten en dividers:

- `---` o `⸻` o `----------------------------------------` → Divider

### URLs Embebidas (Bookmarks)

URLs con `<!-- {"preview":"true"} -->` se convierten en bloques bookmark de Notion con vista previa:

- `https://eljuegodelcalamarexperience.com/<!-- {"preview":"true"} -->` → Bookmark de Notion
- `Nando López 🏳️‍🌈 \(@nandolopez.bsky.social\)<!-- {"preview":"true"} -->` → Bookmark del perfil de Bluesky

El script detecta automáticamente:

- URLs directas (`https://...`)
- Perfiles de Bluesky (detecta handles como `@usuario.bsky.social` y los convierte en URLs)
- Dominios comunes (extrae URLs de texto con dominios)
- Enlaces markdown `[texto](url)`

## ⚠️ Limitaciones y Notas Importantes

### Imágenes

- **Con ImgBB**: Las imágenes se suben automáticamente y se borran después de que Notion las procese
- **Sin ImgBB**: Las imágenes aparecen como referencias de texto que puedes reemplazar manualmente
- Notion requiere URLs públicas para imágenes externas

### PDFs

- Los PDFs aparecen como referencias de texto con la ruta del archivo
- Puedes subirlos manualmente a Notion después de la migración

### Enlaces de Bear

- Los enlaces internos de Bear (`bear://x-callback-url/open-note?id=...`) se eliminan automáticamente

## 🐛 Solución de Problemas

### Error: "No se puede resolver la importación"

**Solución:** Instala las dependencias:

```bash
pip install -r requirements.txt
```

### Error: "No se pudo acceder a la base de datos"

**Solución:**

- Verifica que el token sea correcto
- Asegúrate de que la base de datos esté compartida con tu integración
- Verifica que el `DATABASE_ID` sea correcto (debe ser una base de datos, no una página)

### Las imágenes no se suben

**Solución:**

- Verifica que tengas configurada `IMGBB_API_KEY` en `.env` o en `migrate.py`
- Verifica que la API key sea válida
- Sin API key, las imágenes aparecerán como referencias de texto

### Los PDFs aparecen como texto plano

**Solución:**

- Verifica que los PDFs estén en la carpeta correcta (con el mismo nombre del archivo .md)
- El script busca PDFs en `nombre_archivo/nombre.pdf`

## 📄 Estructura del Proyecto

```
bear-to-notion/
├── migrate.py              # Script principal de migración
├── requirements.txt        # Dependencias de Python
├── README.md              # Este archivo
├── IMAGENES_IMGBB.md      # Documentación sobre ImgBB
├── .env.example           # Plantilla de configuración (.env)
├── config.local.example.py # Plantilla de configuración local
├── .gitignore             # Archivos a ignorar en Git
└── notas/                 # Carpeta con tus notas (no se sube a GitHub)
```

## 🔒 Seguridad

**IMPORTANTE**: No subas nunca tus tokens, API keys o IDs a GitHub.

### Archivos protegidos por .gitignore:

- `.env` - Variables de entorno
- `config.local.py` - Configuración local personal
- `notas/` - Carpeta con tus notas personales

### Para uso local:

Puedes configurar tus valores en:

1. **Archivo `.env`** (recomendado) - No se sube a GitHub
2. **Archivo `config.local.py`** - No se sube a GitHub
3. **Valores por defecto en `migrate.py`** - Solo en tu instalación local, NO se subirán si modificas solo tu copia

### Para GitHub:

El código está preparado para usar variables de entorno. Los valores por defecto en `migrate.py` están ahí solo para facilitar el uso local y no se subirán si los modificas solo en tu instalación.

## 📚 Referencias

- [API de Notion](https://developers.notion.com/)
- [API de ImgBB](https://api.imgbb.com/)
- [Bear App](https://bear.app/)

## 🤝 Contribuciones

Las contribuciones son bienvenidas. Por favor:

1. Haz fork del proyecto
2. Crea una rama para tu feature (`git checkout -b feature/AmazingFeature`)
3. Commit tus cambios (`git commit -m 'Add some AmazingFeature'`)
4. Push a la rama (`git push origin feature/AmazingFeature`)
5. Abre un Pull Request

## 📝 Licencia

Este proyecto está bajo la Licencia MIT. Ver el archivo `LICENSE` para más detalles.

## 🙏 Agradecimientos

- Bear App por ser una excelente aplicación de notas
- Notion por su API y plataforma
- ImgBB por el servicio gratuito de alojamiento de imágenes
