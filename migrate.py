# Configuración
# IMPORTANTE: Las configuraciones sensibles se cargan desde variables de entorno
# Para uso local, puedes crear un archivo .env o configurar directamente aquí
import os

# Intentar cargar dotenv si está disponible
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # Si python-dotenv no está instalado, usar solo variables de entorno del sistema
    pass

# Configuración Local (opcional)
# Si existe config.local.py, se cargará automáticamente
# Nota: config.local.py no es un módulo Python estándar, así que lo cargamos con importlib
config_local_loaded = False
config_local = None

try:
    import importlib.util
    config_local_path = os.path.join(os.path.dirname(__file__), "config.local.py")
    if os.path.exists(config_local_path):
        spec = importlib.util.spec_from_file_location("config_local", config_local_path)
        config_local = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(config_local)
        config_local_loaded = True
except Exception as e:
    # Si hay algún error, simplemente no usar config.local
    config_local_loaded = False
    config_local = None

# Configuración de Notion
# Usa variables de entorno o valores por defecto para uso local
# IMPORTANTE: Para GitHub, estos valores deben ser placeholders vacíos
# Configura tus valores reales en .env o config.local.py (que están en .gitignore)
# Prioridad: config.local.py > variables de entorno > valores por defecto
if config_local_loaded:
    # Si config.local está cargado, usar sus valores directamente
    NOTION_TOKEN = getattr(config_local, 'NOTION_TOKEN', os.getenv("NOTION_TOKEN", ""))
    DATABASE_ID = getattr(config_local, 'DATABASE_ID', os.getenv("DATABASE_ID", ""))
    root_dir = getattr(config_local, 'root_dir', os.getenv("ROOT_DIR", ""))
    IMGBB_API_KEY = getattr(config_local, 'IMGBB_API_KEY', os.getenv("IMGBB_API_KEY", ""))
    IMGBB_DELETE_AFTER_UPLOAD = getattr(config_local, 'IMGBB_DELETE_AFTER_UPLOAD', os.getenv("IMGBB_DELETE_AFTER_UPLOAD", "True").lower() == "true")
else:
    # Si no hay config.local, usar solo variables de entorno
    NOTION_TOKEN = os.getenv("NOTION_TOKEN", "")
    DATABASE_ID = os.getenv("DATABASE_ID", "")
    root_dir = os.getenv("ROOT_DIR", "")
    IMGBB_API_KEY = os.getenv("IMGBB_API_KEY", "")
    IMGBB_DELETE_AFTER_UPLOAD = os.getenv("IMGBB_DELETE_AFTER_UPLOAD", "True").lower() == "true"

# Importaciones
from notion_client import Client
from pathlib import Path
import glob
from tqdm import tqdm
import re
import base64
import requests
import os
import mimetypes
import time

# Inicializar cliente de Notion con API oficial
if not NOTION_TOKEN:
    print("ERROR: NOTION_TOKEN no está configurado.")
    print("Configura tu token en:")
    print("  1. Archivo .env: NOTION_TOKEN=tu_token")
    print("  2. Archivo config.local.py: NOTION_TOKEN = 'tu_token'")
    print("  3. Variable de entorno: export NOTION_TOKEN=tu_token")
    exit(1)

if not DATABASE_ID:
    print("ERROR: DATABASE_ID no está configurado.")
    print("Configura tu database ID en:")
    print("  1. Archivo .env: DATABASE_ID=tu_database_id")
    print("  2. Archivo config.local.py: DATABASE_ID = 'tu_database_id'")
    print("  3. Variable de entorno: export DATABASE_ID=tu_database_id")
    exit(1)

if not root_dir:
    print("ERROR: ROOT_DIR no está configurado.")
    print("Configura la ruta a tus notas en:")
    print("  1. Archivo .env: ROOT_DIR=/ruta/a/tus/notas")
    print("  2. Archivo config.local.py: root_dir = '/ruta/a/tus/notas'")
    print("  3. Variable de entorno: export ROOT_DIR=/ruta/a/tus/notas")
    exit(1)

client = Client(auth=NOTION_TOKEN)

def parse_inline_formatting(text):
    """
    Parsea formato inline de markdown: **negrita**, *cursiva*, [enlace](url), `código`, ==resaltado==
    Retorna una lista de elementos rich_text para Notion
    """
    rich_text = []
    i = 0
    
    while i < len(text):
        # Código inline `texto`
        if text[i] == '`' and i + 1 < len(text):
            end = text.find('`', i + 1)
            if end != -1:
                code_text = text[i+1:end]
                rich_text.append({
                    "type": "text",
                    "text": {"content": code_text},
                    "annotations": {"code": True}
                })
                i = end + 1
                continue
        
        # Texto resaltado ==texto== (fondo amarillo)
        if text[i:i+2] == '==' and i + 2 < len(text):
            end = text.find('==', i + 2)
            if end != -1:
                highlighted_text = text[i+2:end]
                rich_text.append({
                    "type": "text",
                    "text": {"content": highlighted_text},
                    "annotations": {"color": "yellow_background"}
                })
                i = end + 2
                continue
        
        # Enlaces [texto](url)
        if text[i] == '[':
            bracket_end = text.find(']', i)
            if bracket_end != -1 and bracket_end + 1 < len(text) and text[bracket_end + 1] == '(':
                paren_start = bracket_end + 2
                paren_end = text.find(')', paren_start)
                if paren_end != -1:
                    link_text = text[i+1:bracket_end]
                    link_url = text[paren_start:paren_end]
                    # Ignorar enlaces de Bear (bear://x-callback-url/open-note?id=)
                    if link_url.startswith('bear://x-callback-url/open-note?id='):
                        # No agregar el enlace de Bear, simplemente continuar
                        i = paren_end + 1
                        continue
                    rich_text.append({
                        "type": "text",
                        "text": {"content": link_text},
                        "annotations": {},
                        "href": link_url
                    })
                    i = paren_end + 1
                    continue
        
        # Negrita **texto** o __texto__
        if (text[i:i+2] == '**' or text[i:i+2] == '__') and i + 2 < len(text):
            marker = text[i:i+2]
            end = text.find(marker, i + 2)
            if end != -1:
                bold_text = text[i+2:end]
                rich_text.append({
                    "type": "text",
                    "text": {"content": bold_text},
                    "annotations": {"bold": True}
                })
                i = end + 2
                continue
        
        # Cursiva *texto* o _texto_
        if (text[i] == '*' or text[i] == '_') and i + 1 < len(text):
            # Verificar que no sea negrita o resaltado
            if not (text[i:i+2] == '**' or text[i:i+2] == '__' or text[i:i+2] == '=='):
                end = text.find(text[i], i + 1)
                if end != -1:
                    italic_text = text[i+1:end]
                    rich_text.append({
                        "type": "text",
                        "text": {"content": italic_text},
                        "annotations": {"italic": True}
                    })
                    i = end + 1
                    continue
        
        # Texto normal
        # Buscar el siguiente formato especial
        next_special = len(text)
        for pattern in ['`', '==', '[', '**', '__', '*', '_']:
            idx = text.find(pattern, i + 1)
            if idx != -1:
                next_special = min(next_special, idx)
        
        if next_special < len(text):
            plain_text = text[i:next_special]
            i = next_special
        else:
            plain_text = text[i:]
            i = len(text)
        
        if plain_text:
            rich_text.append({
                "type": "text",
                "text": {"content": plain_text}
            })
    
    return rich_text if rich_text else [{"type": "text", "text": {"content": text}}]

def upload_image_to_notion(image_path):
    """
    Sube una imagen a Notion y retorna la URL externa o el bloque de imagen.
    Notion requiere que las imágenes estén en un servicio externo o se suban usando su API.
    Por ahora, retornamos None y crearemos el bloque de imagen más tarde.
    """
    try:
        # Leer el archivo de imagen
        with open(image_path, 'rb') as img_file:
            img_data = img_file.read()
        
        # Intentar subir usando la API de Notion
        # Nota: Notion requiere que las imágenes estén públicamente accesibles
        # Por ahora, crearemos un bloque de imagen que el usuario puede actualizar manualmente
        # o podemos usar un servicio de alojamiento temporal
        
        # Obtener el tipo MIME
        mime_type, _ = mimetypes.guess_type(str(image_path))
        if not mime_type or not mime_type.startswith('image/'):
            mime_type = 'image/jpeg'
        
        return {
            "path": image_path,
            "mime_type": mime_type,
            "data": img_data
        }
    except Exception as e:
        print(f"  ⚠ No se pudo leer la imagen {image_path}: {e}")
        return None

def upload_image_to_notion_api(image_path):
    """
    Intenta subir una imagen a Notion usando la API de archivos.
    Notion requiere URLs públicas para imágenes externas, pero podemos intentar
    usar bloques de tipo 'file' para archivos locales.
    
    Retorna el bloque de imagen si tiene éxito, None si falla.
    """
    try:
        image_path_obj = Path(image_path)
        if not image_path_obj.exists() or not image_path_obj.is_file():
            return None
        
        # Leer el archivo
        with open(image_path_obj, 'rb') as f:
            file_data = f.read()
        
        # Convertir a base64 para potencial uso futuro
        # Nota: Notion API oficial requiere URLs públicas o uso de bloques de archivo
        # Por ahora, retornamos None para usar el método alternativo
        return None
    except Exception as e:
        print(f"    ⚠ Error al procesar imagen {image_path}: {e}")
        return None

def upload_image_to_imgbb(image_path):
    """
    Sube una imagen a ImgBB y retorna la URL pública.
    Retorna None si falla o si IMGBB_API_KEY no está configurado.
    """
    if not IMGBB_API_KEY:
        return None
    
    try:
        image_path_obj = Path(image_path)
        if not image_path_obj.exists() or not image_path_obj.is_file():
            return None
        
        # Leer el archivo
        with open(image_path_obj, 'rb') as f:
            file_data = f.read()
        
        # Subir a ImgBB
        url = "https://api.imgbb.com/1/upload"
        payload = {
            "key": IMGBB_API_KEY,
        }
        
        files = {
            "image": (image_path_obj.name, file_data, mimetypes.guess_type(str(image_path))[0] or 'image/jpeg')
        }
        
        response = requests.post(url, data=payload, files=files, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            if result.get("success"):
                image_url = result["data"]["url"]
                delete_url = result["data"]["delete_url"] if "delete_url" in result["data"] else None
                return {
                    "url": image_url,
                    "delete_url": delete_url,
                    "id": result["data"].get("id")
                }
            else:
                print(f"    ⚠ Error al subir a ImgBB: {result.get('error', {}).get('message', 'Error desconocido')}")
                return None
        else:
            print(f"    ⚠ Error al subir imagen a ImgBB: {response.status_code} - {response.text}")
            return None
            
    except Exception as e:
        print(f"    ⚠ Error al subir imagen {image_path} a ImgBB: {e}")
        return None

def delete_image_from_imgbb(delete_url):
    """
    Borra una imagen de ImgBB usando su URL de borrado.
    """
    if not delete_url:
        return False
    
    try:
        response = requests.get(delete_url, timeout=10)
        return response.status_code == 200
    except Exception as e:
        print(f"    ⚠ Error al borrar imagen de ImgBB: {e}")
        return False

def upload_image_to_notion_direct(image_path, page_id):
    """
    Sube una imagen directamente a Notion usando la API de upload.
    Retorna la URL del archivo subido o None si falla.
    """
    try:
        image_path_obj = Path(image_path)
        if not image_path_obj.exists() or not image_path_obj.is_file():
            return None
        
        # Leer el archivo
        with open(image_path_obj, 'rb') as f:
            file_data = f.read()
        
        # Obtener el tipo MIME
        mime_type, _ = mimetypes.guess_type(str(image_path))
        if not mime_type or not mime_type.startswith('image/'):
            mime_type = 'image/jpeg'
        
        # Obtener el nombre del archivo
        file_name = image_path_obj.name
        
        # Preparar la solicitud para subir el archivo
        # La API de Notion requiere un proceso especial para subir archivos
        # Primero obtenemos una URL de upload, luego subimos el archivo
        upload_url = f"https://api.notion.com/v1/files/upload"
        
        headers = {
            "Authorization": f"Bearer {NOTION_TOKEN}",
            "Notion-Version": "2022-06-28"
        }
        
        files = {
            'file': (file_name, file_data, mime_type)
        }
        
        data = {
            'parent': {'page_id': page_id}
        }
        
        # Intentar subir el archivo
        try:
            response = requests.post(upload_url, headers=headers, files=files, data=data, timeout=30)
            if response.status_code == 200:
                result = response.json()
                return result.get('url')
            else:
                print(f"    ⚠ Error al subir imagen {file_name}: {response.status_code} - {response.text}")
                return None
        except Exception as e:
            print(f"    ⚠ Error al subir imagen {file_name}: {e}")
            return None
            
    except Exception as e:
        print(f"    ⚠ Error al procesar imagen {image_path}: {e}")
        return None

def create_image_block(image_path_or_url, caption=""):
    """
    Crea un bloque de imagen de Notion.
    Si image_path_or_url es una URL, la usa directamente.
    Si es una ruta local, intenta crear un bloque de archivo o imagen.
    """
    # Si es una URL, usar directamente
    if image_path_or_url.startswith('http://') or image_path_or_url.startswith('https://'):
        return {
            "object": "block",
            "type": "image",
            "image": {
                "type": "external",
                "external": {
                    "url": image_path_or_url
                },
                "caption": parse_inline_formatting(caption) if caption else []
            }
        }
    
    # Si es una ruta local
    image_path = Path(image_path_or_url)
    if image_path.exists() and image_path.is_file():
        # Obtener información del archivo
        file_size = image_path.stat().st_size
        file_size_mb = file_size / (1024 * 1024)
        
        # Si el archivo es muy grande (>5MB), Notion puede tener problemas
        if file_size_mb > 5:
            print(f"    ⚠ Imagen {image_path.name} es muy grande ({file_size_mb:.2f}MB), puede necesitar compresión")
        
        # Crear un bloque de imagen placeholder
        # El bloque se actualizará después de crear la página con la imagen real
        # Guardamos la ruta para procesarla después
        return {
            "object": "block",
            "type": "image",
            "image": {
                "type": "file",
                "file": {
                    "url": "__PLACEHOLDER__",
                    "expiry_time": None
                },
                "caption": parse_inline_formatting(caption) if caption else []
            },
            "_image_path": str(image_path.absolute())  # Guardamos la ruta para procesarla después
        }
    else:
        return {
            "object": "block",
            "type": "paragraph",
            "paragraph": {
                "rich_text": [{
                    "type": "text",
                    "text": {
                        "content": f"⚠️ [Imagen no encontrada: {image_path_or_url}]"
                    },
                    "annotations": {"color": "red"}
                }]
            }
        }

def markdown_to_notion_blocks(markdown_text, md_file_path=None):
    """
    Convierte texto markdown a bloques de Notion.
    Soporta: encabezados, párrafos, listas, código, citas, imágenes y formato inline básico.
    
    Args:
        markdown_text: Texto markdown a convertir
        md_file_path: Ruta del archivo markdown (para resolver rutas de imágenes relativas)
    """
    blocks = []
    lines = markdown_text.split('\n')
    
    # Carpeta de imágenes (misma carpeta que el archivo .md sin extensión)
    image_dir = None
    if md_file_path:
        md_path = Path(md_file_path)
        # Buscar carpeta con el mismo nombre que el archivo (sin extensión)
        image_dir = md_path.parent / md_path.stem
        if not image_dir.exists():
            image_dir = md_path.parent  # Fallback a la carpeta del archivo
    
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        
        if not line.strip():
            i += 1
            continue
        
        # Detectar PDFs embebidos ANTES de limpiar otros comentarios
        # PDFs embebidos: nombre.pdf<!-- {"embed":"true", "preview":"true"} -->
        pdf_pattern = r'([\w\-\.]+\.pdf)<!--\s*\{\s*"embed"\s*:\s*"true"[^}]*\}\s*-->'
        pdf_matches = list(re.finditer(pdf_pattern, line))
        
        if pdf_matches:
            # Procesar cada PDF encontrado
            remaining_line = line
            for pdf_match in pdf_matches:
                pdf_filename = pdf_match.group(1)
                # Buscar el PDF en la carpeta con el mismo nombre del archivo .md (sin extensión)
                pdf_path = None
                if md_file_path:
                    md_path = Path(md_file_path)
                    pdf_dir = md_path.parent / md_path.stem
                    if pdf_dir.exists() and pdf_dir.is_dir():
                        pdf_path = pdf_dir / pdf_filename
                        if not pdf_path.exists():
                            # Buscar también en la carpeta padre
                            pdf_path = md_path.parent / pdf_filename
                    else:
                        pdf_path = md_path.parent / pdf_filename
                
                if pdf_path and pdf_path.exists():
                    # Crear bloque de PDF embebido
                    # Nota: Notion requiere URLs públicas para archivos externos
                    # Por ahora, creamos un bloque de texto con la referencia
                    # que el usuario puede reemplazar manualmente
                    blocks.append({
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {
                            "rich_text": [
                                {
                                    "type": "text",
                                    "text": {
                                        "content": f"📄 [PDF: {pdf_filename}]"
                                    },
                                    "annotations": {"bold": True}
                                },
                                {
                                    "type": "text",
                                    "text": {
                                        "content": f" - Ruta: {str(pdf_path)}"
                                    },
                                    "annotations": {"italic": True, "color": "gray"}
                                }
                            ]
                        }
                    })
                else:
                    # Si no se encuentra el PDF, crear un bloque de texto con advertencia
                    blocks.append({
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {
                            "rich_text": [{
                                "type": "text",
                                "text": {
                                    "content": f"⚠️ [PDF no encontrado: {pdf_filename}]"
                                },
                                "annotations": {"color": "red"}
                            }]
                        }
                    })
                
                # Remover este PDF de la línea para procesar el resto
                remaining_line = remaining_line.replace(pdf_match.group(0), '', 1)
            
            # Si queda texto en la línea después de remover los PDFs, procesarlo como párrafo normal
            remaining_line = remaining_line.strip()
            if remaining_line:
                # Eliminar comentarios HTML de Bear como <!-- {"fold":true} --> antes de procesar el resto
                remaining_line = re.sub(r'<!--\s*\{\s*"fold"\s*:\s*true\s*\}\s*-->', '', remaining_line).strip()
                if remaining_line:
                    blocks.append({
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {
                            "rich_text": parse_inline_formatting(remaining_line)
                        }
                    })
            
            i += 1
            continue
        
        # Eliminar comentarios HTML de Bear como <!-- {"fold":true} -->
        line = re.sub(r'<!--\s*\{\s*"fold"\s*:\s*true\s*\}\s*-->', '', line).strip()
        
        # Eliminar líneas que solo contienen enlaces de Bear
        # Formato: [texto](bear://x-callback-url/open-note?id=UUID) | [texto2](bear://...) | ...
        bear_link_pattern = r'\[([^\]]+)\]\(bear://x-callback-url/open-note\?id=[^)]+\)'
        # Si la línea solo contiene enlaces de Bear (con posibles separadores | y espacios), saltarla
        line_without_bear_links = re.sub(bear_link_pattern, '', line)
        line_without_bear_links = re.sub(r'\s*\|\s*', '', line_without_bear_links)  # Eliminar separadores |
        line_without_bear_links = line_without_bear_links.strip()
        if not line_without_bear_links:
            # La línea solo contiene enlaces de Bear, saltarla completamente
            i += 1
            continue
        
        # Limpiar enlaces de Bear del contenido pero mantener el resto del texto
        line = re.sub(r'\[([^\]]+)\]\(bear://x-callback-url/open-note\?id=[^)]+\)', r'\1', line)
        # Limpiar separadores | que quedaron después de eliminar enlaces de Bear
        line = re.sub(r'\s*\|\s*', ' ', line).strip()
        
        # Detectar URLs embebidas con preview: URL<!-- {"preview":"true"} -->
        # Ejemplos:
        # - https://eljuegodelcalamarexperience.com/<!-- {"preview":"true"} -->
        # - Nando López 🏳️‍🌈 \(@nandolopez.bsky.social\)<!-- {"preview":"true"} -->
        embed_preview_pattern = r'(.+?)<!--\s*\{\s*"preview"\s*:\s*"true"\s*\}\s*-->'
        embed_match = re.search(embed_preview_pattern, line)
        
        if embed_match:
            embed_content = embed_match.group(1).strip()
            # Extraer URL del contenido
            # Puede ser una URL directa, texto con URL, o texto de perfil de Bluesky
            url = None
            
            # Limpiar escapes de markdown (paréntesis escapados: \( → ( y \) → ))
            embed_content_clean = embed_content.replace(r'\(', '(').replace(r'\)', ')')
            
            # Caso 1: Es una URL directa (http:// o https://)
            url_match = re.search(r'(https?://[^\s<]+)', embed_content_clean)
            if url_match:
                url = url_match.group(1)
            else:
                # Caso 2: Buscar URL en formato markdown [texto](url)
                markdown_link_match = re.search(r'\[([^\]]+)\]\(([^)]+)\)', embed_content_clean)
                if markdown_link_match:
                    url = markdown_link_match.group(2)
                else:
                    # Caso 3: Detectar handle de Bluesky (ej: @nandolopez.bsky.social)
                    # Puede estar dentro de paréntesis escapados: \(@nandolopez.bsky.social\)
                    bluesky_handle_match = re.search(r'@?([a-zA-Z0-9_\-\.]+\.bsky\.social)', embed_content_clean)
                    if bluesky_handle_match:
                        handle = bluesky_handle_match.group(1)
                        # Construir URL de Bluesky
                        url = f"https://bsky.app/profile/{handle}"
                    else:
                        # Caso 4: Si el contenido parece una URL (contiene .com, .org, etc.)
                        # o empieza con protocolo conocido
                        if re.match(r'^(https?://|www\.|bsky\.)', embed_content_clean, re.IGNORECASE):
                            url = embed_content_clean
                            # Si no tiene protocolo, añadir https://
                            if not url.startswith('http://') and not url.startswith('https://'):
                                url = 'https://' + url
                        # Caso 5: Si contiene un dominio común (ej: eljuegodelcalamarexperience.com)
                        elif re.search(r'[a-zA-Z0-9\-]+\.[a-zA-Z]{2,}', embed_content_clean):
                            # Extraer el dominio y construir URL
                            domain_match = re.search(r'([a-zA-Z0-9\-]+\.[a-zA-Z]{2,}[^\s<]*)', embed_content_clean)
                            if domain_match:
                                potential_url = domain_match.group(1)
                                # Limpiar caracteres especiales al final
                                potential_url = re.sub(r'[^\w\.\-\/]+$', '', potential_url)
                                url = 'https://' + potential_url if not potential_url.startswith('http') else potential_url
            
            if url:
                # Crear bloque bookmark en Notion
                blocks.append({
                    "object": "block",
                    "type": "bookmark",
                    "bookmark": {
                        "url": url
                    }
                })
                # Remover el embed de la línea y procesar el resto si queda algo
                remaining_line = line.replace(embed_match.group(0), '', 1).strip()
                if remaining_line:
                    blocks.append({
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {
                            "rich_text": parse_inline_formatting(remaining_line)
                        }
                    })
            else:
                # Si no se puede extraer URL, crear un bloque de texto informativo
                blocks.append({
                    "object": "block",
                    "type": "paragraph",
                    "paragraph": {
                        "rich_text": [{
                            "type": "text",
                            "text": {
                                "content": f"🔗 [Embed no válido: {embed_content}]"
                            },
                            "annotations": {"color": "orange"}
                        }]
                    }
                })
                # Remover el embed de la línea y procesar el resto si queda algo
                remaining_line = line.replace(embed_match.group(0), '', 1).strip()
                if remaining_line:
                    blocks.append({
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {
                            "rich_text": parse_inline_formatting(remaining_line)
                        }
                    })
            
            i += 1
            continue
        
        # Imágenes: ![alt](path) o ![](path)
        image_match = re.match(r'^!\[([^\]]*)\]\(([^)]+)\)', line.strip())
        if image_match:
            alt_text = image_match.group(1)
            image_path = image_match.group(2)
            
            # Resolver ruta de imagen
            if image_dir and not os.path.isabs(image_path):
                # Buscar en la carpeta de imágenes
                potential_paths = [
                    image_dir / image_path,
                    image_dir / Path(image_path).name,
                    Path(md_file_path).parent / image_path if md_file_path else None
                ]
                
                found_image = None
                for path in potential_paths:
                    if path and path.exists() and path.is_file():
                        found_image = path
                        break
                
                if found_image:
                    # Crear bloque de imagen
                    # Nota: Para subir imágenes localmente, necesitarías usar un servicio externo
                    # Por ahora, creamos un bloque con la ruta para referencia
                    blocks.append(create_image_block(str(found_image), alt_text))
                else:
                    # Si no se encuentra, crear un bloque de texto con la referencia
                    blocks.append({
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {
                            "rich_text": [{
                                "type": "text",
                                "text": {
                                    "content": f"[Imagen no encontrada: {image_path}]"
                                }
                            }]
                        }
                    })
            else:
                # Usar la ruta directamente (puede ser una URL)
                blocks.append(create_image_block(image_path, alt_text))
            
            i += 1
            continue
        
        # Encabezados
        if line.startswith('# '):
            content = line[2:].strip()
            blocks.append({
                "object": "block",
                "type": "heading_1",
                "heading_1": {
                    "rich_text": parse_inline_formatting(content)
                }
            })
            i += 1
            continue
        elif line.startswith('## '):
            content = line[3:].strip()
            blocks.append({
                "object": "block",
                "type": "heading_2",
                "heading_2": {
                    "rich_text": parse_inline_formatting(content)
                }
            })
            i += 1
            continue
        elif line.startswith('### '):
            content = line[4:].strip()
            blocks.append({
                "object": "block",
                "type": "heading_3",
                "heading_3": {
                    "rich_text": parse_inline_formatting(content)
                }
            })
            i += 1
            continue
        # Bloques de tip/callout: [!TIP] texto
        tip_match = re.match(r'^\[!TIP\]\s+(.+)', line.strip())
        if tip_match:
            tip_text = tip_match.group(1).strip()
            blocks.append({
                "object": "block",
                "type": "callout",
                "callout": {
                    "rich_text": parse_inline_formatting(tip_text),
                    "icon": {
                        "emoji": "💡"
                    },
                    "color": "gray_background"
                }
            })
            i += 1
            continue
        # Citas
        elif line.startswith('> '):
            quote_lines = []
            while i < len(lines) and lines[i].strip().startswith('> '):
                quote_lines.append(lines[i].strip()[2:])
                i += 1
            blocks.append({
                "object": "block",
                "type": "quote",
                "quote": {
                    "rich_text": parse_inline_formatting(' '.join(quote_lines))
                }
            })
            continue
        # Checkboxes (tareas): - [ ] o - [x]
        elif re.match(r'^-\s+\[([ xX])\]\s+', line.strip()):
            todo_items = []
            while i < len(lines) and re.match(r'^-\s+\[([ xX])\]\s+', lines[i].strip()):
                checkbox_match = re.match(r'^-\s+\[([ xX])\]\s+(.+)', lines[i].strip())
                if checkbox_match:
                    is_checked = checkbox_match.group(1).lower() == 'x'
                    item_text = checkbox_match.group(2)
                    todo_items.append({
                        "object": "block",
                        "type": "to_do",
                        "to_do": {
                            "rich_text": parse_inline_formatting(item_text),
                            "checked": is_checked
                        }
                    })
                i += 1
            blocks.extend(todo_items)
            continue
        # Listas con viñetas
        elif line.strip().startswith('- ') or line.strip().startswith('* '):
            list_items = []
            while i < len(lines) and (lines[i].strip().startswith('- ') or lines[i].strip().startswith('* ')):
                item_text = lines[i].strip()[2:].strip()
                list_items.append({
                    "object": "block",
                    "type": "bulleted_list_item",
                    "bulleted_list_item": {
                        "rich_text": parse_inline_formatting(item_text)
                    }
                })
                i += 1
            blocks.extend(list_items)
            continue
        # Listas numeradas
        elif re.match(r'^\d+\.\s+', line.strip()):
            list_items = []
            while i < len(lines) and re.match(r'^\d+\.\s+', lines[i].strip()):
                item_text = re.sub(r'^\d+\.\s+', '', lines[i].strip())
                list_items.append({
                    "object": "block",
                    "type": "numbered_list_item",
                    "numbered_list_item": {
                        "rich_text": parse_inline_formatting(item_text)
                    }
                })
                i += 1
            blocks.extend(list_items)
            continue
        # Dividers: ---, ⸻, o líneas con solo guiones (al menos 3)
        stripped_line = line.strip()
        if stripped_line == '---' or stripped_line == '⸻' or (len(stripped_line) >= 3 and all(c in ['-', '─', '—', '–', '⸻'] for c in stripped_line)):
            blocks.append({
                "object": "block",
                "type": "divider",
                "divider": {}
            })
            i += 1
            continue
        # Bloques de código
        elif line.strip().startswith('```'):
            lang = line.strip()[3:].strip() if len(line.strip()) > 3 else ""
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith('```'):
                code_lines.append(lines[i])
                i += 1
            code_content = '\n'.join(code_lines)
            blocks.append({
                "object": "block",
                "type": "code",
                "code": {
                    "rich_text": [{"type": "text", "text": {"content": code_content}}],
                    "language": lang.lower() if lang else "plain text"
                }
            })
            i += 1
            continue
        
        # Si llegamos aquí, procesar como párrafo normal
        blocks.append({
            "object": "block",
            "type": "paragraph",
            "paragraph": {
                "rich_text": parse_inline_formatting(line)
            }
        })
        
        i += 1
    
    return blocks

def upload_file_to_notion(file_path):
    """
    Sube un archivo a Notion usando la API.
    Notion requiere que las imágenes estén públicamente accesibles.
    Para imágenes locales, necesitamos subirlas a un servicio externo primero.
    Por ahora, retornamos None y usaremos un método alternativo.
    """
    # Notion no permite subir archivos directamente desde la API oficial
    # Necesitamos usar un servicio externo o convertir a base64 y usar un servicio temporal
    # Por simplicidad, retornamos la ruta para que el usuario pueda subirla manualmente
    # o implementar un servicio de alojamiento temporal
    return None

def page_exists_in_database(database_id, title, title_property="Nombre"):
    """
    Verifica si una página con el título dado ya existe en la base de datos.
    
    Args:
        database_id: ID de la base de datos
        title: Título a buscar
        title_property: Nombre de la propiedad de título en la base de datos
    
    Returns:
        ID de la página si existe, None si no existe
    """
    try:
        # Buscar páginas en la base de datos con el título especificado
        # Nota: En notion-client, el método es databases.query() pero con sintaxis diferente
        response = client.databases.query(
            **{
                "database_id": database_id,
                "filter": {
                    "property": title_property,
                    "title": {
                        "equals": title
                    }
                }
            }
        )
        
        # Si hay resultados, retornar el ID de la primera página encontrada
        if response.get("results") and len(response["results"]) > 0:
            return response["results"][0]["id"]
        
        return None
    except AttributeError:
        # Si el método query no existe, intentar obtener todas las páginas manualmente
        try:
            # Obtener todas las páginas de la base de datos (paginadas)
            all_results = []
            has_more = True
            next_cursor = None
            
            while has_more:
                if next_cursor:
                    response = client.databases.query(
                        **{
                            "database_id": database_id,
                            "start_cursor": next_cursor
                        }
                    )
                else:
                    response = client.databases.query(
                        **{
                            "database_id": database_id
                        }
                    )
                
                if response.get("results"):
                    all_results.extend(response["results"])
                
                has_more = response.get("has_more", False)
                next_cursor = response.get("next_cursor")
            
            # Buscar página con el título especificado
            for page in all_results:
                props = page.get("properties", {})
                title_prop = props.get(title_property, {})
                title_array = title_prop.get("title", [])
                
                if title_array:
                    page_title = title_array[0].get("plain_text", "")
                    if page_title == title:
                        return page["id"]
            
            return None
        except Exception as e:
            # Si hay algún error, retornar None (mejor intentar crear que fallar)
            print(f"  ⚠ Error al verificar página existente: {e}")
            return None
    except Exception as e:
        # Si hay algún error, retornar None (mejor intentar crear que fallar)
        print(f"  ⚠ Error al verificar página existente: {e}")
        return None

def extract_emoji_from_title(title):
    """
    Extrae el primer emoji del título si existe.
    Retorna (emoji, title_without_emoji) o (None, title) si no hay emoji.
    """
    if not title or not title.strip():
        return None, title
    
    # Patrón mejorado para detectar emojis Unicode
    # Detecta emojis básicos, variaciones de color de piel, banderas, etc.
    emoji_pattern = r'^(?:[\U0001F300-\U0001F9FF]|[\U00002600-\U000027BF]|[\U0001F1E0-\U0001F1FF]{2}|[\U0001F600-\U0001F64F]|[\U0001F680-\U0001F6FF]|[\U0001F900-\U0001F9FF]|[\U00002700-\U000027BF]|[\U0001F018-\U0001F270]|[\u2600-\u26FF]|[\u2700-\u27BF])'
    
    # Buscar emoji al inicio del título (puede haber espacios antes)
    stripped_title = title.strip()
    match = re.match(emoji_pattern, stripped_title)
    
    if match:
        emoji = match.group(0)
        # Remover el emoji y espacios extra del título
        title_without_emoji = stripped_title.replace(emoji, '', 1).strip()
        return emoji, title_without_emoji
    
    return None, title

def create_page_in_database(database_id, title, content_blocks, category=None, tags=None, skip_if_exists=True):
    """
    Crea una nueva página en una base de datos de Notion.
    
    Args:
        database_id: ID de la base de datos
        title: Título de la página
        content_blocks: Bloques de contenido de Notion
        category: Categoría (opcional) - va a la propiedad "Categorías" (select)
        tags: Lista de etiquetas (opcional) - va a la propiedad "Etiquetas" (multi_select)
        skip_if_exists: Si es True, no crea la página si ya existe una con el mismo título
    """
    try:
        # Obtener información de la base de datos para saber qué propiedades tiene
        try:
            database = client.databases.retrieve(database_id)
            db_properties = database.get("properties", {})
        except Exception as e:
            print(f"  ⚠ No se pudo obtener información de la base de datos: {e}")
            db_properties = {}
        
        # Usar la propiedad "Nombre" como título por defecto
        title_property = "Nombre"
        
        # Extraer emoji del título si existe y usarlo como icono
        page_icon = None
        display_title = title
        emoji, title_without_emoji = extract_emoji_from_title(title)
        if emoji:
            page_icon = {"type": "emoji", "emoji": emoji}
            display_title = title_without_emoji
        
        # Verificar si la página ya existe
        if skip_if_exists:
            existing_page_id = page_exists_in_database(database_id, display_title, title_property)
            if existing_page_id:
                print(f"  ⏭ Saltando '{display_title}' (ya existe)")
                return None
        
        # Crear la página en la base de datos
        page_data = {
            "parent": {"database_id": database_id},
            "properties": {
                title_property: {
                    "title": [
                        {
                            "text": {
                                "content": display_title
                            }
                        }
                    ]
                }
            }
        }
        
        # Agregar icono si hay emoji
        if page_icon:
            page_data["icon"] = page_icon
        
        # Agregar categoría si está disponible
        if category:
            category_property = "Categorías"
            page_data["properties"][category_property] = {
                "select": {"name": category}
            }
        
        # Agregar etiquetas si están disponibles
        if tags:
            # Usar la propiedad "Etiquetas" directamente
            tags_property = "Etiquetas"
            # Preparar las etiquetas para Notion (multi_select)
            page_data["properties"][tags_property] = {
                "multi_select": [{"name": tag} for tag in tags]
            }
        
        new_page = client.pages.create(**page_data)
        
        # Añadir contenido usando bloques hijos (en lotes de 100)
        # Procesar imágenes locales - subirlas a ImgBB si está configurado, sino crear bloques de texto informativos
        if content_blocks:
            processed_blocks = []
            imgbb_urls_to_delete = []  # Guardar URLs de borrado para después
            
            for block in content_blocks:
                # Si el bloque tiene una imagen placeholder, intentar subirla a ImgBB
                if block.get("type") == "image" and block.get("image", {}).get("file", {}).get("url") == "__PLACEHOLDER__":
                    image_path = block.get("_image_path")
                    if image_path and Path(image_path).exists():
                        caption = block.get("image", {}).get("caption", [])
                        
                        # Intentar subir la imagen a ImgBB
                        imgbb_result = upload_image_to_imgbb(image_path)
                        
                        if imgbb_result:
                            # Crear bloque de imagen con URL pública de ImgBB
                            processed_blocks.append({
                                "object": "block",
                                "type": "image",
                                "image": {
                                    "type": "external",
                                    "external": {
                                        "url": imgbb_result["url"]
                                    },
                                    "caption": caption
                                }
                            })
                            # Guardar la URL de borrado si está disponible
                            if IMGBB_DELETE_AFTER_UPLOAD and imgbb_result.get("delete_url"):
                                imgbb_urls_to_delete.append(imgbb_result["delete_url"])
                            print(f"    ✓ Imagen subida a ImgBB: {Path(image_path).name}")
                        else:
                            # Si falla la subida, crear un bloque de texto informativo
                            caption_text = ""
                            if caption:
                                caption_text = " ".join([item.get("text", {}).get("content", "") for item in caption if isinstance(item, dict)])
                            
                            processed_blocks.append({
                                "object": "block",
                                "type": "paragraph",
                                "paragraph": {
                                    "rich_text": [
                                        {
                                            "type": "text",
                                            "text": {"content": f"📷 [Imagen: {Path(image_path).name}]"}
                                        },
                                        {
                                            "type": "text",
                                            "text": {"content": f" - Ruta: {image_path}"},
                                            "annotations": {"italic": True, "color": "gray"}
                                        }
                                    ] + (parse_inline_formatting(f" - {caption_text}") if caption_text else [])
                                }
                            })
                    else:
                        # Si no existe la imagen, crear un bloque de texto de error
                        processed_blocks.append({
                            "object": "block",
                            "type": "paragraph",
                            "paragraph": {
                                "rich_text": [{
                                    "type": "text",
                                    "text": {"content": f"⚠️ [Imagen no encontrada: {image_path}]"},
                                    "annotations": {"color": "red"}
                                }]
                            }
                        })
                else:
                    # Crear copia del bloque sin el campo _image_path
                    clean_block = {k: v for k, v in block.items() if k != "_image_path"}
                    processed_blocks.append(clean_block)
            
            # Añadir bloques procesados
            for i in range(0, len(processed_blocks), 100):
                batch = processed_blocks[i:i+100]
                try:
                    client.blocks.children.append(
                        block_id=new_page["id"],
                        children=batch
                    )
                except Exception as e:
                    print(f"    ⚠ Error al añadir bloques: {e}")
                    # Si falla, intentar añadir uno por uno para identificar el problema
                    for single_block in batch:
                        try:
                            client.blocks.children.append(
                                block_id=new_page["id"],
                                children=[single_block]
                            )
                        except Exception as block_error:
                            print(f"    ⚠ Error con bloque específico: {block_error}")
                            continue
            
            # Esperar un poco para que Notion procese las imágenes y luego borrar de ImgBB si está configurado
            if IMGBB_DELETE_AFTER_UPLOAD and imgbb_urls_to_delete:
                print(f"    Esperando 5 segundos para que Notion procese las imágenes...")
                time.sleep(5)
                print(f"    Borrando {len(imgbb_urls_to_delete)} imagen(es) de ImgBB...")
                for delete_url in imgbb_urls_to_delete:
                    if delete_image_from_imgbb(delete_url):
                        print(f"    ✓ Imagen borrada de ImgBB")
                    else:
                        print(f"    ⚠ No se pudo borrar imagen de ImgBB (puede que Notion ya la haya descargado)")
        
        return new_page
    except Exception as e:
        print(f"Error al crear página '{title}': {e}")
        import traceback
        traceback.print_exc()
        return None

# Verificar acceso a la base de datos
try:
    database = client.databases.retrieve(DATABASE_ID)
    db_title = database.get("title", [{}])[0].get("plain_text", "Sin título")
    print(f"✓ Conectado a Notion. Base de datos de destino: {db_title}")
except Exception as e:
    print(f"ERROR: No se pudo acceder a la base de datos {DATABASE_ID}")
    print(f"Verifica que:")
    print(f"  1. El DATABASE_ID sea correcto (debe ser una base de datos, no una página)")
    print(f"  2. El token sea correcto")
    print(f"  3. La base de datos esté compartida con tu integración")
    print(f"Error: {e}")
    exit(1)

# Procesar todos los archivos markdown
md_files = list(glob.glob(f"{root_dir}/**/*.md", recursive=True))

if not md_files:
    print(f"No se encontraron archivos .md en {root_dir}")
    exit(1)

print(f"Encontrados {len(md_files)} archivos markdown")

for fname in tqdm(md_files, desc="Migrando notas"):
    try:
        with open(fname, "r", encoding="utf-8") as mdFile:
            md_txt = mdFile.read().split("\n")
        
        # Extraer título (primera línea que empiece con #)
        page_title = ""
        content_start = 0
        for i, line in enumerate(md_txt):
            if line.strip().startswith("#"):
                page_title = re.sub(r'^#+\s*', '', line).strip()
                content_start = i + 1
                break
        
        # Si no hay título, usar el nombre del archivo
        if not page_title:
            page_title = Path(fname).stem
        
        # Extraer etiquetas de Bear (formato: #1 | proyectos/activos/Mis Neurodivergencias/libro#)
        # Buscar líneas que contengan etiquetas entre dos #
        # Cada / separa una etiqueta diferente: activos/escritura/relatos → ["Activos", "Escritura", "Relatos"]
        category = None
        tags = []
        # Patrón para encontrar etiquetas: #contenido# donde contenido puede tener múltiples partes separadas por |
        tag_pattern = r'#([^#]+?)#'
        for line in md_txt:
            matches = re.findall(tag_pattern, line)
            for match in matches:
                # Limpiar la etiqueta (eliminar espacios al inicio/final)
                tag = match.strip()
                # Si contiene "|", tomar solo la parte después del pipe
                if '|' in tag:
                    # Dividir por | y tomar la última parte (la ruta completa)
                    parts = [p.strip() for p in tag.split('|')]
                    tag = parts[-1] if parts else tag.strip()
                
                if tag:
                    # Dividir por cada / para obtener todas las etiquetas
                    if '/' in tag:
                        # Dividir por cada / y crear una etiqueta por cada parte
                        tag_parts = [p.strip() for p in tag.split('/') if p.strip()]
                        
                        # Capitalizar la primera letra de cada etiqueta
                        for tag_part in tag_parts:
                            # Capitalizar solo la primera letra (mantener el resto igual)
                            tag_capitalized = tag_part[0].upper() + tag_part[1:] if tag_part else tag_part
                            if tag_capitalized and tag_capitalized not in tags:
                                tags.append(tag_capitalized)
                    else:
                        # Si no hay /, usar la etiqueta completa (capitalizada)
                        tag_capitalized = tag[0].upper() + tag[1:] if tag else tag
                        if tag_capitalized and tag_capitalized not in tags:
                            tags.append(tag_capitalized)
        
        # Obtener el contenido (corregido: ahora incluye todas las líneas después del título)
        # Eliminar líneas que contengan solo etiquetas de Bear del contenido
        content_lines = []
        for line in md_txt[content_start:]:
            # Si la línea contiene solo etiquetas de Bear (entre #), saltarla
            stripped_line = line.strip()
            if stripped_line and re.match(r'^#([^#]+#)+$', stripped_line):
                continue
            content_lines.append(line)
        
        md_content = "\n".join(content_lines)
        
        # Convertir markdown a bloques de Notion (pasando la ruta del archivo para resolver imágenes)
        blocks = markdown_to_notion_blocks(md_content, md_file_path=fname)
        
        # Crear nueva página en la base de datos de Notion
        result = create_page_in_database(DATABASE_ID, page_title, blocks, category=category, tags=tags if tags else None)
        
        if result:
            print(f"✓ Migrado: {page_title}")
        else:
            print(f"✗ Error al migrar: {page_title}")
            
    except Exception as e:
        print(f"✗ Error procesando {fname}: {e}")
        import traceback
        traceback.print_exc()

print("\n¡Migración completada!")
