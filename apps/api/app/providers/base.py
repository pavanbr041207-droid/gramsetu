from abc import ABC, abstractmethod
from typing import Dict, Any, Optional

class STTProvider(ABC):
    @abstractmethod
    async def transcribe(self, audio_data: bytes, language: str = "en") -> Dict[str, Any]:
        """Transcribe audio data into text with confidence score."""
        pass

class TTSProvider(ABC):
    @abstractmethod
    async def synthesize(self, text: str, language: str = "en") -> Dict[str, Any]:
        """Synthesize text into speech audio and return metadata/URL."""
        pass

class TranslationProvider(ABC):
    @abstractmethod
    async def translate(self, text: str, source_lang: str, target_lang: str) -> str:
        """Translate text between supported languages."""
        pass

class StorageProvider(ABC):
    @abstractmethod
    async def upload(self, file_bytes: bytes, filename: str, content_type: str) -> str:
        """Upload file and return public access URL."""
        pass

    @abstractmethod
    async def delete(self, file_url: str) -> bool:
        """Delete file from storage."""
        pass

class TelephonyProvider(ABC):
    @abstractmethod
    def generate_ivr_response(self, prompt: str, gather_speech: bool = True, finish_call: bool = False) -> Dict[str, Any]:
        """Generate vendor-agnostic or TwiML/Exotel response structure."""
        pass
