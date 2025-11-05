# Configuración de ImgBB para subir imágenes automáticamente

Este script puede subir automáticamente las imágenes a ImgBB (servicio gratuito) para que Notion pueda acceder a ellas, y luego borrarlas una vez que Notion las haya descargado.

## Pasos para configurar:

1. **Obtener una API Key gratuita de ImgBB:**
   - Ve a: https://api.imgbb.com/
   - Haz clic en "Get API Key" o "Sign Up"
   - Crea una cuenta gratuita (o inicia sesión si ya tienes una)
   - Una vez dentro, copia tu API Key

2. **Configurar la API Key en migrate.py:**
   - Abre el archivo `migrate.py`
   - Busca la línea que dice: `IMGBB_API_KEY = ""`
   - Pega tu API Key entre las comillas: `IMGBB_API_KEY = "tu_api_key_aqui"`

3. **Configurar borrado automático (opcional):**
   - Por defecto está configurado para borrar las imágenes después de subirlas (`IMGBB_DELETE_AFTER_UPLOAD = True`)
   - Si quieres mantener las imágenes en ImgBB, cambia a `False`

## Cómo funciona:

1. Cuando el script encuentra una imagen local en tus notas de Bear, la sube a ImgBB
2. Obtiene una URL pública de la imagen
3. Usa esa URL para crear el bloque de imagen en Notion
4. Espera 5 segundos para que Notion descargue la imagen
5. Borra la imagen de ImgBB automáticamente (si está configurado)

## Notas importantes:

- **Límites de ImgBB**: El plan gratuito permite hasta 32 MB por imagen
- **Borrado automático**: Las imágenes se borran después de que Notion las haya procesado, pero si Notion ya las descargó, las imágenes seguirán funcionando
- **Sin API Key**: Si no configuras la API Key, el script mostrará solo referencias de texto a las imágenes

## Ejemplo de configuración:

```python
# Configuración de ImgBB para subir imágenes temporalmente
IMGBB_API_KEY = "tu_api_key_de_imgbb_aqui"  # Obtén tu key en https://api.imgbb.com/
IMGBB_DELETE_AFTER_UPLOAD = True  # Borrar después de que Notion las descargue
```

