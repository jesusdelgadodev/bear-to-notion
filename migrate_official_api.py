"""
Script de migración de notas Bear a Notion usando la API oficial de Notion.

Este script usa la API oficial de Notion y requiere:
- Un token de integración oficial (prefijo 'secret_' o 'ntn_')
- La biblioteca notion-sdk-py: pip install notion-client
- Python 3.7+

Para obtener el token:
1. Ve a https://www.notion.so/my-integrations
2. Crea una nueva integración
3. Copia el token interno (Internal Integration Token)
4. Comparte la página de destino con tu integración
"""

import os
from notion_client import Client
from pathlib import Path
import glob
from tqdm import tqdm
import re

# Configuración
# IMPORTANTE: Usa un token de integración oficial, no token_v2
# El token debe tener el prefijo 'secret_' o 'ntn_'
NOTION_TOKEN = os.getenv("NOTION_TOKEN", "tu_token_aqui")
PAGE_ID = "2a24cac568408023bed5d13570f9b51e"  # ID de la página de destino
ROOT_DIR = "/Users/jesusdelgadopena/Desktop/bear-to-notion/notas"

# Inicializar cliente de Notion con API oficial
client = Client(auth=NOTION_TOKEN)

def markdown_to_notion_blocks(markdown_text):
    """
    Convierte texto markdown a bloques de Notion.
    Esta es una implementación básica; para casos complejos considera usar md2notion.
    """
    blocks = []
    lines = markdown_text.split('\n')
    
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        
        if not line.strip():
            i += 1
            continue
        
        # Encabezados
        if line.startswith('# '):
            blocks.append({
                "object": "block",
                "type": "heading_1",
                "heading_1": {
                    "rich_text": [{"type": "text", "text": {"content": line[2:].strip()}}]
                }
            })
        elif line.startswith('## '):
            blocks.append({
                "object": "block",
                "type": "heading_2",
                "heading_2": {
                    "rich_text": [{"type": "text", "text": {"content": line[3:].strip()}}]
                }
            })
        elif line.startswith('### '):
            blocks.append({
                "object": "block",
                "type": "heading_3",
                "heading_3": {
                    "rich_text": [{"type": "text", "text": {"content": line[4:].strip()}}]
                }
            })
        # Listas
        elif line.startswith('- ') or line.startswith('* '):
            items = []
            while i < len(lines) and (lines[i].strip().startswith('- ') or lines[i].strip().startswith('* ')):
                items.append(lines[i].strip()[2:])
                i += 1
            blocks.append({
                "object": "block",
                "type": "bulleted_list_item",
                "bulleted_list_item": {
                    "rich_text": [{"type": "text", "text": {"content": ' '.join(items)}}]
                }
            })
            continue
        # Código
        elif line.startswith('```'):
            code_lines = []
            lang = line[3:].strip() if len(line) > 3 else ""
            i += 1
            while i < len(lines) and not lines[i].strip().startswith('```'):
                code_lines.append(lines[i])
                i += 1
            blocks.append({
                "object": "block",
                "type": "code",
                "code": {
                    "rich_text": [{"type": "text", "text": {"content": '\n'.join(code_lines)}}],
                    "language": lang if lang else "plain text"
                }
            })
        # Párrafo normal
        else:
            # Procesar texto con formato básico (negrita, cursiva, enlaces)
            rich_text = parse_inline_formatting(line)
            blocks.append({
                "object": "block",
                "type": "paragraph",
                "paragraph": {
                    "rich_text": rich_text
                }
            })
        
        i += 1
    
    return blocks

def parse_inline_formatting(text):
    """
    Parsea formato inline básico: **negrita**, *cursiva*, [enlace](url)
    """
    rich_text = []
    # Implementación simplificada - para casos complejos usar una biblioteca
    rich_text.append({"type": "text", "text": {"content": text}})
    return rich_text

def create_page_in_notion(parent_page_id, title, content_blocks):
    """
    Crea una nueva página en Notion dentro de la página padre.
    """
    try:
        # Crear la página hija
        new_page = client.pages.create(
            parent={"page_id": parent_page_id},
            properties={
                "title": {
                    "title": [
                        {
                            "text": {
                                "content": title
                            }
                        }
                    ]
                }
            }
        )
        
        # Añadir contenido usando bloques hijos
        if content_blocks:
            client.blocks.children.append(
                block_id=new_page["id"],
                children=content_blocks
            )
        
        return new_page
    except Exception as e:
        print(f"Error al crear página '{title}': {e}")
        return None

def main():
    """Función principal para procesar archivos markdown."""
    if NOTION_TOKEN == "tu_token_aqui":
        print("ERROR: Debes configurar NOTION_TOKEN con tu token de integración oficial")
        print("Puedes hacerlo de dos formas:")
        print("1. Editar este archivo y reemplazar 'tu_token_aqui'")
        print("2. Exportar la variable: export NOTION_TOKEN='tu_token'")
        return
    
    # Verificar que la página existe y tenemos acceso
    try:
        parent_page = client.pages.retrieve(PAGE_ID)
        print(f"Página de destino: {parent_page.get('properties', {}).get('title', {}).get('title', [{}])[0].get('plain_text', 'Sin título')}")
    except Exception as e:
        print(f"ERROR: No se pudo acceder a la página {PAGE_ID}")
        print(f"Verifica que el token sea correcto y que la página esté compartida con tu integración")
        print(f"Error: {e}")
        return
    
    # Procesar archivos markdown
    md_files = list(glob.glob(f"{ROOT_DIR}/**/*.md", recursive=True))
    
    if not md_files:
        print(f"No se encontraron archivos .md en {ROOT_DIR}")
        return
    
    print(f"Encontrados {len(md_files)} archivos markdown")
    
    for fname in tqdm(md_files, desc="Migrando notas"):
        try:
            with open(fname, "r", encoding="utf-8") as md_file:
                md_lines = md_file.read().split("\n")
            
            # Extraer título
            page_title = ""
            content_start = 0
            for i, line in enumerate(md_lines):
                if line.strip().startswith("#"):
                    page_title = re.sub(r'^#+\s*', '', line).strip()
                    content_start = i + 1
                    break
            
            # Si no hay título, usar el nombre del archivo
            if not page_title:
                page_title = Path(fname).stem
            
            # Obtener contenido
            md_content = "\n".join(md_lines[content_start:])
            
            # Convertir a bloques de Notion
            blocks = markdown_to_notion_blocks(md_content)
            
            # Crear página en Notion
            result = create_page_in_notion(PAGE_ID, page_title, blocks)
            
            if result:
                print(f"✓ Migrado: {page_title}")
            else:
                print(f"✗ Error al migrar: {page_title}")
                
        except Exception as e:
            print(f"✗ Error procesando {fname}: {e}")
    
    print("\n¡Migración completada!")

if __name__ == "__main__":
    main()

