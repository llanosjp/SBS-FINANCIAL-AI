from pypdf import PdfWriter, PdfReader
import os
from pathlib import Path

# Ruta a tu carpeta de PDFs
carpeta_pdfs = Path(r"C:\Users\JEAN PIERRE\Documents\2024\PDF")

# Obtener todos los archivos PDF
archivos_pdf = sorted([f for f in carpeta_pdfs.glob("*.pdf")])

if not archivos_pdf:
    print("No se encontraron archivos PDF en C:\\Users\\JEAN PIERRE\\Documents\\2024\\PDF")
    exit()

print(f"Se encontraron {len(archivos_pdf)} archivos PDF:")
for i, archivo in enumerate(archivos_pdf, 1):
    print(f"{i}. {archivo.name}")

# Crear el PDF unificado
print("\nUnificando PDFs...")
writer = PdfWriter()

for archivo in archivos_pdf:
    try:
        print(f"Procesando: {archivo.name}")
        reader = PdfReader(archivo)
        for pagina in reader.pages:
            writer.add_page(pagina)
    except Exception as e:
        print(f"Error al procesar {archivo.name}: {e}")
        continue

# Guardar el resultado en la misma carpeta
archivo_salida = carpeta_pdfs / "PDFs_Unificados.pdf"
with open(archivo_salida, "wb") as salida:
    writer.write(salida)

print(f"\n✓ PDFs unificados exitosamente!")
print(f"Archivo guardado en: {archivo_salida}")