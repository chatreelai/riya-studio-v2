"""
Centralized AI Image Generation System

Provides unified AI image generation across providers:
- Google Imagen (via vertex AI)
- DALL-E (OpenAI)
- Stability AI
- Midjourney (via Discord)
"""

import os
import hashlib
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Optional, List, Dict, Any


class ImageProvider(Enum):
    IMAGEN = "imagen"
    DALL_E = "dalle"
    STABILITY = "stability"
    MIDJOURNEY = "midjourney"


@dataclass
class ImageRequest:
    """Image generation request."""
    prompt: str
    width: int = 1024
    height: int = 1024
    provider: ImageProvider = ImageProvider.DALL_E
    quality: str = "standard"  # standard, hd
    style: Optional[str] = None  # natural, vivid, art
    negative_prompt: Optional[str] = None
    num_images: int = 1


@dataclass
class ImageResponse:
    """Image generation response."""
    urls: List[str]
    prompt: str
    provider: ImageProvider
    seed: Optional[int] = None
    metadata: Dict[str, Any] = None


class BaseImageGenerator(ABC):
    """Base class for image generators."""
    
    @abstractmethod
    def generate(self, request: ImageRequest) -> ImageResponse:
        pass
    
    @abstractmethod
    def batch_generate(self, requests: List[ImageRequest]) -> List[ImageResponse]:
        pass


class ImageGenerator(BaseImageGenerator):
    """Unified image generator with provider abstraction."""
    
    def __init__(self, provider: ImageProvider = ImageProvider.DALL_E):
        self.provider = provider
        self.cache_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "output", "image_cache")
        os.makedirs(self.cache_dir, exist_ok=True)
    
    def _get_cache_path(self, prompt: str) -> str:
        """Get cached image path for prompt."""
        prompt_hash = hashlib.md5(prompt.encode()).hexdigest()[:12]
        return os.path.join(self.cache_dir, f"{prompt_hash}.png")
    
    def _check_cache(self, prompt: str) -> Optional[str]:
        """Check if prompt is cached."""
        cache_path = self._get_cache_path(prompt)
        if os.path.exists(cache_path):
            return cache_path
        return None
    
    def _save_to_cache(self, prompt: str, url: str) -> str:
        """Save to cache after downloading."""
        import requests as http_requests
        cache_path = self._get_cache_path(prompt)
        try:
            resp = http_requests.get(url, timeout=30)
            resp.raise_for_status()
            with open(cache_path, "wb") as f:
                f.write(resp.content)
            return cache_path
        except Exception as e:
            print(f"[IMAGE_API] Cache save failed: {e}")
            return url
    
    def _enhance_prompt(self, prompt: str) -> str:
        """Enhance prompt for better results."""
        enhancements = [
            "high quality", "detailed", "4k", "professional lighting",
            "sharp focus", "vibrant colors"
        ]
        
        # Don't over-enhance
        prompt_lower = prompt.lower()
        for enh in enhancements:
            if ench not in prompt_lower:
                prompt = f"{prompt}, {enh}"
        
        return prompt
    
    def generate(self, request: ImageRequest) -> ImageResponse:
        """
        Generate image(s).
        
        Args:
            request: Image request
        
        Returns:
            ImageResponse with URLs or cached paths
        """
        # Check cache first
        cached = self._check_cache(request.prompt)
        if cached:
            return ImageResponse(
                urls=[cached],
                prompt=request.prompt,
                provider=self.provider
            )
        
        # Enhance prompt
        enhanced = self._enhance_prompt(request.prompt)
        
        if self.provider == ImageProvider.DALL_E:
            return self._generate_dalle(enhanced, request)
        elif self.provider == ImageProvider.IMAGEN:
            return self._generate_imagen(enhanced, request)
        elif self.provider == ImageProvider.STABILITY:
            return self._generate_stability(enhanced, request)
        else:
            raise ValueError(f"Unsupported provider: {self.provider}")
    
    def _generate_dalle(self, prompt: str, request: ImageRequest) -> ImageResponse:
        """Generate using DALL-E."""
        try:
            import openai
            openai.api_key = os.getenv("OPENAI_API_KEY", "")
            
            if not openai.api_key:
                print("[IMAGE_API] No OPENAI_API_KEY, using placeholder")
                return ImageResponse(
                    urls=[""],
                    prompt=prompt,
                    provider=ImageProvider.DALL_E
                )
            
            response = openai.Image.create(
                prompt=prompt,
                n=request.num_images,
                size=f"{request.width}x{request.height}",
                quality=request.quality,
                style=request.style
            )
            
            urls = [d["url"] for d in response["data"]]
            
            # Save to cache
            cached = [self._save_to_cache(prompt, u) for u in urls]
            
            return ImageResponse(
                urls=cached,
                prompt=prompt,
                provider=ImageProvider.DALL_E,
                metadata={"model": "dall-e-3"}
            )
        except Exception as e:
            print(f"[IMAGE_API] DALL-E error: {e}")
            return ImageResponse(
                urls=[],
                prompt=prompt,
                provider=ImageProvider.DALL_E,
                metadata={"error": str(e)}
            )
    
    def _generate_imagen(self, prompt: str, request: ImageRequest) -> ImageResponse:
        """Generate using Google Imagen (placeholder - needs Google Cloud setup)."""
        # Imagen requires Google Cloud Vertex AI setup
        # Placeholder implementation
        print("[IMAGE_API] Imagen not configured - using placeholder")
        return ImageResponse(
            urls=[""],
            prompt=prompt,
            provider=ImageProvider.IMAGEN
        )
    
    def _generate_stability(self, prompt: str, request: ImageRequest) -> ImageResponse:
        """Generate using Stability AI (placeholder)."""
        print("[IMAGE_API] Stability not configured - using placeholder")
        return ImageResponse(
            urls=[""],
            prompt=prompt,
            provider=ImageProvider.STABILITY
        )
    
    def batch_generate(self, requests: List[ImageRequest]) -> List[ImageResponse]:
        """Generate multiple images."""
        results = []
        for req in requests:
            results.append(self.generate(req))
            # Rate limiting
            time.sleep(1)
        return results


# Backwards compatibility
_generator = None

def get_image_generator(provider: str = "dalle") -> ImageGenerator:
    """Get image generator instance."""
    global _generator
    if _generator is None:
        prov = ImageProvider(provider.lower())
        _generator = ImageGenerator(prov)
    return _generator


def generate_image(prompt: str, width: int = 1024, height: int = 1024) -> str:
    """Simple image generation helper."""
    gen = get_image_generator()
    request = ImageRequest(
        prompt=prompt,
        width=width,
        height=height
    )
    resp = gen.generate(request)
    return resp.urls[0] if resp.urls else ""