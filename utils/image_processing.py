"""
Processamento de imagens para o sistema de laudos radiológicos
"""

from PIL import Image
import io

def compress_image(uploaded_file, quality=60, max_size_kb=200, max_dimension=1920):
    """
    Comprime e redimensiona uma imagem para um tamanho e qualidade específicos.
    Retorna os dados da imagem comprimida em bytes.
    """
    try:
        img = Image.open(uploaded_file)
        
        # Converter para RGB se for RGBA (para JPEG)
        if img.mode == 'RGBA':
            img = img.convert('RGB')

        # Redimensionar imagem se for maior que a dimensão máxima
        if max(img.width, img.height) > max_dimension:
            if img.width > img.height:
                new_width = max_dimension
                new_height = int(img.height * (max_dimension / img.width))
            else:
                new_height = max_dimension
                new_width = int(img.width * (max_dimension / img.height))
            img = img.resize((new_width, new_height), Image.LANCZOS)

        output_buffer = io.BytesIO()
        img.save(output_buffer, format="JPEG", quality=quality)
        
        # Verificar se o tamanho ainda é muito grande e reduzir a qualidade se necessário
        while output_buffer.tell() > max_size_kb * 1024 and quality > 10:
            quality -= 5
            output_buffer = io.BytesIO()
            img.save(output_buffer, format="JPEG", quality=quality)

        output_buffer.seek(0)
        return output_buffer.getvalue()
    except Exception as e:
        print(f"Erro ao comprimir imagem: {e}")
        # Se houver erro, retorna o arquivo original ou levanta a exceção
        uploaded_file.seek(0)
        return uploaded_file.getvalue()

