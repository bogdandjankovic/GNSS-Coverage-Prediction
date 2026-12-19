"""
Earth Texture Downloader

Downloads a low-resolution Earth texture from NASA's Blue Marble dataset.
"""

import requests
from pathlib import Path
from PIL import Image, ImageDraw
import io
import numpy as np


def create_procedural_earth_texture(width: int = 512, height: int = 256) -> Image.Image:
    """
    Create a procedural Earth texture with continents and oceans
    
    Args:
        width: Texture width
        height: Texture height
    
    Returns:
        PIL Image with Earth-like appearance
    """
    print(f"Creating procedural Earth texture ({width}x{height})...")
    
    # Create base ocean color (deep blue)
    img = Image.new('RGB', (width, height), color=(25, 55, 100))
    draw = ImageDraw.Draw(img)
    
    # Add some simple continent shapes
    # These are very approximate representations
    
    # Africa (centered around lon=20°, lat=0°)
    africa_x = int(width * (20 + 180) / 360)
    africa_y = int(height * (90 - 0) / 180)
    draw.ellipse([africa_x-30, africa_y-40, africa_x+30, africa_y+60], fill=(34, 139, 34))
    
    # Europe (lon=10°, lat=50°)
    europe_x = int(width * (10 + 180) / 360)
    europe_y = int(height * (90 - 50) / 180)
    draw.ellipse([europe_x-25, europe_y-15, europe_x+25, europe_y+15], fill=(34, 139, 34))
    
    # Asia (lon=100°, lat=40°)
    asia_x = int(width * (100 + 180) / 360)
    asia_y = int(height * (90 - 40) / 180)
    draw.ellipse([asia_x-60, asia_y-30, asia_x+60, asia_y+30], fill=(34, 139, 34))
    
    # North America (lon=-100°, lat=45°)
    namerica_x = int(width * (-100 + 180) / 360)
    namerica_y = int(height * (90 - 45) / 180)
    draw.ellipse([namerica_x-40, namerica_y-30, namerica_x+40, namerica_y+30], fill=(34, 139, 34))
    
    # South America (lon=-60°, lat=-15°)
    samerica_x = int(width * (-60 + 180) / 360)
    samerica_y = int(height * (90 - (-15)) / 180)
    draw.ellipse([samerica_x-25, samerica_y-35, samerica_x+25, samerica_y+35], fill=(34, 139, 34))
    
    # Australia (lon=135°, lat=-25°)
    australia_x = int(width * (135 + 180) / 360)
    australia_y = int(height * (90 - (-25)) / 180)
    draw.ellipse([australia_x-30, australia_y-20, australia_x+30, australia_y+20], fill=(34, 139, 34))
    
    # Antarctica (bottom strip)
    antarctica_y = int(height * 0.9)
    draw.rectangle([0, antarctica_y, width, height], fill=(255, 255, 255))
    
    # Add some texture variation
    img_array = np.array(img)
    noise = np.random.randint(-10, 10, (height, width, 3), dtype=np.int16)
    img_array = np.clip(img_array.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    
    return Image.fromarray(img_array)


def download_earth_texture(resolution: str = "low") -> Path:
    """
    Download Earth texture from NASA Blue Marble or create procedural texture
    
    Args:
        resolution: 'low' (512x256), 'medium' (1024x512), or 'high' (2048x1024)
    
    Returns:
        Path to texture file
    """
    # Create textures directory
    texture_dir = Path("data/textures")
    texture_dir.mkdir(parents=True, exist_ok=True)
    
    # Resolution mapping
    resolutions = {
        'low': (512, 256),
        'medium': (1024, 512),
        'high': (2048, 1024)
    }
    
    width, height = resolutions.get(resolution, (512, 256))
    texture_file = texture_dir / f"earth_{resolution}.jpg"
    
    # Check if already downloaded
    if texture_file.exists():
        print(f"Earth texture already exists: {texture_file}")
        return texture_file
    
    print(f"Downloading Earth texture ({width}x{height})...")
    
    # Try to download from NASA (this URL may not work, so we have fallback)
    urls = [
        "https://eoimages.gsfc.nasa.gov/images/imagerecords/73000/73909/world.topo.bathy.200412.3x5400x2700.jpg",
        "https://visibleearth.nasa.gov/images/73909/december-blue-marble-next-generation-w-topography-and-bathymetry/73911l.jpg"
    ]
    
    for url in urls:
        try:
            response = requests.get(url, timeout=30, stream=True)
            response.raise_for_status()
            
            # Load image and resize
            img = Image.open(io.BytesIO(response.content))
            img_resized = img.resize((width, height), Image.Resampling.LANCZOS)
            
            # Save
            img_resized.save(texture_file, quality=85)
            print(f"✓ Downloaded and saved: {texture_file}")
            
            return texture_file
            
        except Exception as e:
            print(f"Failed to download from {url}: {e}")
            continue
    
    # Fallback: Create procedural texture
    print("Creating procedural Earth texture as fallback...")
    img = create_procedural_earth_texture(width, height)
    img.save(texture_file, quality=85)
    print(f"✓ Created procedural texture: {texture_file}")
    
    return texture_file


if __name__ == "__main__":
    # Test download
    texture_path = download_earth_texture('low')
    print(f"Texture saved to: {texture_path}")
